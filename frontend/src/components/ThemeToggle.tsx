import { IconMoon, IconSun } from './Icons';

interface ThemeToggleProps {
  isDark: boolean;
  variant?: 'icon' | 'button';
  id?: string;
  onToggle: () => void;
}

export function ThemeToggle({ isDark, variant = 'icon', id, onToggle }: ThemeToggleProps) {
  if (variant === 'button') {
    return (
      <button
        type="button"
        className="btn btn--ghost btn--block"
        id={id}
        aria-pressed={isDark}
        style={{ marginBottom: 8 }}
        onClick={onToggle}
      >
        <IconMoon className="theme-btn__moon" />
        <IconSun className="theme-btn__sun" />
        <span id="rail-theme-label">{isDark ? 'Light theme' : 'Dark theme'}</span>
      </button>
    );
  }

  return (
    <button
      type="button"
      className="icon-btn"
      id={id}
      aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
      aria-pressed={isDark}
      onClick={onToggle}
    >
      <IconMoon className="theme-btn__moon" />
      <IconSun className="theme-btn__sun" />
    </button>
  );
}
