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

interface MobileNavProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  savedCount: number;
  theme: "light" | "dark";
  onToggleTheme: () => void;
  scanning: boolean;
  onScan: () => void;
}

export function MobileTopbar({
  theme,
  onToggleTheme,
  scanning,
  onScan,
}: Pick<MobileNavProps, "theme" | "onToggleTheme" | "scanning" | "onScan">) {
  return (
    <header className="topbar">
      <a className="brand" href="/" aria-label="GovPulse AI">
        <span className="brand__mark">
          <img src="/govpulse-logo.png" alt="" />
        </span>
        <span>GovPulse</span>
      </a>
      <div className="topbar__actions">
        <button
          type="button"
          className="icon-btn"
          onClick={onToggleTheme}
          aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
        >
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <button
          type="button"
          className="icon-btn"
          disabled={scanning}
          onClick={onScan}
          aria-label="Scan latest notices"
        >
          <RefreshCw size={18} className={scanning ? "spin" : ""} />
        </button>
      </div>
    </header>
  );
}

export function MobileTabbar({
  activeTab,
  onSelectTab,
  savedCount,
}: Pick<MobileNavProps, "activeTab" | "onSelectTab" | "savedCount">) {
  return (
    <nav className="tabbar" aria-label="Mobile navigation">
      <button
        type="button"
        className={`tabbar__item ${activeTab === "matches" ? "is-active" : ""}`}
        onClick={() => onSelectTab("matches")}
      >
        <LayoutGrid size={20} />
        <span>Matches</span>
      </button>
      <button
        type="button"
        className={`tabbar__item ${activeTab === "upcoming" ? "is-active" : ""}`}
        onClick={() => onSelectTab("upcoming")}
      >
        <CalendarClock size={20} />
        <span>Upcoming</span>
      </button>
      <button
        type="button"
        className={`tabbar__item ${activeTab === "saved" ? "is-active" : ""}`}
        onClick={() => onSelectTab("saved")}
      >
        <Bookmark size={20} />
        <span>Saved</span>
        {savedCount > 0 && <span className="tabbar__badge">{savedCount}</span>}
      </button>
      <button
        type="button"
        className={`tabbar__item ${activeTab === "assistant" ? "is-active" : ""}`}
        onClick={() => onSelectTab("assistant")}
      >
        <Bot size={20} />
        <span>Ask AI</span>
      </button>
      <button
        type="button"
        className={`tabbar__item ${activeTab === "profile" ? "is-active" : ""}`}
        onClick={() => onSelectTab("profile")}
      >
        <User size={20} />
        <span>Profile</span>
      </button>
    </nav>
  );
}
