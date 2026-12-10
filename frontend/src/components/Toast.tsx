import { AlertCircle, CheckCircle2, X } from "lucide-react";

interface ToastProps {
  message: string;
  kind: "ok" | "error";
  onClose: () => void;
}

export function Toast({ message, kind, onClose }: ToastProps) {
  return (
    <div className={`flash ${kind === "error" ? "flash--error" : ""}`} role="status">
      {kind === "error" ? <AlertCircle size={16} /> : <CheckCircle2 size={16} />}
      <span style={{ flex: 1 }}>{message}</span>
      <button
        type="button"
        onClick={onClose}
        aria-label="Dismiss"
        style={{ background: "none", border: 0, cursor: "pointer", padding: 2 }}
      >
        <X size={15} />
      </button>
    </div>
  );
}
