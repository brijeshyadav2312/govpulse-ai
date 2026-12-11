import { BrandMark } from './BrandMark';
import { IconBell, IconRefresh } from './Icons';
import { ThemeToggle } from './ThemeToggle';

interface TopbarProps {
  isDark: boolean;
  scanning: boolean;
  onToggleTheme: () => void;
  onOpenReminders: () => void;
  onScan: () => void;
}

export function Topbar({
  isDark,
  scanning,
  onToggleTheme,
  onOpenReminders,
  onScan,
}: TopbarProps) {
  return (
    <header className="topbar">
      <BrandMark />
      <div className="topbar__actions">
        <ThemeToggle isDark={isDark} id="topbar-theme-btn" onToggle={onToggleTheme} />
        <button
          type="button"
          className="icon-btn"
          aria-label="Closing-date reminders"
          onClick={onOpenReminders}
        >
          <IconBell />
        </button>
        <button
          type="button"
          className={`icon-btn${scanning ? ' is-spinning' : ''}`}
          aria-label="Scan the latest notices"
          disabled={scanning}
          onClick={onScan}
        >
          <IconRefresh />
        </button>
      </div>
    </header>
  );
}
