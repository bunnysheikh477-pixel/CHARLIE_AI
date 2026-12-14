"use client";

import type { AuthStatus } from "@/lib/types";
import VisionLoader from "@/components/VisionLoader";

export type StartStage =
  | "booting"
  | "authenticating"
  | "auth_success"
  | "greeting"
  | "launch";

interface StartScreenProps {
  stage: StartStage;
  authInfo: AuthStatus | null;
  authMessage: string;
  assistantName: string;
  onLaunch: () => void;
  onRetryAuth: () => void;
}

export default function StartScreen({
  stage,
  authInfo,
  authMessage,
  assistantName,
  onLaunch,
  onRetryAuth,
}: StartScreenProps) {
  const authRequired = authInfo?.available === true;
  const authUnavailable = authInfo?.available === false;
  const connectionUnknown = authInfo === null;
  const titles: Record<StartStage, string> = {
    booting: "Initializing...",
    authenticating: "Verifying your identity...",
    auth_success: "Identity verified.",
    greeting: `Hello, Welcome Sir.\nI am ${assistantName}.\nHow can I help you`,
    launch: `${assistantName} is ready.`,
  };

  return (
    <main className="start-screen screen-enter">
      <div className="start-visual">
        {stage === "booting" && <VisionLoader />}

        {stage === "authenticating" && (
          <div className="scan-visual">
            <div className="scan-ring" />
            <i className="bi bi-person-bounding-box scan-icon" aria-hidden="true" />
            <div className="scan-line" />
          </div>
        )}

        {stage === "auth_success" && (
          <div className="auth-success">
            <i className="bi bi-check-circle-fill" aria-hidden="true" />
          </div>
        )}

        {stage === "greeting" && (
          <div className="greeting-visual">
            <i className="bi bi-stars" aria-hidden="true" />
          </div>
        )}

        {stage === "launch" && (
          <div className="launch-card">
            <h2>
              {authRequired ? "Authentication required" : `Welcome to ${assistantName}`}
            </h2>
            <p>
              {authRequired
                ? "Face authentication is enabled for this assistant. Verify your identity to continue."
                : "Your local assistant is ready. Launch the interface to start talking or typing commands."}
            </p>

            {!authRequired && (
              <button type="button" className="launch-btn" onClick={onLaunch}>
                Launch {assistantName}
              </button>
            )}

            {(authRequired || connectionUnknown) && (
              <div className={authRequired ? "" : "mt-3"}>
                <button
                  type="button"
                  className={authRequired ? "launch-btn" : "btn btn-sm btn-ghost"}
                  onClick={onRetryAuth}
                >
                  {connectionUnknown ? "Retry connection" : "Retry face authentication"}
                </button>
              </div>
            )}

            {authUnavailable && (
              <p className="auth-note mt-3 mb-0">
                Face authentication is unavailable on this host. Manual launch is enabled.
              </p>
            )}

            {authRequired && (
              <p className="auth-note mt-3 mb-0">
                <i className="bi bi-shield-lock me-2" aria-hidden="true" />
                Access is locked until face verification succeeds.
              </p>
            )}

            {(authMessage || authInfo?.error) && (
              <p className="launch-error mb-0">
                {authMessage || authInfo?.error}
              </p>
            )}
          </div>
        )}
      </div>

      <h1
        id="WishMessage"
        className="start-title siri-message"
        aria-live="polite"
      >
        {titles[stage]}
      </h1>
    </main>
  );
}
