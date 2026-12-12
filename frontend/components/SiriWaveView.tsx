"use client";

import { useEffect, useRef } from "react";

interface SiriWaveViewProps {
  message: string;
}

export default function SiriWaveView({ message }: SiriWaveViewProps) {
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
          color: "#00AAFF",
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
      try {
        wave?.stop();
      } catch {
        // ignore
      }
    };
  }, []);

  return (
    <main className="siri-screen screen-enter">
      <p className="siri-message text-start text-light mb-4" aria-live="polite">
        {message || "Hello, I am Vision"}
      </p>
      <div id="siri-container" ref={containerRef} />
    </main>
  );
}
