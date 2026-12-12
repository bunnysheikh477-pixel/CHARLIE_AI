"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import ChatDrawer from "@/components/ChatDrawer";
import OrbScreen from "@/components/OrbScreen";
import SettingsModal from "@/components/SettingsModal";
import SiriWaveView from "@/components/SiriWaveView";
import StartScreen, { StartStage } from "@/components/StartScreen";
import ToastStack, { ToastItem } from "@/components/ToastStack";
import { useAssistantSocket } from "@/hooks/useAssistantSocket";
import { api } from "@/lib/api";
import { DEFAULT_WAKE_PHRASE } from "@/lib/config";
import { playAssistantSound } from "@/lib/sound";
import type {
  AssistantEvent,
  AuthStatus,
  ChatMessage,
  MessageRole,
  WakeStatus,
} from "@/lib/types";

const DEFAULT_STATUS: WakeStatus = {
  assistantState: "SLEEPING",
  wakeWordState: "stopped",
  enabled: false,
  muted: false,
  running: false,
  wakePhrase: DEFAULT_WAKE_PHRASE,
  lastError: "",
};

const GREETING = "Hello, Welcome Sir.\nI am Vision.\nHow can I help you";

type AppStage = StartStage | "main";

export default function AssistantApp() {
  const [stage, setStage] = useState<AppStage>("booting");
  const [screen, setScreen] = useState<"orb" | "listening">("orb");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [wakeStatus, setWakeStatus] = useState<WakeStatus>(DEFAULT_STATUS);
  const [lastMessage, setLastMessage] = useState("Initializing...");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [pulseKey, setPulseKey] = useState(0);
  const [chatOpen, setChatOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [authInfo, setAuthInfo] = useState<AuthStatus | null>(null);
  const [authMessage, setAuthMessage] = useState("");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const toastIdRef = useRef(0);
  const bootstrappedRef = useRef(false);

  const notify = useCallback((kind: "success" | "error", message: string) => {
    const id = toastIdRef.current + 1;
    toastIdRef.current = id;
    setToasts((current) => [...current, { id, kind, message }]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((toast) => toast.id !== id));
    }, 4500);
  }, []);

  const appendMessage = useCallback((role: MessageRole, text: string) => {
    const clean = text?.trim();
    if (!clean) return;
    setMessages((current) => [
      ...current,
      {
        id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        role,
        text: clean,
      },
    ]);
  }, []);

  const enterMain = useCallback(() => {
    playAssistantSound();
    setStage("main");
    setScreen("orb");
    setAuthMessage("");
    void api.wakeword.start().then(setWakeStatus).catch(() => {
      // Voice features are optional; the text UI still works.
    });
    // Fetch a fresh, human-sounding greeting and drop the user straight into
    // the conversation panel so the assistant doesn't bounce back to idle.
    void api.chat
      .greeting()
      .then((greeting) => {
        const text = (greeting?.text || "").trim() || GREETING;
        appendMessage("assistant", text);
        setLastMessage(text);
        setChatOpen(true);
      })
      .catch(() => {
        appendMessage("assistant", GREETING);
        setLastMessage(GREETING);
        setChatOpen(true);
      });
  }, [appendMessage]);

  const handleEvent = useCallback(
    (event: AssistantEvent) => {
      switch (event.type) {
        case "assistant_state":
          setWakeStatus(event.data);
          break;
        case "message":
          appendMessage(event.data.role, event.data.text);
          break;
        case "display_message":
          setLastMessage(event.data.text);
          break;
        case "listening_started":
          playAssistantSound();
          setScreen("listening");
          break;
        case "wake_detected":
          setPulseKey((current) => current + 1);
          setScreen("orb");
          break;
        case "show_hood":
          setScreen("orb");
          break;
        case "play_sound":
          playAssistantSound();
          break;
        default:
          break;
      }
    },
    [appendMessage],
  );

  const socketConnected = useAssistantSocket(handleEvent);

  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const bootstrapAuth = useCallback(
    async (delayMs = 0) => {
      setAuthMessage("");
      setStage("booting");
      if (delayMs > 0) {
        await new Promise((resolve) => window.setTimeout(resolve, delayMs));
      }
      if (!mountedRef.current) return;

      try {
        const status = await api.auth.status();
        if (!mountedRef.current) return;
        setAuthInfo(status);

        if (!status.available) {
          setStage("launch");
          return;
        }

        setStage("authenticating");
        const result = await api.auth.face();
        if (!mountedRef.current) return;

        if (result.authenticated) {
          setStage("auth_success");
          setLastMessage(GREETING);
          window.setTimeout(() => {
            if (mountedRef.current) setStage("greeting");
          }, 1200);
          window.setTimeout(() => {
            if (mountedRef.current) enterMain();
          }, 3200);
        } else {
          setAuthMessage(result.message || "Authentication failed.");
          setStage("launch");
        }
      } catch (error) {
        if (!mountedRef.current) return;
        setAuthInfo(null);
        setAuthMessage(
          error instanceof Error
            ? error.message
            : "Could not reach the Vision API. Is the backend running?",
        );
        setStage("launch");
      }
    },
    [enterMain],
  );

  useEffect(() => {
    if (bootstrappedRef.current) return;
    bootstrappedRef.current = true;
    void bootstrapAuth(1200);
  }, [bootstrapAuth]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      api.wakeword
        .status()
        .then(setWakeStatus)
        .catch(() => {
          // Backend may still be starting.
        });
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  const sendMessage = useCallback(async () => {
    const text = draft.trim();
    if (!text || busy) return;

    setBusy(true);
    setDraft("");
    playAssistantSound();
    setScreen("listening");

    try {
      const result = await api.chat.send(text);
      if (!socketConnected) {
        appendMessage("user", text);
        if (result.reply) appendMessage("assistant", result.reply);
      }
      setChatOpen(true);
      if (result.sleeping) setLastMessage("Going to sleep.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not send the message.",
      );
    } finally {
      setBusy(false);
      setScreen("orb");
    }
  }, [appendMessage, busy, draft, notify, socketConnected]);

  const startVoice = useCallback(async () => {
    if (busy) return;

    setBusy(true);
    playAssistantSound();
    setScreen("listening");

    try {
      const result = await api.chat.voice();
      if (!result.userMessage) {
        setLastMessage("No speech detected. Try again.");
      } else if (!socketConnected) {
        appendMessage("user", result.userMessage);
        if (result.reply) appendMessage("assistant", result.reply);
      }
      setChatOpen(true);
      if (result.sleeping) setLastMessage("Going to sleep.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not start listening.",
      );
    } finally {
      setBusy(false);
      setScreen("orb");
    }
  }, [appendMessage, busy, notify, socketConnected]);

  const toggleMute = useCallback(async () => {
    try {
      setWakeStatus(await api.wakeword.toggleMute());
    } catch (error) {
      notify(
        "error",
        error instanceof Error
          ? error.message
          : "Could not change the microphone state.",
      );
    }
  }, [notify]);

  useEffect(() => {
    const onKeyUp = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setChatOpen(false);
        setSettingsOpen(false);
        return;
      }
      if (event.key.toLowerCase() === "j" && event.metaKey) {
        if (stage !== "main" || busy) return;
        void startVoice();
      }
    };

    window.addEventListener("keyup", onKeyUp);
    return () => window.removeEventListener("keyup", onKeyUp);
  }, [busy, stage, startVoice]);

  return (
    <>
      {stage !== "main" ? (
        <StartScreen
          stage={stage}
          authInfo={authInfo}
          authMessage={authMessage}
          onLaunch={enterMain}
          onRetryAuth={() => void bootstrapAuth()}
        />
      ) : screen === "listening" ? (
        <SiriWaveView message={lastMessage} />
      ) : (
        <OrbScreen
          draft={draft}
          busy={busy}
          wakeStatus={wakeStatus}
          pulseKey={pulseKey}
          onDraftChange={setDraft}
          onSend={() => void sendMessage()}
          onVoice={() => void startVoice()}
          onToggleMute={() => void toggleMute()}
          onOpenChat={() => setChatOpen(true)}
          onOpenSettings={() => setSettingsOpen(true)}
        />
      )}

      <ChatDrawer
        open={chatOpen}
        messages={messages}
        busy={busy}
        draft={draft}
        onDraftChange={setDraft}
        onSend={() => void sendMessage()}
        onClose={() => setChatOpen(false)}
      />

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        notify={notify}
      />

      <ToastStack
        toasts={toasts}
        onDismiss={(id) =>
          setToasts((current) => current.filter((toast) => toast.id !== id))
        }
      />
    </>
  );
}
