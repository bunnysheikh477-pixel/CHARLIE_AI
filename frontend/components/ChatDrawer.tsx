"use client";

import { FormEvent, useEffect, useRef } from "react";

import { ASSISTANT_NAME } from "@/lib/config";
import type { ChatMessage } from "@/lib/types";

interface ChatDrawerProps {
  open: boolean;
  messages: ChatMessage[];
  busy: boolean;
  draft: string;
  onDraftChange: (value: string) => void;
  onSend: () => void;
  onClose: () => void;
}

export default function ChatDrawer({
  open,
  messages,
  busy,
  draft,
  onDraftChange,
  onSend,
  onClose,
}: ChatDrawerProps) {
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const body = bodyRef.current;
    if (body) body.scrollTop = body.scrollHeight;
  }, [messages, open, busy]);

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
        aria-label="Conversation"
      >
        <div className="chat-drawer-header">
          <h5>Chat with {ASSISTANT_NAME}</h5>
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={onClose}
            aria-label="Close chat"
          >
            <i className="bi bi-x-lg" />
          </button>
        </div>

        <div className="chat-drawer-body" id="chat-canvas-body" ref={bodyRef}>
          {messages.length === 0 ? (
            <p className="chat-empty">
              Say hello to start the conversation with {ASSISTANT_NAME}.
            </p>
          ) : (
            messages.map((message) => {
              const isUser = message.role === "user";
              return (
                <div
                  key={message.id}
                  className={`message-row ${isUser ? "end" : ""}`}
                >
                  <div className="width-size">
                    <div
                      className={
                        isUser ? "sender_message" : "receiver_message"
                      }
                    >
                      {message.text}
                    </div>
                  </div>
                </div>
              );
            })
          )}

          {busy && (
            <div className="message-row">
              <div className="width-size">
                <div className="receiver_message typing-indicator">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            </div>
          )}
        </div>

        <form className="chat-input" onSubmit={handleSubmit}>
          <input
            type="text"
            className="input-field"
            value={draft}
            onChange={(event) => onDraftChange(event.target.value)}
            placeholder={`Message ${ASSISTANT_NAME}...`}
            autoComplete="off"
            autoFocus
            disabled={busy}
            aria-label="Message Vision"
          />
          <button
            type="submit"
            className="glow-on-hover"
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
