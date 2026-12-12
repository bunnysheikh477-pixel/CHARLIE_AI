"use client";

import type { WakeStatus } from "@/lib/types";

interface WakeStatusBarProps {
  status: WakeStatus;
}

function badgeClass(status: WakeStatus): string {
  if (status.muted) return "status-muted";
  switch (status.assistantState) {
    case "ACTIVATING":
      return "status-activating";
    case "LISTENING":
      return "status-listening";
    case "ACTIVE":
      return "status-active";
    default:
      return "status-sleeping";
  }
}

function micText(status: WakeStatus): string {
  if (status.muted) return "Mic: muted";
  switch (status.wakeWordState) {
    case "listening":
      return "Mic: listening for wake word";
    case "starting":
      return "Mic: starting...";
    case "error":
      return `Mic: error${status.lastError ? ` - ${status.lastError}` : ""}`;
    case "stopped":
      return "Mic: off";
    default:
      return `Mic: ${status.wakeWordState}`;
  }
}

export default function WakeStatusBar({ status }: WakeStatusBarProps) {
  const label = status.muted
    ? `${status.assistantState} (Muted)`
    : status.assistantState;

  return (
    <div className="wakeword-status-bar mt-3" aria-live="polite">
      <span
        id="AssistantStateBadge"
        className={`status-badge ${badgeClass(status)}`}
      >
        {label}
      </span>
      <span id="WakeWordStatusText" className="status-text">
        Wake word: &quot;{status.wakePhrase || "Vision, wake up!"}&quot;
      </span>
      <span id="MicStatusText" className="status-text">
        {micText(status)}
      </span>
    </div>
  );
}
