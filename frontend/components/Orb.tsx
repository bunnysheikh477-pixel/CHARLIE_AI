"use client";

import { useEffect } from "react";

interface OrbProps {
  muted: boolean;
  pulseKey: number;
  privacyMode: boolean;
}

interface ParticleInstance {
  pJS: {
    canvas: { el: HTMLCanvasElement };
    fn: { vendors: { destroypJS: () => void } };
  };
}

interface ParticleWindow extends Window {
  particlesJS?: (tagId: string, config: Record<string, unknown>) => void;
  pJSDom?: ParticleInstance[] | null;
}

const PARTICLE_LAYERS = [
  { id: "orb-particles-1", direction: "right", speed: 0.55 },
  { id: "orb-particles-2", direction: "left", speed: 0.55 },
  { id: "orb-particles-3", direction: "right", speed: 0.45 },
] as const;

/** The animated Jarvis hood shown on the main screen. */
export default function Orb({ muted, pulseKey, privacyMode }: OrbProps) {
  useEffect(() => {
    const containerIds = new Set<string>(
      PARTICLE_LAYERS.map((layer) => layer.id),
    );
    let disposed = false;

    void import("particles.js")
      .then(() => {
        if (disposed) return;

        const particleWindow = window as ParticleWindow;
        const initializeParticles = particleWindow.particlesJS;
        if (!initializeParticles) {
          throw new Error("particles.js did not expose its browser API.");
        }

        const color = privacyMode ? "#ff2946" : "#00aaff";
        PARTICLE_LAYERS.forEach((layer) => {
          if (!document.getElementById(layer.id)) return;
          initializeParticles(layer.id, {
            particles: {
              number: { value: 66, density: { enable: false, value_area: 800 } },
              color: { value: color },
              shape: { type: "circle" },
              opacity: { value: 0.8, random: true },
              size: { value: 2.5, random: true },
              line_linked: { enable: false },
              move: {
                enable: true,
                speed: layer.speed,
                direction: layer.direction,
                random: false,
                straight: true,
                out_mode: "bounce",
                bounce: true,
              },
            },
            interactivity: {
              detect_on: "canvas",
              events: {
                onhover: { enable: false, mode: "repulse" },
                onclick: { enable: false, mode: "push" },
                resize: true,
              },
            },
            retina_detect: true,
          });
        });
      })
      .catch((error: unknown) => {
        console.error("Could not initialize orb particles.", error);
      });

    return () => {
      disposed = true;
      const particleWindow = window as ParticleWindow;
      const instances = particleWindow.pJSDom ?? [];
      const ownedInstances = instances.filter((instance) =>
        containerIds.has(instance.pJS.canvas.el.parentElement?.id ?? ""),
      );

      ownedInstances.forEach((instance) =>
        instance.pJS.fn.vendors.destroypJS(),
      );
      particleWindow.pJSDom = instances.filter(
        (instance) => !ownedInstances.includes(instance),
      );
    };
  }, [privacyMode, pulseKey]);

  return (
    <div
      id="JarvisHood"
      key={pulseKey}
      className={`jarvis-hood ${pulseKey > 0 ? "wake-pulse" : ""}`}
      style={
        muted
          ? { filter: "grayscale(0.35) brightness(0.85)" }
          : undefined
      }
      aria-hidden="true"
    >
      <div className="square">
        {[1, 2, 3].map((ring) => (
          <span className="circle" key={ring} />
        ))}
        {PARTICLE_LAYERS.map((layer) => (
          <div
            id={layer.id}
            className="orb-particle-layer"
            key={layer.id}
            aria-hidden="true"
          />
        ))}
      </div>
    </div>
  );
}
