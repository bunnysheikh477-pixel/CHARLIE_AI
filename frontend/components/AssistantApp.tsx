"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import ChatDrawer from "@/components/ChatDrawer";
import NewsPanel from "@/components/NewsPanel";
import OrbScreen from "@/components/OrbScreen";
import QuickMenu from "@/components/QuickMenu";
import SettingsModal, { MainTab } from "@/components/SettingsModal";
import SiriWaveView from "@/components/SiriWaveView";
import StartScreen, { StartStage } from "@/components/StartScreen";
import ToastStack, { ToastItem } from "@/components/ToastStack";
import { useAssistantSocket } from "@/hooks/useAssistantSocket";
import { api } from "@/lib/api";
import { DEFAULT_WAKE_PHRASE } from "@/lib/config";
import {
  playAssistantSound,
  speakText,
  stopAssistantAudio,
  stopSpeaking,
} from "@/lib/sound";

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

function greetingFor(assistantName: string): string {
  return `Hello, Welcome Sir.\nI am ${assistantName}.\nHow can I help you`;
}

// Mirrors backend.Engine.assistant.STOP_COMMANDS so the UI can cut speech off
// instantly without waiting for a round-trip.
const STOP_WORDS = new Set([
  "wanda stop",
  "wanda stop it",
  "wanda stop now",
  "wanda stop talking",
  "wanda stop speaking",
  "wanda stop listening",
  "stop wanda",
  "wanda enough",
  "wanda bas",
  "wanda cancel",
  "vision stop",
  "vision stop it",
  "vision stop now",
  "vision stop talking",
  "vision stop speaking",
  "vision stop listening",
  "stop vision",
  "vision enough",
  "vision bas",
  "vision cancel",
  "enough",
  "enough now",
  "ok enough",
  "okay enough",
  "that's enough",
  "thats enough",
  "stop",
  "stop it",
  "stop now",
  "stop talking",
  "stop speaking",
  "stop listening",
  "please stop",
  "quiet",
  "be quiet",
  "shut up",
  "silence",
  "cancel",
  "never mind",
  "nevermind",
  "bas",
  "bas karo",
  "ab bas",
  "chup",
  "chup karo",
  "chup raho",
  "ruko",
  "ruk jao",
]);

