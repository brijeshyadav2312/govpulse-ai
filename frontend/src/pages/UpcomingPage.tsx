import { CalendarClock, ExternalLink } from "lucide-react";
import type { UpcomingCycle } from "../types/job";

interface UpcomingPageProps {
  cycles: UpcomingCycle[];
  loading: boolean;
}

export function UpcomingPage({ cycles, loading }: UpcomingPageProps) {
  return (
    <div>
      <header className="screen-head">
        <p className="eyebrow">Upcoming Calendar · {cycles.length} Cycles</p>
        <h1>Upcoming Exam &amp; PSU Calendar</h1>
        <p className="lede">
          Recurring government, PSU, banking, and competitive exam cycles filtered for your degree, stream, and age.
        </p>
      </header>

      {loading ? (
        <div className="pcard">Loading upcoming recruitment cycles…</div>
      ) : cycles.length === 0 ? (
        <div className="pcard">
          No upcoming cycles match your current profile filters. Enable Competitive Exams or update your GATE/branch settings in Profile.
        </div>
      ) : (
        <div className="grid">
          {cycles.map((c) => (
            <article key={c.cycle_id} className="card">
              <div className="card__top">
                <span className="mono">
                  <CalendarClock size={18} />
                </span>
                <div className="card__org">
                  <p className="card__orgname">{c.organization}</p>
                  <p className="card__orgmeta">{c.org_type}</p>
                </div>
                <span className="signal signal--soft">{c.typical_window}</span>
              </div>

              <h3 className="card__title">{c.title}</h3>
              <p className="card__pay">{c.highlights}</p>

              <div className="card__signals">
                {c.max_age_effective !== null && (
                  <span className="signal signal--ok">
                    Max Age: {c.max_age_effective}
                  </span>
                )}
                {c.requires_gate && (
                  <span className="signal signal--soft">Requires GATE</span>
                )}
                <span className="signal signal--soft">
                  {c.eligible_degrees.join(", ")}
                </span>
              </div>

              <div className="card__foot">
                <div className="card__actions">
                  <a
                    className="btn btn--primary btn--sm"
                    href={c.official_portal}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ marginLeft: "auto" }}
                  >
                    Official Portal
                    <ExternalLink size={13} />
                  </a>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
