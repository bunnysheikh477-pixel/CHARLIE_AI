"use client";

export interface ToastItem {
  id: number;
  kind: "success" | "error";
  message: string;
}

interface ToastStackProps {
  toasts: ToastItem[];
  onDismiss: (id: number) => void;
}

export default function ToastStack({ toasts, onDismiss }: ToastStackProps) {
  if (toasts.length === 0) return null;

  return (
    <div className="toast-stack" aria-live="assertive" aria-atomic="true">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`vision-toast ${toast.kind === "success" ? "success" : ""}`}
          role="alert"
        >
          <i
            className={
              toast.kind === "success"
                ? "bi bi-check-circle-fill"
                : "bi bi-exclamation-triangle-fill"
            }
          />
          <span className="flex-grow-1">{toast.message}</span>
          <button
            type="button"
            className="btn btn-sm p-0 text-white"
            aria-label="Dismiss"
            onClick={() => onDismiss(toast.id)}
          >
            <i className="bi bi-x-lg" />
          </button>
        </div>
      ))}
    </div>
  );
}
