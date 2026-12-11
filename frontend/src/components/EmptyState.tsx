import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  actions?: ReactNode;
}

export function EmptyState({ icon, title, description, actions }: EmptyStateProps) {
  return (
    <div className="state">
      <div className="state__icon">{icon}</div>
      <h2>{title}</h2>
      <p>{description}</p>
      {actions ? <div className="state__actions">{actions}</div> : null}
    </div>
  );
}
