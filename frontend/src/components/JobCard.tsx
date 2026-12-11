import { useEffect, useRef } from 'react';
import type { JobOpening } from '../types/job';
import { deadlineBits } from '../utils/date';
import { formatReason, safeUrl, short } from '../utils/format';
import { IconCheck, IconClock, IconExternal, IconLock } from './Icons';
import { OrgLogo } from './OrgLogo';
import { SaveButton } from './SaveButton';
import { TrustBadge } from './TrustBadge';

interface JobCardProps {
  job: JobOpening;
  isSaved: boolean;
  isNew: boolean;
  onToggleSave: (job: JobOpening) => void;
  onOpenDetail: (id: string) => void;
  onMarkViewed: (id: string) => void;
}

export function JobCard({
  job,
  isSaved,
  isNew,
  onToggleSave,
  onOpenDetail,
  onMarkViewed,
}: JobCardProps) {
  const d = deadlineBits(job.last_date);
  const blocked = job.eligible === false || Boolean(job.blocked_by);
  const link = safeUrl(blocked ? job.official_url || job.apply_url : job.apply_url || job.official_url);
  const actionLabel = blocked ? 'Notice' : 'Apply';
  const actionTitle = blocked ? 'Read the official notice for ' : 'Apply for ';
  const vacMatch = String(job.total_vacancies || '').match(/\d+/);
  const vac = vacMatch ? String(job.total_vacancies).replace(/[^\d]/g, '') : '';
  const reason = (job.match_reasons || []).filter((r) => r !== 'Closing soon')[0];
  const cleanReason = reason ? formatReason(reason) : '';
  const unknown = (job.unknowns || [])[0];
  const idStr = String(job.id);
  const cardRef = useRef<HTMLElement | null>(null);

  // Clear "New" only after the card stays visible in the viewport for 3 seconds.
  useEffect(() => {
    if (!isNew) return;
    const el = cardRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;

    let timer: number | null = null;
    let inView = false;

    const clearTimer = () => {
      if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
      }
    };

    const armIfVisible = () => {
      clearTimer();
      if (inView && document.visibilityState === 'visible') {
        timer = window.setTimeout(() => {
          onMarkViewed(idStr);
        }, 3000);
      }
    };

    const obs = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        inView = Boolean(entry && entry.isIntersecting && entry.intersectionRatio >= 0.45);
        armIfVisible();
      },
      { threshold: [0.45] },
    );
    obs.observe(el);
    document.addEventListener('visibilitychange', armIfVisible);

    return () => {
      clearTimer();
      obs.disconnect();
      document.removeEventListener('visibilitychange', armIfVisible);
    };
  }, [isNew, idStr, onMarkViewed]);

  return (
    <article
      ref={cardRef}
      className={`card${blocked ? ' card--blocked' : ''}`}
      data-card={idStr}
      onClick={() => onMarkViewed(idStr)}
    >
      <div className="card__top">
        <OrgLogo
          organization={job.organization}
          logoUrl={job.logo_url}
          logoDomain={job.logo_domain}
        />
        <div className="card__org">
          <p className="card__orgname">{job.organization}</p>
          <p className="card__orgmeta">
            {job.org_type || 'Government'}
            {job.role_level ? ` \u00b7 ${job.role_level}` : ''}
          </p>
        </div>
        <SaveButton
          isSaved={isSaved}
          postTitle={job.post_title}
          onClick={(e) => {
            e.stopPropagation();
            onMarkViewed(idStr);
            onToggleSave(job);
          }}
        />
      </div>

      <h2 className="card__title">{job.post_title}</h2>

      {vac && (
        <div className="card__lead">
          <strong>{vac}</strong>
          <span>{vac === '1' ? 'post' : 'posts'}</span>
        </div>
      )}

      <p className="card__pay">
        {short(job.salary_or_pay_level || 'Pay as stated in the notice', 70)}
      </p>

      <div className="card__signal">
        {isNew && (
          <span className="signal signal--new" title="New since your last visit">
            <span>New</span>
          </span>
        )}
        <TrustBadge trustLevel={job.trust_level} verificationNote={job.verification_note} />
        {blocked ? (
          <span className="signal signal--no">
            <IconLock />
            <span>{short(job.blocked_by || 'Not eligible for this post', 64)}</span>
          </span>
        ) : (
          <>
            <span className="signal signal--ok">
              <IconCheck />
              <span>Eligible</span>
            </span>
            {cleanReason && (
              <span className="signal signal--soft">
                <span>{short(cleanReason, 44)}</span>
              </span>
            )}
            {unknown && (
              <span className="signal signal--soft" title={(job.unknowns || []).join(' ')}>
                <span>Verify on notice</span>
              </span>
            )}
          </>
        )}
      </div>

      <div className="card__foot">
        <span className={`deadline ${d.cls}`}>
          <span className="deadline__main">
            <IconClock />
            {d.main}
          </span>
          <span className="deadline__date">{d.date}</span>
        </span>
        <div className="card__actions">
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={(e) => {
              e.stopPropagation();
              onMarkViewed(idStr);
              onOpenDetail(idStr);
            }}
          >
            Details
          </button>
          {link && (
            <a
              className="btn btn--primary btn--sm"
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`${actionTitle}${job.post_title} on the official notice (opens in a new tab)`}
            >
              {actionLabel}
              <IconExternal />
            </a>
          )}
        </div>
      </div>
    </article>
  );
}
