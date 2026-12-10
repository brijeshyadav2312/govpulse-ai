import { Bell, Bookmark } from "lucide-react";
import { JobCard } from "../components/JobCard";
import type { Job } from "../types/job";

interface SavedPageProps {
  savedJobs: Job[];
  onToggleSave: (job: Job) => void;
  onOpenDetail: (job: Job) => void;
  onAskAi: (job: Job) => void;
  onBrowseMatches: () => void;
  onOpenAlerts: () => void;
}

export function SavedPage({
  savedJobs,
  onToggleSave,
  onOpenDetail,
  onAskAi,
  onBrowseMatches,
  onOpenAlerts,
}: SavedPageProps) {
  return (
    <div>
      <header className="screen-head screen-head--compact-mobile">
        <p className="eyebrow">Saved · {savedJobs.length} bookmarked</p>
        <h1>Saved Jobs</h1>
        <p className="lede">Track application deadlines for your bookmarked jobs.</p>
      </header>

      <div className="remind">
        <span className="remind__icon">
          <Bell size={18} />
        </span>
        <div className="remind__body">
          <strong>Get Off-Tab Deadline Alerts</strong>
          <span>
            Connect Telegram or Email in Profile &amp; Stats to receive matched job alerts and deadline reminders even when your browser is closed.
          </span>
        </div>
        <button type="button" className="btn btn--primary btn--sm" onClick={onOpenAlerts}>
          Configure Alerts
        </button>
      </div>

      {savedJobs.length === 0 ? (
        <div className="pcard" style={{ textAlign: "center", padding: "36px 20px" }}>
          <Bookmark size={28} style={{ margin: "0 auto 10px", color: "var(--accent)" }} />
          <h2 style={{ marginBottom: 6 }}>No saved jobs yet</h2>
          <p style={{ color: "var(--muted)", fontSize: 14, marginBottom: 16 }}>
            Bookmark any job in Matches to track its deadline here.
          </p>
          <button type="button" className="btn btn--primary" onClick={onBrowseMatches}>
            Browse Matches
          </button>
        </div>
      ) : (
        <div className="grid">
          {savedJobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              isSaved
              onToggleSave={onToggleSave}
              onOpenDetail={onOpenDetail}
              onAskAi={onAskAi}
            />
          ))}
        </div>
      )}
    </div>
  );
}
