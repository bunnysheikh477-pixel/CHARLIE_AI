import { API_BASE_URL } from "@/lib/config";
import type {
  AuthResult,
  AuthStatus,
  ChatResponse,
  Contact,
  GreetingResponse,
  HistoryMessage,
  HistoryStatus,
  Profile,
  SystemCommand,
  WakeStatus,
  WebCommand,
} from "@/lib/types";

class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // Response body was not JSON; keep the status-based message.
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string; desktopFeatures: boolean }>("/api/health"),

  auth: {
    status: () => request<AuthStatus>("/api/auth/status"),
    face: () => request<AuthResult>("/api/auth/face", { method: "POST" }),
  },

  chat: {
    greeting: () => request<GreetingResponse>("/api/chat/greeting"),
    send: (message: string) =>
      request<ChatResponse>("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message }),
      }),
    voice: () => request<ChatResponse>("/api/chat/voice", { method: "POST" }),
  },

  wakeword: {
    status: () => request<WakeStatus>("/api/wakeword/status"),
    start: () => request<WakeStatus>("/api/wakeword/start", { method: "POST" }),
    stop: () => request<WakeStatus>("/api/wakeword/stop", { method: "POST" }),
    mute: (muted: boolean) =>
      request<WakeStatus>("/api/wakeword/mute", {
        method: "POST",
        body: JSON.stringify({ muted }),
      }),
    toggleMute: () =>
      request<WakeStatus>("/api/wakeword/toggle-mute", { method: "POST" }),
    wake: () => request<WakeStatus>("/api/wakeword/wake", { method: "POST" }),
    sleep: () => request<WakeStatus>("/api/wakeword/sleep", { method: "POST" }),
  },

  history: {
    status: () => request<HistoryStatus>("/api/history/status"),
    setEnabled: (enabled: boolean) =>
      request<HistoryStatus>("/api/history/enabled", {
        method: "POST",
        body: JSON.stringify({ enabled }),
      }),
    messages: (limit = 50) =>
      request<{ success: boolean; messages: HistoryMessage[] }>(
        `/api/history?limit=${limit}`,
      ),
    clear: () =>
      request<{ success: boolean }>("/api/history", { method: "DELETE" }),
  },

  contacts: {
    list: () =>
      request<{ success: boolean; contacts: Contact[] }>("/api/contacts"),
    create: (name: string, phone: string) =>
      request<{ success: boolean; message: string; contacts: Contact[] }>(
        "/api/contacts",
        { method: "POST", body: JSON.stringify({ name, phone }) },
      ),
    remove: (id: number) =>
      request<{ success: boolean; contacts: Contact[] }>(
        `/api/contacts/${id}`,
        { method: "DELETE" },
      ),
  },

  systemCommands: {
    list: () =>
      request<{ success: boolean; commands: SystemCommand[] }>(
        "/api/commands/system",
      ),
    create: (name: string, path: string) =>
      request<{ success: boolean; commands: SystemCommand[] }>(
        "/api/commands/system",
        { method: "POST", body: JSON.stringify({ name, path }) },
      ),
    remove: (id: number) =>
      request<{ success: boolean; commands: SystemCommand[] }>(
        `/api/commands/system/${id}`,
        { method: "DELETE" },
      ),
  },

  webCommands: {
    list: () =>
      request<{ success: boolean; commands: WebCommand[] }>("/api/commands/web"),
    create: (name: string, url: string) =>
      request<{ success: boolean; commands: WebCommand[] }>("/api/commands/web", {
        method: "POST",
        body: JSON.stringify({ name, url }),
      }),
    remove: (id: number) =>
      request<{ success: boolean; commands: WebCommand[] }>(
        `/api/commands/web/${id}`,
        { method: "DELETE" },
      ),
  },

  profile: {
    get: () => request<Profile>("/api/profile"),
    update: (profile: Profile) =>
      request<Profile>("/api/profile", {
        method: "PUT",
        body: JSON.stringify(profile),
      }),
  },
};

export { ApiError };
