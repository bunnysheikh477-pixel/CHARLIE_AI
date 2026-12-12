interface OrbProps {
  muted: boolean;
  pulseKey: number;
}

/** The animated Jarvis hood shown on the main screen. */
export default function Orb({ muted, pulseKey }: OrbProps) {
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
        <span className="circle" />
        <span className="circle" />
        <span className="circle" />
      </div>
    </div>
  );
}
