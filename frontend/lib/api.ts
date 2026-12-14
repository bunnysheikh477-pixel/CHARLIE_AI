import { API_BASE_URL } from "@/lib/config";
import type {
  AuthResult,
  AuthStatus,
  CallResponse,
  CallSettings,
  ChatResponse,
  Contact,
  GreetingResponse,
  HistoryFormatRunResult,
  HistoryFormatSettings,
  HistoryMessage,
  HistoryStatus,
  NewsResponse,
  PcActionResponse,
  PcDirectory,
  PcProcess,
  PcReadResult,
  PcSearchResult,
  PcSettings,
  PcStatus,
  PcSystemInfo,
  Profile,
  StopResponse,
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
    newChat: () =>
      request<GreetingResponse>("/api/chat/new", { method: "POST" }),
    send: (message: string) =>
      request<ChatResponse>("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message }),
      }),
    voice: () => request<ChatResponse>("/api/chat/voice", { method: "POST" }),
    stop: (reason = "enough") =>
      request<StopResponse>("/api/chat/stop", {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
  },

  news: {
    list: (topic = "world", limit = 8, refresh = false) =>
      request<NewsResponse>(
        `/api/news?topic=${encodeURIComponent(topic)}&limit=${limit}${
          refresh ? "&refresh=true" : ""
        }`,
      ),
    topics: () =>
      request<{ success: boolean; topics: string[] }>("/api/news/topics"),
  },

  call: {
    getSettings: () => request<CallSettings>("/api/call/settings"),
    updateSettings: (settings: Omit<CallSettings, "twilio_configured">) =>
      request<CallSettings>("/api/call/settings", {
        method: "PUT",
        body: JSON.stringify(settings),
      }),
    place: (target: string) =>
      request<CallResponse>("/api/call", {
        method: "POST",
        body: JSON.stringify({ target }),
      }),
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
    getFormat: () =>
      request<{
        success: boolean;
        settings: HistoryFormatSettings;
        availableModes: HistoryFormatSettings["mode"][];
      }>("/api/history/format"),
    setFormat: (mode: HistoryFormatSettings["mode"]) =>
      request<{ success: boolean; settings: HistoryFormatSettings }>(
        "/api/history/format",
        { method: "PUT", body: JSON.stringify({ mode }) },
      ),
    runFormat: (mode?: HistoryFormatSettings["mode"]) =>
      request<HistoryFormatRunResult>("/api/history/format/run", {
        method: "POST",
        body: JSON.stringify(mode ? { mode } : {}),
      }),
    weeks: (limit = 20) =>
      request<{ success: boolean; weeks: Record<string, unknown>[] }>(
        `/api/history/weeks?limit=${limit}`,
      ),
  },

  privacy: {
    status: () => request<{ enabled: boolean }>("/api/privacy"),
    setEnabled: (enabled: boolean) =>
      request<{ enabled: boolean }>("/api/privacy", {
        method: "PUT",
        body: JSON.stringify({ enabled }),
      }),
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

  pc: {
    status: () => request<PcStatus>("/api/pc/status"),
    settings: () => request<PcSettings>("/api/pc/settings"),
    updateSettings: (settings: Partial<PcSettings>) =>
      request<PcStatus>("/api/pc/settings", {
        method: "PUT",
        body: JSON.stringify(settings),
      }),
    files: (path = "") =>
      request<PcDirectory>(`/api/pc/files?path=${encodeURIComponent(path)}`),
    read: (path: string) =>
      request<PcReadResult>(`/api/pc/read?path=${encodeURIComponent(path)}`),
    search: (query: string, root = "") =>
      request<PcSearchResult>(
        `/api/pc/search?q=${encodeURIComponent(query)}&root=${encodeURIComponent(root)}`,
      ),
    write: (path: string, content: string, append = false) =>
      request<PcActionResponse>("/api/pc/write", {
        method: "POST",
        body: JSON.stringify({ path, content, append }),
      }),
    remove: (path: string) =>
      request<PcActionResponse>("/api/pc/delete", {
        method: "POST",
        body: JSON.stringify({ path }),
      }),
    copy: (source: string, destination: string) =>
      request<PcActionResponse>("/api/pc/copy", {
        method: "POST",
        body: JSON.stringify({ source, destination }),
      }),
    move: (source: string, destination: string) =>
      request<PcActionResponse>("/api/pc/move", {
        method: "POST",
        body: JSON.stringify({ source, destination }),
      }),
    run: (command: string, shell: "cmd" | "powershell" = "cmd", cwd = "") =>
      request<PcActionResponse>("/api/pc/run", {
        method: "POST",
        body: JSON.stringify({ command, shell, cwd, timeout: 30 }),
      }),
    processes: (limit = 60) =>
      request<{ processes: PcProcess[]; count: number }>(
        `/api/pc/processes?limit=${limit}`,
      ),
    closeProcess: (name: string) =>
      request<PcActionResponse>("/api/pc/close-process", {
        method: "POST",
        body: JSON.stringify({ name }),
      }),
    open: (path: string) =>
      request<PcActionResponse>("/api/pc/open", {
        method: "POST",
        body: JSON.stringify({ path }),
      }),
    screenshot: () =>
      request<PcActionResponse>("/api/pc/screenshot", { method: "POST" }),
    systemInfo: () => request<PcSystemInfo>("/api/pc/system-info"),
    network: () =>
      request<{ hostname: string; ip: string; platform: string }>(
        "/api/pc/network",
      ),
    lock: () =>
      request<PcActionResponse>("/api/pc/lock", { method: "POST" }),
  },
};

export { ApiError };
