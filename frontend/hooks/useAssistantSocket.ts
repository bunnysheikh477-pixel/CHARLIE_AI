"use client";

import { useEffect, useRef, useState } from "react";

import { WS_URL } from "@/lib/config";
import type { AssistantEvent } from "@/lib/types";

/**
 * Keeps a WebSocket connection to the Vision API open and forwards events.
 * Reconnects automatically with a short backoff.
 */
export function useAssistantSocket(
  onEvent: (event: AssistantEvent) => void,
): boolean {
  const handlerRef = useRef(onEvent);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    handlerRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let closed = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      try {
        socket = new WebSocket(WS_URL);
      } catch {
        retryTimer = setTimeout(connect, 3000);
        return;
      }

      socket.onopen = () => setConnected(true);

      socket.onclose = () => {
        setConnected(false);
        if (!closed) {
          retryTimer = setTimeout(connect, 2500);
        }
      };

      socket.onerror = () => {
        socket?.close();
      };

      socket.onmessage = (message) => {
        try {
          const event = JSON.parse(message.data as string) as AssistantEvent;
          handlerRef.current(event);
        } catch {
          // Ignore malformed frames.
        }
      };
    };

    connect();

    return () => {
      closed = true;
      if (retryTimer) clearTimeout(retryTimer);
      socket?.close();
    };
  }, []);

  return connected;
}
