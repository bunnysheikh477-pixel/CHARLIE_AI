export type MessageRole = "user" | "assistant" | "system";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
  /** Unix milliseconds; used for day separators and message timestamps. */
  createdAt?: number;
}

export interface ChatResponse {
  userMessage: string;
  reply: string;
  sleeping: boolean;
  stopped: boolean;
}

export interface StopResponse {
  status: string;
  reason: string;
}

export interface NewsItem {
  title: string;
  source: string;
  link: string;
  published: string;
}

export interface NewsResponse {
  success: boolean;
  topic: string;
  updatedAt: string;
  items: NewsItem[];
  error: string;
}

export interface CallSettings {
  provider: "phone_link" | "whatsapp" | "twilio";
  country_code: string;
  message: string;
  twilio_sid: string;
  twilio_token: string;
  twilio_from: string;
  twilio_configured: boolean;
}

export interface CallResponse {
  success: boolean;
  message: string;
  number: string;
  contact: string;
}

export type HistoryFormatMode = "off" | "archive" | "clear";

export interface HistoryFormatSettings {
  mode: HistoryFormatMode;
  lastRun: string;
  lastWeek: string;
}

export interface HistoryFormatRunResult {
  success: boolean;
  mode: HistoryFormatMode;
  formattedWeeks: number;
  archivedMessages: number;
  message: string;
  lastRun?: string;
}


export interface GreetingResponse {
  text: string;
  name: string;
}

export interface WakeStatus {
  assistantState: string;
  wakeWordState: string;
  enabled: boolean;
  muted: boolean;
  running?: boolean;
  wakePhrase: string;
  lastError?: string;
  message?: string;
}

export interface AuthStatus {
  available: boolean;
  registered: boolean;
  username: string;
  platform: string;
  error: string;
}

export interface AuthResult {
  authenticated: boolean;
  available: boolean;
  registrationAttempted: boolean;
  message: string;
  attempts: number;
}

export interface Contact {
  id: number;
  name: string;
  phone: string;
}

export interface SystemCommand {
  id: number;
  name: string;
  path: string;
}

export interface WebCommand {
  id: number;
  name: string;
  url: string;
}

export interface Profile {
  name: string;
  designation: string;
  mobile: string;
  email: string;
  city: string;
}

export interface HistoryStatus {
  enabled: boolean;
  uriConfigured: boolean;
  connected: boolean;
  dbName?: string;
  collection?: string;
  error?: string;
}

export interface HistoryMessage {
  role: MessageRole;
  text: string;
  created_at?: string;
}

export interface PcSettings {
  enabled: boolean;
  confirmDangerous: boolean;
}

export interface PcStatus extends PcSettings {
  platform: string;
  release: string;
  machine: string;
  hostname: string;
  user: string;
  home: string;
  cwd: string;
  python: string;
}

export interface PcFileEntry {
  name: string;
  type: "file" | "folder";
  size: number;
  sizeText: string;
  modified: string;
}

export interface PcDirectory {
  path?: string;
  entries?: PcFileEntry[];
  count?: number;
  truncated?: boolean;
  error?: string;
}

export interface PcReadResult {
  path?: string;
  content?: string;
  bytes?: number;
  binary?: boolean;
  truncated?: boolean;
  error?: string;
}

export interface PcSearchResult {
  root?: string;
  query?: string;
  matches?: string[];
  count?: number;
  truncated?: boolean;
  error?: string;
}

export interface PcProcess {
  pid: number | string;
  name: string;
  memory: number;
  memoryText: string;
  cpu: number;
}

export interface PcActionResponse {
  success: boolean;
  message: string;
  data: Record<string, unknown>;
}

export interface PcSystemInfo {
  platform?: string;
  release?: string;
  version?: string;
  machine?: string;
  processor?: string;
  hostname?: string;
  user?: string;
  home?: string;
  cwd?: string;
  python?: string;
  cpuCount?: number;
  cpuPercent?: number;
  uptimeSeconds?: number;
  memory?: {
    total: number;
    available: number;
    percent: number;
    totalText: string;
    availableText: string;
  };
  disks?: {
    device: string;
    mountpoint: string;
    total: number;
    free: number;
    percent: number;
    totalText: string;
    freeText: string;
  }[];
  battery?: { percent: number; plugged: boolean };
}

export type AssistantEvent =
  | { type: "assistant_state"; data: WakeStatus }
  | {
      type: "message";
      data: { role: MessageRole; text: string; silent?: boolean };
    }
  | { type: "display_message"; data: { text: string } }
  | { type: "listening_started"; data: Record<string, never> }
  | { type: "wake_detected"; data: { wakePhrase?: string } }
  | { type: "show_hood"; data: Record<string, never> }
  | { type: "play_sound"; data: Record<string, never> }
  | { type: "privacy_mode"; data: { enabled: boolean } }
  | { type: "stop_speaking"; data: { reason?: string } }
  | { type: "auth"; data: { stage: string; message?: string } };
