export type MessageRole = "user" | "assistant" | "system";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
}

export interface ChatResponse {
  userMessage: string;
  reply: string;
  sleeping: boolean;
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

export type AssistantEvent =
  | { type: "assistant_state"; data: WakeStatus }
  | { type: "message"; data: { role: MessageRole; text: string } }
  | { type: "display_message"; data: { text: string } }
  | { type: "listening_started"; data: Record<string, never> }
  | { type: "wake_detected"; data: { wakePhrase?: string } }
  | { type: "show_hood"; data: Record<string, never> }
  | { type: "play_sound"; data: Record<string, never> }
  | { type: "auth"; data: { stage: string; message?: string } };
