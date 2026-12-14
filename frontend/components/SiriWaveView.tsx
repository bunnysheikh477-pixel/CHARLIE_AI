"use client";

import { useEffect, useRef } from "react";

interface SiriWaveViewProps {
  message: string;
  assistantName: string;
  privacyMode: boolean;
  voiceActive: boolean;
  onStop: () => void;
}

export default function SiriWaveView({
  message,
  assistantName,
  privacyMode,
  voiceActive,
  onStop,
}: SiriWaveViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let wave: import("siriwave").default | null = null;
    let disposed = false;

    import("siriwave")
      .then((module) => {
        const SiriWave = module.default;
        if (disposed || !containerRef.current) return;
        wave = new SiriWave({
          container: containerRef.current,
          width: 800,
          height: 200,
          style: "ios9",
          color: privacyMode ? "#ff2946" : "#00AAFF",
          amplitude: 1.1,
          speed: 0.5,
          autostart: true,
        });
      })
      .catch(() => {
        // Canvas animation is decorative; the text still works without it.
      });

    return () => {
      disposed = true;
      wave?.stop();
    };
  }, [privacyMode]);

  return (
    <main className="siri-screen screen-enter">
      <p className="siri-message text-start text-light mb-4" aria-live="polite">
        {message || `Hello, I am ${assistantName}`}
      </p>
      <div id="siri-container" ref={containerRef} aria-hidden="true" />
      <div className="siri-voice-controls" role="group" aria-label="Voice controls">
        <div
          className={`siri-mic-indicator ${voiceActive ? "active" : ""}`}
          role="status"
          aria-label={voiceActive ? "Microphone is active" : "Microphone is idle"}
        >
          <i className="bi bi-mic-fill" aria-hidden="true" />
        </div>
        <button
          type="button"
          className="siri-stop-button"
          onClick={onStop}
          aria-label="Stop current voice task"
          title="Stop"
        >
          <i className="bi bi-stop-fill" aria-hidden="true" />
          <span>Stop</span>
        </button>
      </div>
    </main>
  );
}
