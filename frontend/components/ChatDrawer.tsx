"use client";

import { useEffect, useRef } from "react";

import type { ChatMessage } from "@/lib/types";

interface ChatDrawerProps {
  open: boolean;
  messages: ChatMessage[];
  onClose: () => void;
}

export default function ChatDrawer({ open, messages, onClose }: ChatDrawerProps) {
  const bodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const body = bodyRef.current;
    if (body) body.scrollTop = body.scrollHeight;
  }, [messages, open]);

  if (!open) return null;

  return (
    <>
      <div className="chat-backdrop" onClick={onClose} aria-hidden="true" />
      <aside
        className="chat-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Chat history"
      >
        <div className="chat-drawer-header">
          <h5>Chats</h5>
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
              No messages yet. Ask Vision something to start the conversation.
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
        </div>
      </aside>
    </>
  );
}
