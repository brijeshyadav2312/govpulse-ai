import {
  Bookmark,
  Bot,
  Check,
  ExternalLink,
  Lock,
  Share2,
} from "lucide-react";
import type { Job } from "../types/job";
import { buildWhatsAppShareUrl, deadlineInfo, formatReason } from "../utils/format";
import { OrgLogo } from "./OrgLogo";

interface JobCardProps {
  job: Job;
  isSaved: boolean;
  onToggleSave: (job: Job) => void;
  onOpenDetail: (job: Job) => void;
  onAskAi: (job: Job) => void;
}

export function JobCard({
  job,
  isSaved,
  onToggleSave,
  onOpenDetail,
  onAskAi,
}: JobCardProps) {
  const dl = deadlineInfo(job.last_date);
  const blocked = job.eligible === false || Boolean(job.blocked_by);
  const primaryReason = (job.match_reasons || []).find((r) => r !== "Closing soon");
  const applyHref = blocked
    ? job.official_url || job.apply_url
    : job.apply_url || job.official_url;

  return (
    <article className={`card ${blocked ? "card--blocked" : ""}`}>
      <div className="card__top">
        <OrgLogo organization={job.organization} logoUrl={job.logo_url} />
        <div className="card__org">
          <p className="card__orgname">{job.organization}</p>
          <p className="card__orgmeta">
            {job.org_type}
            {job.role_level ? ` · ${job.role_level}` : ""}
            {job.total_vacancies && job.total_vacancies !== "Not specified"
              ? ` · ${job.total_vacancies} posts`
              : ""}
          </p>
        </div>
        <button
          type="button"
          className={`savebtn ${isSaved ? "is-on" : ""}`}
          onClick={() => onToggleSave(job)}
          aria-label={isSaved ? "Remove bookmark" : "Bookmark job"}
        >
          <Bookmark size={16} />
        </button>
      </div>

      <h3 className="card__title">{job.post_title}</h3>
      <p className="card__pay">
        {job.salary_or_pay_level || "Pay as stated in official notice"}
      </p>

      <div className="card__signals">
        {blocked ? (
          <span className="signal signal--no">
            <Lock size={12} />
            {job.blocked_by || "Not eligible"}
          </span>
        ) : (
          <>
            <span className="signal signal--ok">
              <Check size={12} />
              Eligible
            </span>
            {primaryReason && (
              <span className="signal signal--soft">
                {formatReason(primaryReason)}
              </span>
            )}
          </>
        )}
      </div>

      <div className="card__foot">
        <div className={`card__deadline is-${dl.urgency}`}>
          <strong>{dl.label}</strong>
          <span style={{ color: "var(--muted)" }}>{dl.dateText}</span>
        </div>

        <div className="card__actions">
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => onOpenDetail(job)}
          >
            Details
          </button>
          <button
            type="button"
            className="btn btn--ai btn--sm"
            onClick={() => onAskAi(job)}
          >
            <Bot size={14} />
            Ask AI
          </button>
          <a
            className="btn btn--whatsapp btn--sm"
            href={buildWhatsAppShareUrl(job)}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Share ${job.post_title} on WhatsApp`}
          >
            <Share2 size={14} />
            Share
          </a>
          {applyHref && (
            <a
              className="btn btn--primary btn--sm"
              href={applyHref}
              target="_blank"
              rel="noopener noreferrer"
              style={{ marginLeft: "auto" }}
            >
              {blocked ? "Notice" : "Apply"}
              <ExternalLink size={13} />
            </a>
          )}
        </div>
      </div>
    </article>
  );
}