function isStopWord(text: string): boolean {
  const clean = text
    .toLowerCase()
    .replace(/[.!?,;:"'`]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (STOP_WORDS.has(clean)) return true;
  return (
    /^(ok |okay |hey |please )*(wanda|vision) (please )*stop\b/.test(clean) ||
    /^(please )*stop (it |now )*(wanda|vision)\b/.test(clean)
  );
}

function privacyModeFromCommand(text: string): boolean | null {
  const clean = text
    .toLowerCase()
    .replace(/[.!?,;:"'`]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();

  if (
    /^(?:(?:wanda|vision) )?(?:hide|conceal) (?:(?:your|ur|my|the) )?identity$/.test(
      clean,
    ) ||
    clean === "enable privacy mode" ||
    clean === "turn on privacy mode"
  ) {
    return true;
  }
  if (
    /^(?:(?:wanda|vision) )?(?:show|reveal) (?:(?:your|ur|my|the) )?identity$/.test(
      clean,
    ) ||
    clean === "disable privacy mode" ||
    clean === "turn off privacy mode"
  ) {
    return false;
  }
  return null;
}

type AppStage = StartStage | "main";


export default function AssistantApp() {
  const [stage, setStage] = useState<AppStage>("booting");
  const [screen, setScreen] = useState<"orb" | "listening">("orb");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [wakeStatus, setWakeStatus] = useState<WakeStatus>(DEFAULT_STATUS);
  const [lastMessage, setLastMessage] = useState("Initializing...");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [voiceActive, setVoiceActive] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [pulseKey, setPulseKey] = useState(0);
  const [chatOpen, setChatOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<MainTab>("personal");
  const [menuOpen, setMenuOpen] = useState(false);
  const [newsOpen, setNewsOpen] = useState(false);
  const [authInfo, setAuthInfo] = useState<AuthStatus | null>(null);
  const [privacyMode, setPrivacyMode] = useState(false);
  const privacyModeRef = useRef(false);
  const stopEpochRef = useRef(0);
  const suppressSpeechRef = useRef(false);
  const [authMessage, setAuthMessage] = useState("");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const toastIdRef = useRef(0);
  const bootstrappedRef = useRef(false);
  const assistantName = privacyMode ? "Wanda" : "Vision";

  const updatePrivacyMode = useCallback((enabled: boolean) => {
    privacyModeRef.current = enabled;
    setPrivacyMode(enabled);
  }, []);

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
        createdAt: Date.now(),
      },
    ]);
  }, []);

  const speakReply = useCallback((text: string) => {
    speakText(
      text,
      {
        onStart: () => setSpeaking(true),
        onEnd: () => setSpeaking(false),
      },
      privacyModeRef.current ? "Wanda" : "Vision",
    );
  }, []);

  const stopAll = useCallback((reason = "enough") => {
    stopEpochRef.current += 1;
    suppressSpeechRef.current = true;
    stopAssistantAudio();
    setScreen("orb");
    setBusy(false);
    setVoiceActive(false);
    setSpeaking(false);
    setLastMessage("Stopped.");
    setChatOpen(false);
    setSettingsOpen(false);
    setNewsOpen(false);
    setMenuOpen(false);
    void api.chat.stop(reason).catch(() => {
      // Backend stop is best-effort; local audio already stopped.
    });
  }, []);

  const enterMain = useCallback(() => {
    suppressSpeechRef.current = false;
    playAssistantSound();
    setStage("main");
    setScreen("orb");
    setAuthMessage("");
    void api.wakeword.start().then(setWakeStatus).catch(() => {
      // Voice features are optional; the text UI still works.
    });
    // Fetch a fresh, human-sounding greeting. The chat history stays closed
    // until the user opens it with the side toggle.
    void api.chat
      .greeting()
      .then((greeting) => {
        const text = (greeting?.text || "").trim() || greetingFor(assistantName);
        appendMessage("assistant", text);
        setLastMessage(text);
        speakReply(text);
      })
      .catch(() => {
        const text = greetingFor(assistantName);
        appendMessage("assistant", text);
        setLastMessage(text);
        speakReply(text);
      });
  }, [appendMessage, assistantName, speakReply]);

  const handleEvent = useCallback(
    (event: AssistantEvent) => {
      switch (event.type) {
        case "assistant_state":
          setWakeStatus(event.data);
          break;
        case "message": {
          if (event.data.role === "user") {
            suppressSpeechRef.current = false;
          }
          const muted =
            event.data.silent ||
            (event.data.role === "assistant" && suppressSpeechRef.current);
          appendMessage(event.data.role, event.data.text);
          if (event.data.role === "assistant" && !muted) {
            speakReply(event.data.text);
          }
          break;
        }
        case "display_message":
          setLastMessage(event.data.text);
          break;
        case "listening_started":
          suppressSpeechRef.current = false;
          playAssistantSound();
          setScreen("listening");
          setVoiceActive(true);
          break;
        case "wake_detected":
          suppressSpeechRef.current = false;
          setPulseKey((current) => current + 1);
          setScreen("orb");
          setVoiceActive(false);
          break;
        case "show_hood":
          setScreen("orb");
          setVoiceActive(false);
          break;
        case "privacy_mode":
          updatePrivacyMode(event.data.enabled);
          break;
        case "play_sound":
          playAssistantSound();
          break;
        case "stop_speaking":
          stopEpochRef.current += 1;
          suppressSpeechRef.current = true;
          stopAssistantAudio();
          setScreen("orb");
          setBusy(false);
          setVoiceActive(false);
          setSpeaking(false);
          setLastMessage("Stopped.");
          setChatOpen(false);
          setSettingsOpen(false);
          setNewsOpen(false);
          setMenuOpen(false);
          break;
        default:
          break;
      }
    },
    [appendMessage, speakReply, updatePrivacyMode],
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
          setLastMessage(greetingFor(assistantName));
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
            : `Could not reach the ${assistantName} API. Is the backend running?`,
        );
        setStage("launch");
      }
    },
    [assistantName, enterMain],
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

  useEffect(() => {
    api.privacy
      .status()
      .then(({ enabled }) => updatePrivacyMode(enabled))
      .catch((error) =>
        notify(
          "error",
          error instanceof Error
            ? error.message
            : "Could not read Privacy Mode status.",
        ),
      );
  }, [notify, updatePrivacyMode]);

  useEffect(() => {
    document.body.classList.toggle("privacy-mode", privacyMode);
    const favicon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    const themeColor =
      document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
    if (favicon) {
      favicon.href = privacyMode ? "/logo-wanda.svg" : "/logo.svg";
    }
    themeColor?.setAttribute("content", privacyMode ? "#160408" : "#000000");

    return () => {
      document.body.classList.remove("privacy-mode");
      if (favicon) favicon.href = "/logo.svg";
      themeColor?.setAttribute("content", "#000000");
    };
  }, [privacyMode]);

  const submitMessage = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || busy) return;

      if (isStopWord(text)) {
        appendMessage("user", text);
        appendMessage("assistant", "Stopped.");
        stopAll(text);
        return;
      }

      const requestedPrivacyMode = privacyModeFromCommand(text);
      if (requestedPrivacyMode !== null) {
        appendMessage("user", text);
        setDraft("");
        setBusy(true);
        try {
          const result = await api.privacy.setEnabled(requestedPrivacyMode);
          updatePrivacyMode(result.enabled);
          const reply = result.enabled
            ? "Privacy Mode is on. Optional external integrations are paused; your device and system network settings are unchanged."
            : "Privacy Mode is off. Optional external integrations are available again.";
          appendMessage("assistant", reply);
          setLastMessage(reply);
          speakReply(reply);
        } catch (error) {
          notify(
            "error",
            error instanceof Error
              ? error.message
              : "Could not change Privacy Mode.",
          );
        } finally {
          setBusy(false);
          setScreen("orb");
        }
        return;
      }

      setBusy(true);
      setVoiceActive(false);
      setDraft("");
      suppressSpeechRef.current = false;
      playAssistantSound();
      setScreen("listening");
      const epoch = stopEpochRef.current;

      try {
        const result = await api.chat.send(text);
        if (stopEpochRef.current !== epoch) return;
        if (result.stopped) {
          stopAssistantAudio();
          setLastMessage("Stopped.");
          return;
        }
        if (!socketConnected) {
          appendMessage("user", text);
          if (result.reply) {
            appendMessage("assistant", result.reply);
            speakReply(result.reply);
          }
        }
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
    },
    [
      appendMessage,
      busy,
      notify,
      socketConnected,
      speakReply,
      stopAll,
      updatePrivacyMode,
    ],
  );

  const sendMessage = useCallback(() => {
    void submitMessage(draft);
  }, [draft, submitMessage]);

  const sendText = useCallback(
    (text: string) => {
      void submitMessage(text);
    },
    [submitMessage],
  );

  const startVoice = useCallback(async () => {
    if (busy) return;

    setBusy(true);
    setVoiceActive(true);
    suppressSpeechRef.current = false;
    playAssistantSound();
    setScreen("listening");
    const epoch = stopEpochRef.current;

    try {
      const result = await api.chat.voice();
      if (stopEpochRef.current !== epoch) return;
      if (result.stopped) {
        stopAssistantAudio();
        setLastMessage("Stopped.");
      } else if (!result.userMessage && result.reply) {
        setLastMessage(result.reply);
        speakReply(result.reply);
      } else if (!result.userMessage) {
        setLastMessage("No speech detected. Try again.");
      } else if (!socketConnected) {
        appendMessage("user", result.userMessage);
        if (result.reply) {
          appendMessage("assistant", result.reply);
          speakReply(result.reply);
        }
      }
      if (result.sleeping) setLastMessage("Going to sleep.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not start listening.",
      );
    } finally {
      setBusy(false);
      setVoiceActive(false);
      setScreen("orb");
    }
  }, [appendMessage, busy, notify, socketConnected, speakReply]);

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

  const handleNewChat = useCallback(async () => {
    stopEpochRef.current += 1;
    suppressSpeechRef.current = false;
    stopSpeaking();
    setMenuOpen(false);
    setChatOpen(true);
    setMessages([]);
    setLastMessage("");
    try {
      const greeting = await api.chat.newChat();
      const text = (greeting?.text || "").trim() || greetingFor(assistantName);
      appendMessage("assistant", text);
      setLastMessage(text);
      speakReply(text);
    } catch {
      const text = greetingFor(assistantName);
      appendMessage("assistant", text);
      setLastMessage(text);
      speakReply(text);
    }
  }, [appendMessage, assistantName, speakReply]);

  const handleCleanHistory = useCallback(async () => {
    if (
      !window.confirm(
        "Delete every saved message and weekly digest? This cannot be undone.",
      )
    ) {
      return;
    }
    stopSpeaking();
    stopEpochRef.current += 1;
    setMessages([]);
    setLastMessage("History cleaned.");
    setMenuOpen(false);
    try {
      const result = await api.history.clear();
      notify(
        "success",
        result.success
          ? "Chat history cleared."
          : "Local chat cleared. Saved history is already turned off.",
      );
    } catch (error) {
      notify(
        "error",
        error instanceof Error
          ? error.message
          : "Local chat cleared, but the saved history could not be deleted.",
      );
    }
  }, [notify]);

  const openSettings = useCallback((tab: MainTab = "personal") => {
    setSettingsTab(tab);
    setSettingsOpen(true);
    setNewsOpen(false);
    setChatOpen(false);
    setMenuOpen(false);
  }, []);

  const openNews = useCallback(() => {
    setNewsOpen(true);
    setSettingsOpen(false);
    setMenuOpen(false);
  }, []);

  useEffect(() => {
    const onKeyUp = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setChatOpen(false);
        setSettingsOpen(false);
        setMenuOpen(false);
        setNewsOpen(false);
        stopSpeaking();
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
          assistantName={assistantName}
          onLaunch={enterMain}
          onRetryAuth={() => void bootstrapAuth()}
        />
      ) : screen === "listening" ? (
        <SiriWaveView
          message={lastMessage}
          assistantName={assistantName}
          privacyMode={privacyMode}
          voiceActive={voiceActive}
          onStop={() => stopAll("stop button")}
        />
      ) : (
        <OrbScreen
          assistantName={assistantName}
          privacyMode={privacyMode}
          draft={draft}
          busy={busy}
          speaking={speaking}
          message={lastMessage}
          wakeStatus={wakeStatus}
          pulseKey={pulseKey}
          onDraftChange={setDraft}
          onSend={sendMessage}
          onVoice={() => void startVoice()}
          onStop={() => stopAll("stop button")}
          onToggleMute={() => void toggleMute()}
          onOpenChat={() => setChatOpen(true)}
          onOpenSettings={() => openSettings("personal")}
          onOpenMenu={() => setMenuOpen(true)}
        />
      )}

      {stage === "main" && (
        <button
          type="button"
          className={`chat-toggle ${chatOpen ? "open" : ""}`}
          onClick={() => setChatOpen((current) => !current)}
          title={chatOpen ? "Hide chat history" : "Show chat history"}
          aria-label={chatOpen ? "Hide chat history" : "Show chat history"}
          aria-expanded={chatOpen}
        >
          <i className={`bi ${chatOpen ? "bi-chevron-right" : "bi-chat-dots"}`} />
        </button>
      )}

      <ChatDrawer
        open={chatOpen}
        messages={messages}
        busy={busy}
        draft={draft}
        privacyMode={privacyMode}
        assistantName={assistantName}
        onDraftChange={setDraft}
        onSend={sendMessage}
        onSendText={sendText}
        onClose={() => setChatOpen(false)}
        onNewChat={() => void handleNewChat()}
        onCleanHistory={() => void handleCleanHistory()}
        onOpenMenu={() => setMenuOpen(true)}
      />

      <QuickMenu
        open={menuOpen}
        messageCount={messages.length}
        assistantName={assistantName}
        onClose={() => setMenuOpen(false)}
        onNewChat={() => void handleNewChat()}
        onOpenNews={openNews}
        onOpenSettings={() => openSettings("personal")}
        onOpenPc={() => openSettings("pc")}
        onOpenProfile={() => openSettings("personal")}
        onOpenHistoryFormat={() => openSettings("history")}
        onCleanHistory={() => void handleCleanHistory()}
      />

      <NewsPanel
        open={newsOpen}
        onClose={() => setNewsOpen(false)}
        notify={notify}
      />

      <SettingsModal
        open={settingsOpen}
        initialTab={settingsTab}
        privacyMode={privacyMode}
        onClose={() => setSettingsOpen(false)}
        notify={notify}
      />

      <ToastStack
        toasts={toasts}
        onDismiss={(id) =>
          setToasts((current) => current.filter((toast) => toast.id !== id))
        }
      />

      {stage === "main" && privacyMode && (
        <div className="privacy-indicator" role="status">
          <i className="bi bi-shield-lock-fill" aria-hidden="true" />
          <span>{assistantName} · Privacy Mode · external integrations paused</span>
        </div>
      )}
    </>
  );
}
