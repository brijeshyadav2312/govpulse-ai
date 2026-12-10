import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { JobCard } from "../components/JobCard";
import type { Job } from "../types/job";
import { deadlineInfo } from "../utils/format";

interface MatchesPageProps {
  jobs: Job[];
  blocked: Job[];
  loading: boolean;
  savedIds: Set<number>;
  onToggleSave: (job: Job) => void;
  onOpenDetail: (job: Job) => void;
  onAskAi: (job: Job) => void;
  onScan: () => void;
}

export function MatchesPage({
  jobs,
  blocked,
  loading,
  savedIds,
  onToggleSave,
  onOpenDetail,
  onAskAi,
  onScan,
}: MatchesPageProps) {
  const [scope, setScope] = useState<"eligible" | "blocked">("eligible");
  const [query, setQuery] = useState("");
  const [sector, setSector] = useState("All");
  const [sortBy, setSortBy] = useState<"match" | "deadline">("match");

  const activeList = scope === "eligible" ? jobs : blocked;

  const sectors = useMemo(() => {
    const counts: Record<string, number> = { All: activeList.length };
    activeList.forEach((j) => {
      counts[j.org_type] = (counts[j.org_type] || 0) + 1;
    });
    return Object.entries(counts);
  }, [activeList]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = activeList.filter((j) => {
      if (sector !== "All" && j.org_type !== sector) return false;
      if (!q) return true;
      return [
        j.organization,
        j.post_title,
        j.qualification,
        j.org_type,
        j.summary,
        ...(j.domains || []),
      ]
        .join(" ")
        .toLowerCase()
        .includes(q);
    });

    if (sortBy === "deadline") {
      return [...list].sort((a, b) => {
        const da = deadlineInfo(a.last_date).days ?? 9999;
        const db = deadlineInfo(b.last_date).days ?? 9999;
        return da - db;
      });
    }
    return list;
  }, [activeList, query, sector, sortBy]);

  return (
    <div>
      <header className="screen-head screen-head--compact-mobile">
        <p className="eyebrow">
          Matches · {jobs.length} eligible · {blocked.length} excluded
        </p>
        <h1>Eligible Government &amp; PSU Jobs</h1>
        <p className="lede">
          Filtered by your profile. Bookmark any job to track its deadline or ask AI for details.
        </p>
      </header>

      <div className="toolbar">
        <div className="search">
          <Search size={16} />
          <input
            className="input"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search post, organization, or qualification…"
          />
        </div>

        <div className="segmented" role="group" aria-label="Eligibility scope">
          <button
            type="button"
            className={scope === "eligible" ? "is-on" : ""}
            onClick={() => {
              setScope("eligible");
              setSector("All");
            }}
          >
            Eligible ({jobs.length})
          </button>
          <button
            type="button"
            className={scope === "blocked" ? "is-on" : ""}
            onClick={() => {
              setScope("blocked");
              setSector("All");
            }}
          >
            Excluded ({blocked.length})
          </button>
        </div>

        <div className="segmented" role="group" aria-label="Sort order">
          <button
            type="button"
            className={sortBy === "match" ? "is-on" : ""}
            onClick={() => setSortBy("match")}
          >
            Best match
          </button>
          <button
            type="button"
            className={sortBy === "deadline" ? "is-on" : ""}
            onClick={() => setSortBy("deadline")}
          >
            Closing soon
          </button>
        </div>
      </div>

      <div className="chips">
        {sectors.map(([name, count]) => (
          <button
            key={name}
            type="button"
            className={`chip ${sector === name ? "is-on" : ""}`}
            onClick={() => setSector(name)}
          >
            {name === "All" ? "All sectors" : name} ({count})
          </button>
        ))}
      </div>

      {loading ? (
        <div className="pcard">Loading your personalized matches…</div>
      ) : filtered.length === 0 ? (
        <div className="pcard" style={{ textAlign: "center", padding: "36px 20px" }}>
          <h2 style={{ marginBottom: 8 }}>No matching jobs found</h2>
          <p style={{ color: "var(--muted)", fontSize: 14, marginBottom: 16 }}>
            Try clearing your search, switching to Excluded to see why posts were filtered, or scanning for new notices.
          </p>
          <button type="button" className="btn btn--primary" onClick={onScan}>
            Scan latest notices
          </button>
        </div>
      ) : (
        <div className="grid">
          {filtered.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              isSaved={savedIds.has(job.id)}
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
