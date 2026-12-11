import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { RELAX } from '../constants/taxonomy';
import type { JobOpening, UserProfile } from '../types/job';
import { deadlineBits, fmtDate, parseDate } from '../utils/date';
import { formatReason, safeUrl } from '../utils/format';
import { IconCheck, IconClose, IconExternal, IconLock } from './Icons';
import { OrgLogo } from './OrgLogo';
import { SaveButton } from './SaveButton';
import { TrustBadge } from './TrustBadge';

interface DetailSheetProps {
  job: JobOpening | null;
  isSaved: boolean;
  userCategory?: UserProfile['category'];
  onClose: () => void;
  onToggleSave: (job: JobOpening) => void;
}

interface FactItem {
  label: string;
  value: string;
  wide?: boolean;
}

function formatFee(raw?: string): string {
  const s = String(raw || '').trim();
  if (!s || /^not specified$/i.test(s)) return 'As per official notification';
  return s;
}

function formatSelection(raw?: string): string {
  const s = String(raw || '').trim();
  if (!s || /^not specified$/i.test(s)) return 'As per official notification';
  return s;
}

export function DetailSheet({
  job,
  isSaved,
  userCategory,
  onClose,
  onToggleSave,
}: DetailSheetProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleRef = useRef<HTMLHeadingElement | null>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const closeTimerRef = useRef<number | null>(null);
  const [renderedJob, setRenderedJob] = useState<JobOpening | null>(job);
  const [isOpenAnim, setIsOpenAnim] = useState(false);

  const finishClose = useCallback(() => {
    const dlg = dialogRef.current;
    if (dlg && dlg.open) dlg.close();
    document.body.classList.remove('sheet-open');
    setRenderedJob(null);
    const opener = openerRef.current;
    openerRef.current = null;
    if (opener?.isConnected) opener.focus({ preventScroll: true });
    onClose();
  }, [onClose]);

  const requestClose = useCallback(() => {
    if (closeTimerRef.current !== null) return;
    setIsOpenAnim(false);
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      finishClose();
      return;
    }
    closeTimerRef.current = window.setTimeout(() => {
      closeTimerRef.current = null;
      finishClose();
    }, 220);
  }, [finishClose]);

  useEffect(() => {
    if (closeTimerRef.current !== null) {
      window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (job) {
      setRenderedJob(job);
      if (!dlg.open) {
        openerRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        if (dlg.showModal) {
          dlg.showModal();
        } else {
          dlg.setAttribute('open', '');
        }
      }
      document.body.classList.add('sheet-open');
      requestAnimationFrame(() => {
        setIsOpenAnim(true);
        titleRef.current?.focus({ preventScroll: true });
      });
    } else if (renderedJob) {
      setIsOpenAnim(false);
      if (dlg.open) dlg.close();
      document.body.classList.remove('sheet-open');
      setRenderedJob(null);
      const opener = openerRef.current;
      openerRef.current = null;
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    }
    return () => {
      document.body.classList.remove('sheet-open');
    };
  }, [job]);

  const trapFocus = (e: KeyboardEvent<HTMLDialogElement>) => {
    if (e.key !== 'Tab') return;
    const dlg = dialogRef.current;
    if (!dlg) return;
    const focusables = Array.from(
      dlg.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (!dlg.contains(document.activeElement)) {
      e.preventDefault();
      first.focus();
    } else if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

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
      : 'See the notice';

  const relax = userCategory ? RELAX[userCategory] || 0 : 0;
  const ageText = (() => {
    if (!job) return '';
    const base = job.age_limit || 'As stated in the notice';
    if (job.max_age_general != null && relax > 0 && userCategory) {
      if (!new RegExp(`\\b${userCategory}\\b`, 'i').test(base)) {
        const catLabel = userCategory === 'OBC' ? 'OBC-NCL' : userCategory;
        return `${base} (${catLabel}: up to ${job.max_age_general + relax} yrs)`;
      }
    }
    return base;
  })();

  const reasons = (job?.match_reasons || []).filter((r) => r !== 'Closing soon');
  const checks = job?.unknowns || [];

  const factRows: FactItem[] = job
    ? [
        { label: 'Location', value: job.state || 'All India' },
        { label: 'Vacancies', value: job.total_vacancies || 'Not stated' },
        { label: 'Pay', value: job.salary_or_pay_level || 'As stated in the notice' },
        { label: 'Experience', value: exp },
        { label: 'Age limit', value: ageText },
        { label: 'Last date', value: fmtDate(parseDate(job.last_date)) },
        { label: 'Advertisement', value: job.advt_number || 'Not numbered' },
        { label: 'Added', value: added ? fmtDate(added) : 'Recently' },
        { label: 'Qualification', value: job.qualification || 'See the notice', wide: true },
        { label: 'Application fee', value: formatFee(job.application_fee), wide: true },
        { label: 'Selection process', value: formatSelection(job.selection_process), wide: true },
        { label: 'Branches', value: (job.domains || []).join(' \u00b7 ') || 'See the notice', wide: true },
      ]
    : [];

  return (
    <dialog
      ref={dialogRef}
      className={`sheet${isOpenAnim ? ' is-open' : ''}`}
      id="sheet"
      aria-labelledby="sheet-title"
      aria-modal="true"
      onCancel={(e) => {
        e.preventDefault();
        requestClose();
      }}
      onKeyDown={trapFocus}
      onClick={(e) => {
        if (e.target === dialogRef.current) requestClose();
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
              onClick={requestClose}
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
              <span className="pill">{job.state || 'All India'}</span>
              {job.role_level && <span className="pill">{job.role_level}</span>}
              <span className="pill">
                {job.is_competitive_exam ? 'Competitive exam' : 'Direct recruitment'}
              </span>
              {Boolean(job.requires_gate) && <span className="pill">GATE required</span>}
              <span className="pill">{d.main}</span>
              <TrustBadge trustLevel={job.trust_level} verificationNote={job.verification_note} />
            </div>

            <dl className="fact-grid">
              {factRows.map((item) => (
                <div
                  key={item.label}
                  className={item.wide ? 'fact-grid__wide' : undefined}
                >
                  <dt>{item.label}</dt>
                  <dd>{item.value}</dd>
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
                        {formatReason(r)}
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

            {job.verification_note && (
              <p className="sheet__verify">
                <strong>Source check:</strong> {job.verification_note}
              </p>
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
