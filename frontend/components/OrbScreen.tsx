"use client";

import { FormEvent } from "react";

import Orb from "@/components/Orb";
import WakeStatusBar from "@/components/WakeStatusBar";
import { ASSISTANT_NAME } from "@/lib/config";
import type { WakeStatus } from "@/lib/types";

interface OrbScreenProps {
  draft: string;
  busy: boolean;
  wakeStatus: WakeStatus;
  pulseKey: number;
  onDraftChange: (value: string) => void;
  onSend: () => void;
  onVoice: () => void;
  onToggleMute: () => void;
  onOpenChat: () => void;
  onOpenSettings: () => void;
}

export default function OrbScreen({
  draft,
  busy,
  wakeStatus,
  pulseKey,
  onDraftChange,
  onSend,
  onVoice,
  onToggleMute,
  onOpenChat,
  onOpenSettings,
}: OrbScreenProps) {
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    onSend();
  };

  return (
    <main className="orb-screen screen-enter">
      <div className="container">
        <section id="Oval" className="mb-4">
          <div className="row">
            <div className="col-md-1" />
            <div className="col-md-10">
              <div className="orb-stage orb-zoom">
                <Orb muted={wakeStatus.muted} pulseKey={pulseKey} />
              </div>

              <h5 className="orb-ask">Ask me anything</h5>

              <div className="col-md-12 mt-3">
                <div className="text-center">
                  <form id="TextInput" onSubmit={handleSubmit}>
                    <input
                      type="text"
                      className="input-field"
                      name="chatbox"
                      id="chatbox"
                      placeholder="type here ... "
                      autoComplete="off"
                      value={draft}
                      onChange={(event) => onDraftChange(event.target.value)}
                      disabled={busy}
                      aria-label="Message Vision"
                    />

                    {draft.trim().length > 0 ? (
                      <button
                        id="SendBtn"
                        className="glow-on-hover"
                        type="submit"
                        title="Send message"
                        disabled={busy}
                      >
                        <i className="bi bi-send" />
                      </button>
                    ) : (
                      <button
                        id="MicBtn"
                        className="glow-on-hover"
                        type="button"
                        title={`Speak to ${ASSISTANT_NAME}`}
                        onClick={onVoice}
                        disabled={busy}
                      >
                        <i className="bi bi-mic" />
                      </button>
                    )}

                    <button
                      id="MuteBtn"
                      type="button"
                      className={`glow-on-hover ${wakeStatus.muted ? "muted" : ""}`}
                      title={
                        wakeStatus.muted
                          ? "Unmute wake-word microphone"
                          : "Mute wake-word microphone"
                      }
                      aria-pressed={wakeStatus.muted}
                      onClick={onToggleMute}
                    >
                      <i
                        className={
                          wakeStatus.muted
                            ? "bi bi-mic-mute-fill"
                            : "bi bi-mic-mute"
                        }
                      />
                    </button>

                    <button
                      id="ChatBtn"
                      type="button"
                      className="glow-on-hover"
                      title="Open chat history"
                      onClick={onOpenChat}
                    >
                      <i className="bi bi-chat-dots" />
                    </button>

                    <button
                      id="SettingsBtn"
                      type="button"
                      className="glow-on-hover"
                      title="Open settings"
                      onClick={onOpenSettings}
                    >
                      <i className="bi bi-gear" />
                    </button>
                  </form>

                  <WakeStatusBar status={wakeStatus} />
                </div>
              </div>
            </div>
            <div className="col-md-1" />
          </div>
        </section>
      </div>
    </main>
  );
}
