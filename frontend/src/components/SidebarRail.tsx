import type { TabId } from '../types/job';
import { BrandMark } from './BrandMark';
import { IconBookmark, IconGrid, IconRefresh, IconUser } from './Icons';
import { ThemeToggle } from './ThemeToggle';

interface SidebarRailProps {
  activeTab: TabId;
  matchedCount: number;
  savedCount: number;
  isDark: boolean;
  scanning: boolean;
  onSelectTab: (tab: TabId) => void;
  onToggleTheme: () => void;
  onScan: () => void;
}

export function SidebarRail({
  activeTab,
  matchedCount,
  savedCount,
  isDark,
  scanning,
  onSelectTab,
  onToggleTheme,
  onScan,
}: SidebarRailProps) {
  return (
    <aside className="rail">
      <BrandMark subtitle="AI notice desk" className="rail__brand" />

      <p className="rail__eyebrow">Menu</p>
      <nav className="railnav" aria-label="Main">
        <button
          type="button"
          className={`railnav__item navitem${activeTab === 'matches' ? ' is-active' : ''}`}
          aria-current={activeTab === 'matches' ? 'page' : undefined}
          onClick={() => onSelectTab('matches')}
        >
          <IconGrid />
          <span>Matches</span>
          <span className="railnav__count" id="rail-count">
            {matchedCount}
          </span>
        </button>

        <button
          type="button"
          className={`railnav__item navitem${activeTab === 'saved' ? ' is-active' : ''}`}
          aria-current={activeTab === 'saved' ? 'page' : undefined}
          onClick={() => onSelectTab('saved')}
        >
          <IconBookmark />
          <span>Saved</span>
          <span className="railnav__count" id="rail-saved-count">
            {savedCount}
          </span>
        </button>

        <button
          type="button"
          className={`railnav__item navitem${activeTab === 'profile' ? ' is-active' : ''}`}
          aria-current={activeTab === 'profile' ? 'page' : undefined}
          onClick={() => onSelectTab('profile')}
        >
          <IconUser />
          <span>Profile</span>
        </button>
      </nav>

      <div className="rail__foot">
        <ThemeToggle
          isDark={isDark}
          variant="button"
          id="rail-theme-btn"
          onToggle={onToggleTheme}
        />

        <button
          type="button"
          className={`btn btn--primary btn--block${scanning ? ' is-spinning' : ''}`}
          disabled={scanning}
          onClick={onScan}
        >
          <IconRefresh />
          {scanning ? 'Scanning feeds…' : 'Scan latest notices'}
        </button>

        <p className="rail__note">
          Verify all dates and eligibility on the official notification before applying.
        </p>
      </div>
    </aside>
  );
}
