import { Bookmark, Bot, Check, ExternalLink, Lock, Share2, X } from "lucide-react";
import type { Job } from "../types/job";
import { buildWhatsAppShareUrl, formatReason } from "../utils/format";
import { OrgLogo } from "./OrgLogo";

interface JobDetailModalProps {
  job: Job | null;
  isSaved: boolean;
  onClose: () => void;
  onToggleSave: (job: Job) => void;
  onAskAi: (job: Job) => void;
}

export function JobDetailModal({
  job,
  isSaved,
  onClose,
  onToggleSave,
  onAskAi,
}: JobDetailModalProps) {
  if (!job) return null;
  const blocked = job.eligible === false || Boolean(job.blocked_by);
  const reasons = (job.match_reasons || []).filter((r) => r !== "Closing soon");
  const link = job.apply_url || job.official_url;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal">
        <div className="modal__head">
          <div style={{ display: "flex", alignItems: "center", gap: 12, minWidth: 0 }}>
            <OrgLogo organization={job.organization} logoUrl={job.logo_url} />
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 13, fontWeight: 650 }}>{job.organization}</div>
              <div style={{ fontSize: 12, color: "var(--muted)" }}>
                {job.org_type}
                {job.advt_number ? ` · ${job.advt_number}` : ""}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onClose}
            aria-label="Close details"
          >
            <X size={18} />
          </button>
        </div>

        <div className="modal__body">
          <h2 style={{ fontSize: 19, marginBottom: 12 }}>{job.post_title}</h2>

          <dl className="facts">
            <div className="fact">
              <dt>Vacancies</dt>
              <dd>{job.total_vacancies || "See notice"}</dd>
            </div>
            <div className="fact">
              <dt>Last Date</dt>
              <dd>{job.last_date}</dd>
            </div>
            <div className="fact">
              <dt>Eligibility</dt>
              <dd>{job.qualification}</dd>
            </div>
            <div className="fact">
              <dt>Age Limit</dt>
              <dd>{job.age_limit}</dd>
            </div>
            <div className="fact">
              <dt>Pay / CTC</dt>
              <dd>{job.salary_or_pay_level}</dd>
            </div>
            <div className="fact">
              <dt>Application Fee</dt>
              <dd>{job.application_fee || "As per notice"}</dd>
            </div>
          </dl>

          {blocked ? (
            <div className="verdict verdict--no">
              <strong>
                <Lock size={15} /> Not eligible for your profile
              </strong>
              <p style={{ fontSize: 13, marginTop: 6 }}>
                {job.blocked_by || "Does not match your current profile filters."}
              </p>
            </div>
          ) : (
            <div className="verdict verdict--ok">
              <strong>
                <Check size={15} /> You are eligible
              </strong>
              {reasons.length > 0 && (
                <div className="verdict__tags">
                  {reasons.map((r) => (
                    <span key={r} className="verdict__tag">
                      {formatReason(r)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {job.selection_process && (
            <p style={{ fontSize: 13, marginTop: 14, color: "var(--text-2)" }}>
              <strong>Selection Process:</strong> {job.selection_process}
            </p>
          )}
          <p style={{ fontSize: 14, marginTop: 10, color: "var(--muted)", lineHeight: 1.6 }}>
            {job.summary}
          </p>
        </div>

        <div className="modal__foot">
          <button
            type="button"
            className={`btn btn--sm ${isSaved ? "btn--primary" : "btn--ghost"}`}
            onClick={() => onToggleSave(job)}
          >
            <Bookmark size={14} />
            {isSaved ? "Saved" : "Save"}
          </button>
          <button
            type="button"
            className="btn btn--ai btn--sm"
            onClick={() => {
              onClose();
              onAskAi(job);
            }}
          >
            <Bot size={14} />
            Ask AI
          </button>
          <a
            className="btn btn--whatsapp btn--sm"
            href={buildWhatsAppShareUrl(job)}
            target="_blank"
            rel="noopener noreferrer"
          >
            <Share2 size={14} />
            Share
          </a>
          {link && (
            <a
              className="btn btn--primary btn--sm"
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              style={{ marginLeft: "auto" }}
            >
              Official Notice
              <ExternalLink size={14} />
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
