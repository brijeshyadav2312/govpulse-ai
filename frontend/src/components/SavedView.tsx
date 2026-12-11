import type { JobOpening } from '../types/job';
import { deadlineBits, daysLeft } from '../utils/date';
import { EmptyState } from './EmptyState';
import { IconBell, IconBookmark } from './Icons';
import { SaveButton } from './SaveButton';
import { ScreenHeader } from './ScreenHeader';

interface SavedViewProps {
  savedJobs: JobOpening[];
  notifyEnabled: boolean;
  notifyPermission: NotificationPermission | 'unsupported';
  onToggleNotify: () => void;
  onOpenDetail: (id: string) => void;
  onToggleSave: (job: JobOpening) => void;
  onBrowseMatches: () => void;
}

export function SavedView({
  savedJobs,
  notifyEnabled,
  notifyPermission,
  onToggleNotify,
  onOpenDetail,
  onToggleSave,
  onBrowseMatches,
}: SavedViewProps) {
  const soon = savedJobs.filter((j) => {
    const d = daysLeft(j.last_date);
    return d !== null && d >= 0 && d <= 7;
  }).length;

  let bannerTitle: string;
  let bannerText: string;
  if (!notifyEnabled) {
    bannerTitle = soon
      ? `${soon} ${soon === 1 ? 'saved notice closes' : 'saved notices close'} in the next 7 days`
      : 'Closing dates, watched for you';
    bannerText =
      'Turn on reminders to see an alert 3 days before a saved notice closes while GovPulse is open. The countdown stays visible here either way.';
  } else if (notifyPermission === 'granted') {
    bannerTitle = 'Reminders are on';
    bannerText =
      'While GovPulse is open in this browser, an alert appears 3 days before the last date. The countdown here works even when it is closed.';
  } else if (notifyPermission === 'denied') {
    bannerTitle = 'Reminders are on in Saved';
    bannerText =
      'Your browser has blocked system alerts. Allow notifications in site settings to receive them; the countdown here still works.';
  } else {
    bannerTitle = 'Reminders are on in Saved';
    bannerText =
      'Allow notifications when your browser asks to see alerts 3 days before a deadline while GovPulse is open.';
  }

  return (
    <>
      <ScreenHeader
        eyebrow={
          <>
            Saved · {savedJobs.length} bookmarked
            {soon ? ` · ${soon} closing this week` : ''}
          </>
        }
        title="Saved Jobs"
        lede="Track application deadlines for your bookmarked jobs."
      />

      {savedJobs.length > 0 && (
        <div className="remind">
          <span className="remind__icon">
            <IconBell />
          </span>
          <div className="remind__body">
            <strong>{bannerTitle}</strong>
            <span>{bannerText}</span>
          </div>
          <button
            type="button"
            className={`btn btn--${notifyEnabled ? 'ghost' : 'primary'} btn--sm`}
            aria-pressed={notifyEnabled}
            onClick={onToggleNotify}
          >
            {notifyEnabled ? 'Turn off' : 'Turn on reminders'}
          </button>
        </div>
      )}

      {!savedJobs.length ? (
        <EmptyState
          icon={<IconBookmark />}
          title="No saved jobs yet"
          description="Bookmark any job in Matches to track its application deadline here."
          actions={
            <button type="button" className="btn btn--primary btn--sm" onClick={onBrowseMatches}>
              Browse Matches
            </button>
          }
        />
      ) : (
        <div className="saved-list">
          {savedJobs.map((j) => {
            const d = deadlineBits(j.last_date);
            const days = d.days;
            const cls =
              days === null || days < 0
                ? 'is-closed'
                : days <= 3
                  ? 'is-urgent'
                  : days <= 10
                    ? 'is-soon'
                    : '';
            const big = days === null ? '\u2014' : days < 0 ? 'Closed' : String(days);
            const small = days === null ? 'no date' : days < 0 ? '' : days === 1 ? 'day' : 'days';
            const metaParts = [j.org_type, `Last date ${d.date}`].filter(Boolean);
            if (j.stale) metaParts.push('no longer in the active list');
            const idStr = String(j.id);

            return (
              <article key={idStr} className={`srow${j.stale ? ' srow--stale' : ''}`}>
                <div
                  className={`days ${cls}`}
                  aria-label={
                    days === null ? 'Date not listed' : days < 0 ? 'Closed' : `${days} days left`
                  }
                >
                  <strong>{big}</strong>
                  {small && <span>{small}</span>}
                </div>
                <div className="srow__body">
                  <p className="srow__org">{j.organization}</p>
                  <h3 className="srow__title">{j.post_title}</h3>
                  <p className="srow__meta">{metaParts.join(' \u00b7 ')}</p>
                </div>
                <div className="srow__actions">
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    onClick={() => onOpenDetail(idStr)}
                  >
                    Details
                  </button>
                  <SaveButton
                    isSaved
                    postTitle={j.post_title}
                    onClick={() => onToggleSave(j)}
                  />
                </div>
              </article>
            );
          })}
        </div>
      )}
    </>
  );
}
