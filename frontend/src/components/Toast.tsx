import type { ToastState } from '../types/job';
import { IconAlert, IconCheck } from './Icons';

interface ToastProps {
  toast: ToastState | null;
  onDismiss: () => void;
}

export function Toast({ toast, onDismiss }: ToastProps) {
  if (!toast) return null;
  return (
    <div
      id="flash"
      className={`flash${toast.kind === 'error' ? ' flash--error' : ''}`}
      role="status"
    >
      {toast.kind === 'error' ? <IconAlert /> : <IconCheck />}
      <span>{toast.message}</span>
      <button
        type="button"
        className="flash__close"
        aria-label="Dismiss notification"
        onClick={onDismiss}
      >
        ✕
      </button>
    </div>
  );
}
