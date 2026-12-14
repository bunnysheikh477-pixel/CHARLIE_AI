"use client";

interface QuickMenuAction {
  key: string;
  icon: string;
  title: string;
  description: string;
  tone?: "danger" | "primary";
  onSelect: () => void;
}

interface QuickMenuProps {
  open: boolean;
  messageCount: number;
  assistantName: string;
  onClose: () => void;
  onNewChat: () => void;
  onOpenNews: () => void;
  onOpenSettings: () => void;
  onOpenPc: () => void;
  onOpenProfile: () => void;
  onOpenHistoryFormat: () => void;
  onCleanHistory: () => void;
}

export default function QuickMenu({
  open,
  messageCount,
  assistantName,
  onClose,
  onNewChat,
  onOpenNews,
  onOpenSettings,
  onOpenPc,
  onOpenProfile,
  onOpenHistoryFormat,
  onCleanHistory,
}: QuickMenuProps) {
  if (!open) return null;

  const actions: QuickMenuAction[] = [
    {
      key: "new",
      icon: "bi-plus-circle",
      title: "New chat",
      description: "Start fresh and clear the conversation context",
      onSelect: onNewChat,
    },
    {
      key: "news",
      icon: "bi-newspaper",
      title: "Daily news",
      description: "Today's headlines, updated through the day",
      onSelect: onOpenNews,
    },
    {
      key: "settings",
      icon: "bi-gear",
      title: "Settings",
      description: "History, commands, phone book and voice",
      onSelect: onOpenSettings,
    },
    {
      key: "pc",
      icon: "bi-pc-display",
      title: "PC access",
      description: "Files, shell commands, screenshots and processes",
      onSelect: onOpenPc,
    },
    {
      key: "profile",
      icon: "bi-person-badge",
      title: "Profile",
      description: "Your name, contact details and city",
      onSelect: onOpenProfile,
    },
    {
      key: "format",
      icon: "bi-calendar2-week",
      title: "Weekly history format",
      description: "Archive or clean old chats every week",
      onSelect: onOpenHistoryFormat,
    },
    {
      key: "clean",
      icon: "bi-eraser",
      title: "Clean history",
      description: "Delete every saved message and digest",
      tone: "danger",
      onSelect: onCleanHistory,
    },
  ];

  return (
    <>
      <div className="quickmenu-backdrop" onClick={onClose} aria-hidden="true" />
      <aside
        className="quickmenu"
        role="dialog"
        aria-modal="true"
        aria-label={`${assistantName} quick menu`}
      >
        <div className="quickmenu-header">
          <div>
            <h5>Quick menu</h5>
            <p>{messageCount} message{messageCount === 1 ? "" : "s"} in this chat</p>
          </div>
          <button
            type="button"
            className="chat-icon-btn"
            onClick={onClose}
            aria-label="Close menu"
          >
            <i className="bi bi-x-lg" />
          </button>
        </div>

        <div className="quickmenu-list">
          {actions.map((action) => (
            <button
              key={action.key}
              type="button"
              className={`quickmenu-item ${action.tone ?? ""}`}
              onClick={() => {
                onClose();
                action.onSelect();
              }}
            >
              <span className="quickmenu-icon">
                <i className={`bi ${action.icon}`} />
              </span>
              <span className="quickmenu-text">
                <strong>{action.title}</strong>
                <small>{action.description}</small>
              </span>
              <i className="bi bi-chevron-right quickmenu-chevron" />
            </button>
          ))}
        </div>

        <div className="quickmenu-footer">
          <i className="bi bi-mic" />
          Tip: say <strong>“{assistantName} stop”</strong> to stop the current task and
          return to the main screen.
        </div>
      </aside>
    </>
  );
}
