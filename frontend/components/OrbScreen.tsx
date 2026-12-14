"use client";

import { FormEvent } from "react";

import Orb from "@/components/Orb";
import WakeStatusBar from "@/components/WakeStatusBar";
import type { WakeStatus } from "@/lib/types";

interface OrbScreenProps {
  assistantName: string;
  privacyMode: boolean;
  draft: string;
  busy: boolean;
  speaking: boolean;
  message: string;
  wakeStatus: WakeStatus;
  pulseKey: number;
  onDraftChange: (value: string) => void;
  onSend: () => void;
  onVoice: () => void;
  onStop: () => void;
  onToggleMute: () => void;
  onOpenChat: () => void;
  onOpenSettings: () => void;
  onOpenMenu: () => void;
}

export default function OrbScreen({
  assistantName,
  privacyMode,
  draft,
  busy,
  speaking,
  message,
  wakeStatus,
  pulseKey,
  onDraftChange,
  onSend,
  onVoice,
  onStop,
  onToggleMute,
  onOpenChat,
  onOpenSettings,
  onOpenMenu,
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
                <Orb
                  muted={wakeStatus.muted}
                  pulseKey={pulseKey}
                  privacyMode={privacyMode}
                />
              </div>

              <h5 className="orb-ask">Ask me anything</h5>

              {message ? <p className="orb-message">{message}</p> : null}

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
                      aria-label={`Message ${assistantName}`}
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
                      <>
                        <button
                          id="MicBtn"
                          className="glow-on-hover"
                          type="button"
                          title={`Speak to ${assistantName}`}
                          onClick={onVoice}
                          disabled={busy}
                        >
                          <i className="bi bi-mic" />
                        </button>
                        {speaking && (
                          <button
                            id="StopBtn"
                            className="glow-on-hover voice-stop-control"
                            type="button"
                            title="Stop speaking"
                            aria-label="Stop speaking"
                            onClick={onStop}
                          >
                            <i className="bi bi-stop-fill" />
                          </button>
                        )}
                      </>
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

                    <button
                      id="MenuBtn"
                      type="button"
                      className="glow-on-hover"
                      title="Quick menu"
                      aria-label="Open quick menu"
                      onClick={onOpenMenu}
                    >
                      <i className="bi bi-grid-3x3-gap" />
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
