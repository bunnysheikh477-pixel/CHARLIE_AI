"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { NewsResponse } from "@/lib/types";

interface NewsPanelProps {
  open: boolean;
  onClose: () => void;
  notify: (kind: "success" | "error", message: string) => void;
}

const TOPICS = [
  { key: "world", label: "World", icon: "bi-globe2" },
  { key: "pakistan", label: "Pakistan", icon: "bi-flag" },
  { key: "india", label: "India", icon: "bi-flag-fill" },
  { key: "tech", label: "Tech", icon: "bi-cpu" },
  { key: "business", label: "Business", icon: "bi-graph-up-arrow" },
  { key: "sports", label: "Sports", icon: "bi-trophy" },
  { key: "ai", label: "AI", icon: "bi-robot" },
];

function formatPublished(value: string): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const diffMinutes = Math.round((Date.now() - date.getTime()) / 60_000);
  if (diffMinutes < 1) return "just now";
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const hours = Math.round(diffMinutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export default function NewsPanel({ open, onClose, notify }: NewsPanelProps) {
  const [topic, setTopic] = useState("world");
  const [news, setNews] = useState<NewsResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(
    async (nextTopic: string, refresh = false) => {
      setLoading(true);
      try {
        const result = await api.news.list(nextTopic, 8, refresh);
        setNews(result);
        if (!result.success) {
          notify("error", result.error || "Could not load the news.");
        }
      } catch (error) {
        notify(
          "error",
          error instanceof Error ? error.message : "Could not load the news.",
        );
      } finally {
        setLoading(false);
      }
    },
    [notify],
  );

  useEffect(() => {
    if (open) void load(topic);
  }, [open, topic, load]);

  if (!open) return null;

  return (
    <div className="modal-backdrop-custom" onClick={onClose}>
      <div
        className="news-modal glass-effect"
        role="dialog"
        aria-modal="true"
        aria-labelledby="news-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="news-header">
          <div>
            <span className="news-kicker">
              <i className="bi bi-broadcast" /> Daily briefing
            </span>
            <h5 id="news-title">Today&apos;s news</h5>
            <p>
              {news?.updatedAt
                ? `Updated ${new Date(news.updatedAt).toLocaleTimeString(undefined, {
                    hour: "numeric",
                    minute: "2-digit",
                  })}`
                : "Fresh headlines from Google News"}
            </p>
          </div>
          <div className="news-header-actions">
            <button
              type="button"
              className="btn btn-sm btn-ghost"
              onClick={() => void load(topic, true)}
              disabled={loading}
              title="Refresh headlines"
            >
              <i className={`bi bi-arrow-clockwise ${loading ? "spin" : ""}`} />
            </button>
            <button
              type="button"
              className="btn btn-sm btn-glow-red"
              onClick={onClose}
              aria-label="Close news"
            >
              <i className="bi bi-x-lg" />
            </button>
          </div>
        </div>

        <div className="news-topics" role="tablist" aria-label="News topics">
          {TOPICS.map((item) => (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={topic === item.key}
              className={`news-topic ${topic === item.key ? "active" : ""}`}
              onClick={() => setTopic(item.key)}
            >
              <i className={`bi ${item.icon}`} />
              {item.label}
            </button>
          ))}
        </div>

        <div className="news-body">
          {loading && !news ? (
            <div className="news-loading">
              <span className="news-spinner" />
              <p>Fetching the latest headlines…</p>
            </div>
          ) : news && news.items.length > 0 ? (
            <ol className="news-list">
              {news.items.map((item, index) => (
                <li key={`${item.link}-${index}`} className="news-card">
                  <span className="news-index">{String(index + 1).padStart(2, "0")}</span>
                  <div className="news-card-body">
                    <a
                      href={item.link}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="news-title"
                    >
                      {item.title}
                    </a>
                    <div className="news-meta">
                      {item.source ? <span>{item.source}</span> : null}
                      {item.published ? (
                        <span>{formatPublished(item.published)}</span>
                      ) : null}
                      <span className="news-open">
                        Read <i className="bi bi-box-arrow-up-right" />
                      </span>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <div className="news-empty">
              <i className="bi bi-cloud-slash" />
              <p>{news?.error || "No headlines available right now."}</p>
              <button
                type="button"
                className="btn btn-sm btn-glow"
                onClick={() => void load(topic, true)}
              >
                Try again
              </button>
            </div>
          )}
        </div>

        <div className="news-footer">
          <i className="bi bi-info-circle" />
          Headlines are cached for 15 minutes. Say{" "}
          <strong>“give me today&apos;s news”</strong> to hear a summary.
        </div>
      </div>
    </div>
  );
}
