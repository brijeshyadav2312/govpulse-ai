import { useEffect, useRef } from 'react';
import type { JobOpening } from '../types/job';
import { deadlineBits, fmtDate, parseDate } from '../utils/date';
import { formatReason, safeUrl } from '../utils/format';
import { IconCheck, IconClose, IconExternal, IconLock } from './Icons';
import { OrgLogo } from './OrgLogo';
import { SaveButton } from './SaveButton';
import { TrustBadge } from './TrustBadge';

interface DetailSheetProps {
  job: JobOpening | null;
  isSaved: boolean;
  onClose: () => void;
  onToggleSave: (job: JobOpening) => void;
}

export function DetailSheet({ job, isSaved, onClose, onToggleSave }: DetailSheetProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleRef = useRef<HTMLHeadingElement | null>(null);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (job) {
      if (dlg.showModal) {
        if (!dlg.open) dlg.showModal();
      } else {
        dlg.setAttribute('open', '');
      }
      document.body.classList.add('sheet-open');
      titleRef.current?.focus({ preventScroll: true });
    } else {
      if (dlg.open) dlg.close();
      document.body.classList.remove('sheet-open');
    }
    return () => {
      document.body.classList.remove('sheet-open');
    };
  }, [job]);

  const d = job ? deadlineBits(job.last_date) : null;
  const blocked = job ? job.eligible === false || Boolean(job.blocked_by) : false;
  const link = job
    ? safeUrl(blocked ? job.official_url || job.apply_url : job.apply_url || job.official_url)
    : '';
  const notice = job ? safeUrl(job.official_url) : '';
  const actionLabel = blocked ? 'Read official notice' : 'Apply on official site';
  const actionTitle = blocked ? 'Read the official notice for ' : 'Apply for ';
  const added = job ? parseDate(job.discovered_at) : null;
  const exp =
    job && job.min_experience_years != null
      ? Number(job.min_experience_years) <= 0
        ? 'No experience needed'
        : `${job.min_experience_years}+ years`
      : '';
  const reasons = (job?.match_reasons || []).filter((r) => r !== 'Closing soon');
  const checks = job?.unknowns || [];

  const factRows: Array<[string, string]> = job
    ? [
        ['Pay', job.salary_or_pay_level || 'As stated in the notice'],
        ['Vacancies', job.total_vacancies || 'Not stated'],
        ['Qualification', job.qualification || 'See the notice'],
        ['Age limit', job.age_limit || 'As stated in the notice'],
        ['Last date', fmtDate(parseDate(job.last_date))],
        ['Added', added ? fmtDate(added) : ''],
        ['Experience', exp],
        ['Advertisement', job.advt_number || 'Not numbered'],
        ['Branches', (job.domains || []).join(' \u00b7 ') || 'See the notice'],
      ].filter((row): row is [string, string] => Boolean(row[1]))
    : [];

  return (
    <dialog
      ref={dialogRef}
      className="sheet"
      id="sheet"
      aria-labelledby="sheet-title"
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose();
      }}
    >
      {job && d && (
        <div className="sheet__inner" id="sheet-inner">
          <div className="sheet__grip" aria-hidden="true" />
          <div className="sheet__top">
            <OrgLogo
              organization={job.organization}
              logoUrl={job.logo_url}
              logoDomain={job.logo_domain}
            />
            <div className="sheet__org">
              <strong>{job.organization}</strong>
              <span>
                {job.org_type || 'Government'}
                {job.role_level ? ` \u00b7 ${job.role_level}` : ''}
              </span>
            </div>
            <button
              type="button"
              className="icon-btn"
              aria-label="Close the notice details"
              onClick={onClose}
            >
              <IconClose />
            </button>
          </div>

          <div className="sheet__scroll">
            <h2 className="sheet__title" id="sheet-title" tabIndex={-1} ref={titleRef}>
              {job.post_title}
            </h2>
            <div className="sheet__pills">
              <span className="pill">{job.org_type || 'Government'}</span>
              {job.role_level && <span className="pill">{job.role_level}</span>}
              <span className="pill">
                {job.is_competitive_exam ? 'Competitive exam' : 'Direct recruitment'}
              </span>
              <span className="pill">{d.main}</span>
              <TrustBadge trustLevel={job.trust_level} verificationNote={job.verification_note} />
            </div>

            <dl className="fact-grid">
              {factRows.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>

            {job.stale ? (
              <div className="verdict verdict--no">
                <strong>Saved copy</strong>
                <p>
                  This notice is no longer in the current active list. The details below come from
                  your saved snapshot; confirm them on the official notification.
                </p>
              </div>
            ) : blocked ? (
              <div className="verdict verdict--no">
                <strong>
                  <IconLock />
                  Not eligible for you
                </strong>
                <p>{job.blocked_by || 'The stated rules rule this post out for your profile.'}</p>
              </div>
            ) : (
              <div className="verdict verdict--ok">
                <strong>
                  <IconCheck />
                  You are eligible
                </strong>
                {reasons.length || checks.length ? (
                  <div className="verdict__tags">
                    {reasons.map((r) => (
                      <span key={r} className="verdict__tag">
                        {formatReason(r)}
                      </span>
                    ))}
                    {checks.map((r) => (
                      <span key={r} className="verdict__tag verdict__tag--warn">
                        {r}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p>Meets all eligibility criteria for your profile.</p>
                )}
              </div>
            )}

            {job.summary && (
              <>
                <h3 className="sheet__sub">About this notice</h3>
                <p className="sheet__text">{job.summary}</p>
              </>
            )}

            <p className="sheet__source">
              Dates and rules come from the published notice. Always confirm on the official
              notification before you pay a fee or apply.
            </p>
          </div>

          <div className="sheet__foot">
            <SaveButton
              isSaved={isSaved}
              postTitle={job.post_title}
              size="lg"
              onClick={() => onToggleSave(job)}
            />
            {link && (
              <a
                className="btn btn--primary"
                href={link}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`${actionTitle}${job.post_title} (opens the official notice in a new tab)`}
              >
                {actionLabel}
                <IconExternal />
              </a>
            )}
            {notice && notice !== link && (
              <a
                className="btn btn--ghost"
                href={notice}
                target="_blank"
                rel="noopener noreferrer"
              >
                Notice
              </a>
            )}
          </div>
        </div>
      )}
    </dialog>
  );
}
