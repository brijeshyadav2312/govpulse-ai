import type { ReactNode } from 'react';

interface ScreenHeaderProps {
  eyebrow: ReactNode;
  title: string;
  lede: string;
}

export function ScreenHeader({ eyebrow, title, lede }: ScreenHeaderProps) {
  return (
    <header className="screen-head screen-head--compact-mobile">
      <p className="eyebrow">{eyebrow}</p>
      <h1 tabIndex={-1}>{title}</h1>
      <p className="lede">{lede}</p>
    </header>
  );
}
