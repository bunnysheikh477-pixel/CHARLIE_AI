"use client";

import { FormEvent, useEffect, useMemo, useRef } from "react";

import type { ChatMessage } from "@/lib/types";

interface ChatDrawerProps {
  open: boolean;
  messages: ChatMessage[];
  busy: boolean;
  draft: string;
  privacyMode: boolean;
  assistantName: string;
  onDraftChange: (value: string) => void;
  onSend: () => void;
  onSendText: (text: string) => void;
  onClose: () => void;
  onNewChat: () => void;
  onCleanHistory: () => void;
  onOpenMenu: () => void;
}

const SUGGESTIONS = [
  { icon: "bi-newspaper", label: "Today's news", prompt: "Give me today's top news" },
  { icon: "bi-telephone", label: "Call random person", prompt: "call random person" },
  { icon: "bi-youtube", label: "Play music", prompt: "play lofi music" },
  { icon: "bi-stars", label: "Surprise me", prompt: "Tell me something interesting" },
];

function startOfDay(value: number): number {
  const date = new Date(value);
  date.setHours(0, 0, 0, 0);
  return date.getTime();
}

function dayLabel(value: number): string {
  const today = startOfDay(Date.now());
  const target = startOfDay(value);
  const diff = Math.round((today - target) / 86_400_000);
  if (diff === 0) return "Today";
  if (diff === 1) return "Yesterday";
  if (diff < 7) {
    return new Date(value).toLocaleDateString(undefined, { weekday: "long" });
  }
  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatTime(value: number): string {
  return new Date(value).toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function ChatDrawer({
  open,
  messages,
  busy,
  draft,
  privacyMode,
  assistantName,
  onDraftChange,
  onSend,
  onSendText,
  onClose,
  onNewChat,
  onCleanHistory,
  onOpenMenu,
}: ChatDrawerProps) {
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const body = bodyRef.current;
    if (body) body.scrollTo({ top: body.scrollHeight, behavior: "smooth" });
  }, [messages, open, busy]);

  const groups = useMemo(() => {
    const result: { day: string; items: ChatMessage[] }[] = [];
    for (const message of messages) {
      const createdAt = message.createdAt ?? Date.now();
      const label = dayLabel(createdAt);
      const last = result[result.length - 1];
      if (last && last.day === label) {
        last.items.push(message);
      } else {
        result.push({ day: label, items: [message] });
      }
    }
    return result;
  }, [messages]);

  if (!open) return null;

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (busy || !draft.trim()) return;
    onSend();
  };

  return (
    <>
      <div className="chat-backdrop" onClick={onClose} aria-hidden="true" />
      <aside
        className="chat-drawer"
        role="dialog"
        aria-modal="true"
        aria-label={`Conversation with ${assistantName}`}
      >
        <div className="chat-drawer-header">
          <div className="chat-brand">
            <div className="chat-avatar" aria-hidden="true">
              <span className="chat-avatar-ring" />
              <i className="bi bi-stars" />
            </div>
            <div>
              <h5>
                {assistantName}
                <span className="chat-online-dot" title="Online" />
              </h5>
              <p>{busy ? "Thinking…" : "Always here for you"}</p>
            </div>
          </div>

          <div className="chat-header-actions">
            <button
              type="button"
              className="chat-icon-btn"
              onClick={onNewChat}
              title="Start a new chat"
              aria-label="Start a new chat"
            >
              <i className="bi bi-plus-lg" />
            </button>
            <button
              type="button"
              className="chat-icon-btn"
              onClick={onOpenMenu}
              title="More options"
              aria-label="More options"
            >
              <i className="bi bi-grid-3x3-gap" />
            </button>
            <button
              type="button"
              className="chat-icon-btn"
              onClick={onClose}
              title="Close chat"
              aria-label="Close chat"
            >
              <i className="bi bi-x-lg" />
            </button>
          </div>
        </div>

        <div className="chat-quickbar" role="toolbar" aria-label="Chat actions">
          <button type="button" className="chat-chip" onClick={onNewChat}>
            <i className="bi bi-file-earmark-plus" /> New chat
          </button>
          <button
            type="button"
            className="chat-chip chat-chip-danger"
            onClick={onCleanHistory}
          >
            <i className="bi bi-eraser" /> Clean
          </button>
          <span className="chat-chip chat-chip-hint">
            <i className="bi bi-mic" /> Say “{assistantName} stop”
          </span>
        </div>

        <div className="chat-drawer-body" id="chat-canvas-body" ref={bodyRef}>
          {messages.length === 0 ? (
            <div className="chat-empty-state">
              <div className="chat-empty-orb" aria-hidden="true">
                <i className="bi bi-stars" />
              </div>
              <h6>Start a conversation</h6>
              <p>
                Ask anything, run a command, or say{" "}
                <strong>“{assistantName.toLowerCase()} stop”</strong> to make me stop instantly.
              </p>
              <div className="chat-suggestions">
                {SUGGESTIONS.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    onClick={() => onSendText(item.prompt)}
                  >
                    <i className={`bi ${item.icon}`} />
                    <span>{item.label}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            groups.map((group) => (
              <div key={`${group.day}-${group.items[0]?.id ?? "day"}`}>
                <div className="chat-day-divider">
                  <span>{group.day}</span>
                </div>
                {group.items.map((message) => {
                  const isUser = message.role === "user";
                  const createdAt = message.createdAt ?? Date.now();
                  return (
                    <div
                      key={message.id}
                      className={`chat-message ${isUser ? "is-user" : "is-assistant"}`}
                    >
                      <div
                        className={`chat-message-avatar ${isUser ? "user" : "assistant"}`}
                        aria-hidden="true"
                      >
                        <i className={`bi ${isUser ? "bi-person" : "bi-stars"}`} />
                      </div>
                      <div className="chat-message-content">
                        <div className="chat-message-meta">
                          <span>{isUser ? "You" : assistantName}</span>
                          <time dateTime={new Date(createdAt).toISOString()}>
                            {formatTime(createdAt)}
                          </time>
                        </div>
                        <div className="chat-bubble">
                          {privacyMode ? "Hidden in Privacy Mode" : message.text}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            ))
          )}

          {busy && (
            <div className="chat-message is-assistant">
              <div className="chat-message-avatar assistant" aria-hidden="true">
                <i className="bi bi-stars" />
              </div>
              <div className="chat-message-content">
                <div className="chat-message-meta">
                  <span>{assistantName}</span>
                  <time>typing</time>
                </div>
                <div className="chat-bubble typing-indicator">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            </div>
          )}
        </div>

        <form className="chat-input" onSubmit={handleSubmit}>
          <div className="chat-input-field">
            <input
              type="text"
              className="input-field"
              value={draft}
              onChange={(event) => onDraftChange(event.target.value)}
              placeholder={`Message ${assistantName}…`}
              autoComplete="off"
              autoFocus
              disabled={busy}
              aria-label={`Message ${assistantName}`}
            />
            <span className="chat-input-hint">
              “{assistantName.toLowerCase()} stop” stops me
            </span>
          </div>
          <button
            type="submit"
            className="glow-on-hover chat-send-btn"
            title="Send message"
            disabled={busy || !draft.trim()}
          >
            <i className="bi bi-send" />
          </button>
        </form>
      </aside>
    </>
  );
}
