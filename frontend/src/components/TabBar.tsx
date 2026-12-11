import type { TabId } from '../types/job';
import { IconBookmark, IconGrid, IconUser } from './Icons';

interface TabBarProps {
  activeTab: TabId;
  savedCount: number;
  onSelectTab: (tab: TabId) => void;
}

export function TabBar({ activeTab, savedCount, onSelectTab }: TabBarProps) {
  return (
    <nav className="tabbar" id="tabbar" aria-label="Main">
      <button
        type="button"
        className={`tabbar__item navitem${activeTab === 'matches' ? ' is-active' : ''}`}
        aria-current={activeTab === 'matches' ? 'page' : undefined}
        onClick={() => onSelectTab('matches')}
      >
        <IconGrid />
        <span>Matches</span>
      </button>

      <button
        type="button"
        className={`tabbar__item navitem${activeTab === 'saved' ? ' is-active' : ''}`}
        aria-current={activeTab === 'saved' ? 'page' : undefined}
        onClick={() => onSelectTab('saved')}
      >
        <IconBookmark />
        <span>Saved</span>
        {savedCount > 0 && (
          <span className="tabbar__badge" id="tab-saved-badge">
            {savedCount}
          </span>
        )}
      </button>

      <button
        type="button"
        className={`tabbar__item navitem${activeTab === 'profile' ? ' is-active' : ''}`}
        aria-current={activeTab === 'profile' ? 'page' : undefined}
        onClick={() => onSelectTab('profile')}
      >
        <IconUser />
        <span>Profile</span>
      </button>
    </nav>
  );
}
