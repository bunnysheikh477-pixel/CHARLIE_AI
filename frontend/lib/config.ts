const browserOrigin =
  typeof window !== "undefined" && window.location.origin !== "null"
    ? window.location.origin
    : "";

const configuredBase = (process.env.NEXT_PUBLIC_API_BASE_URL || "").trim();

function defaultApiBase(): string {
  if (configuredBase) return configuredBase;
  if (typeof window !== "undefined") {
    const { hostname, port, origin } = window.location;
    const isLocalDev =
      (hostname === "localhost" || hostname === "127.0.0.1") &&
      port !== "8000" &&
      port !== "";
    // Next.js dev server (e.g. :3000) talks to the API on :8000 by default.
    if (isLocalDev) return "http://localhost:8000";
    return origin;
  }
  return "http://localhost:8000";
}

export const API_BASE_URL = defaultApiBase().replace(/\/+$/, "");

const configuredWs = (process.env.NEXT_PUBLIC_WS_URL || "").trim();

export const WS_URL =
  configuredWs || `${API_BASE_URL.replace(/^http/i, "ws")}/ws/events`;

export const ASSISTANT_NAME = "Vision";
export const DEFAULT_WAKE_PHRASE = "Vision, wake up!";
