import {
  Bookmark,
  Bot,
  CalendarClock,
  LayoutGrid,
  Moon,
  RefreshCw,
  Sun,
  User,
} from "lucide-react";
import type { AppTab } from "../types/job";

interface SidebarProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  matchesCount: number;
  upcomingCount: number;
  savedCount: number;
  theme: "light" | "dark";
  onToggleTheme: () => void;
  scanning: boolean;
  onScan: () => void;
}

export function Sidebar({
  activeTab,
  onSelectTab,
  matchesCount,
  upcomingCount,
  savedCount,
  theme,
  onToggleTheme,
  scanning,
  onScan,
}: SidebarProps) {
  return (
    <aside className="rail">
      <a className="brand" href="/" aria-label="GovPulse AI">
        <span className="brand__mark">
          <img src="/govpulse-logo.png" alt="" />
        </span>
        <span>
          GovPulse
          <small>Job Finder</small>
        </span>
      </a>

      <p className="rail__eyebrow">Menu</p>
      <nav className="railnav" aria-label="Main navigation">
        <button
          type="button"
          className={`railnav__item ${activeTab === "matches" ? "is-active" : ""}`}
          onClick={() => onSelectTab("matches")}
        >
          <LayoutGrid size={17} />
          <span>Matches</span>
          <span className="railnav__count">{matchesCount}</span>
        </button>

        <button
          type="button"
          className={`railnav__item ${activeTab === "upcoming" ? "is-active" : ""}`}
          onClick={() => onSelectTab("upcoming")}
        >
          <CalendarClock size={17} />
          <span>Upcoming</span>
          <span className="railnav__count">{upcomingCount}</span>
        </button>

        <button
          type="button"
          className={`railnav__item ${activeTab === "saved" ? "is-active" : ""}`}
          onClick={() => onSelectTab("saved")}
        >
          <Bookmark size={17} />
          <span>Saved</span>
          <span className="railnav__count">{savedCount}</span>
        </button>

        <button
          type="button"
          className={`railnav__item ${activeTab === "assistant" ? "is-active" : ""}`}
          onClick={() => onSelectTab("assistant")}
        >
          <Bot size={17} />
          <span>AI Assistant</span>
        </button>

        <button
          type="button"
          className={`railnav__item ${activeTab === "profile" ? "is-active" : ""}`}
          onClick={() => onSelectTab("profile")}
        >
          <User size={17} />
          <span>Profile &amp; Stats</span>
        </button>
      </nav>

      <div className="rail__foot">
        <button
          type="button"
          className="btn btn--ghost btn--block"
          onClick={onToggleTheme}
        >
          {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          <span>{theme === "dark" ? "Light theme" : "Dark theme"}</span>
        </button>
        <button
          type="button"
          className="btn btn--primary btn--block"
          disabled={scanning}
          onClick={onScan}
        >
          <RefreshCw size={16} className={scanning ? "spin" : ""} />
          <span>{scanning ? "Scanning…" : "Scan latest notices"}</span>
        </button>
        <p className="rail__note">
          Verify all dates and eligibility on the official notification before applying.
        </p>
      </div>
    </aside>
  );
}
