import {
  DEGREE_LABELS,
  EXPERIENCE,
  RELAX,
  SECTORS,
  STREAM_LABELS,
} from '../constants/taxonomy';
import type { UserProfile } from '../types/job';
import { fmtDate, parseDate } from '../utils/date';
import { initials, short } from '../utils/format';
import { LS, readStore } from '../utils/storage';
import { IconDevice, IconPencil } from './Icons';
import { ProfileAvatar, type AvatarId } from './ProfileAvatar';

interface ProfileViewProps {
  profile: UserProfile;
  avatarId: AvatarId;
  matchedCount: number;
  blockedCount: number;
  savedCount: number;
  loadedAt: Date | null;
  notifyEnabled: boolean;
  notifyPermission: NotificationPermission | 'unsupported';
  scanning: boolean;
  onEditProfile: () => void;
  onOpenAvatarPicker: () => void;
  onToggleNotify: () => void;
  onScan: () => void;
  onRefreshShortlist: () => void;
}

export function ProfileView({
  profile,
  avatarId,
  matchedCount,
  blockedCount,
  savedCount,
  loadedAt,
  notifyEnabled,
  notifyPermission,
  scanning,
  onEditProfile,
  onOpenAvatarPicker,
  onToggleNotify,
  onScan,
  onRefreshShortlist,
}: ProfileViewProps) {
  const dob = readStore(LS.dob);
  const exp = EXPERIENCE.find((e) => Number(e.v) === Number(profile.experience_years));
  const degreeLabel = DEGREE_LABELS[profile.degree] || profile.degree || 'Not set';
  const relaxYears = RELAX[profile.category] || 0;

  const facts: Array<[string, string, boolean]> = [
    ['Full name', profile.name || 'Not set', true],
  ];
  if (dob) facts.push(['Date of birth', fmtDate(parseDate(dob)), false]);
  facts.push(['Age today', profile.age == null ? 'Not set' : `${profile.age} years`, false]);
  facts.push([
    'Category',
    `${profile.category === 'OBC' ? 'OBC-NCL' : profile.category || 'Not set'} \u00b7 ${
      relaxYears ? `${relaxYears} year age relaxation` : 'no age relaxation'
    }`,
    false,
  ]);
  facts.push(['Highest qualification', degreeLabel, false]);
  facts.push([
    'Branch',
    profile.stream && profile.stream !== 'All'
      ? STREAM_LABELS[profile.stream] || profile.stream
      : 'All branches',
    false,
  ]);
  facts.push(['Work experience', exp ? exp.l : `${profile.experience_years} years`, false]);
  if (profile.degree === 'BTech' || profile.degree === 'MTech') {
    facts.push([
      'GATE score',
      profile.has_gate_score
        ? 'On record \u00b7 GATE posts unlocked'
        : 'Not added \u00b7 GATE posts ruled out',
      false,
    ]);
    if (profile.has_diploma) {
      facts.push(['Diploma (lateral entry)', 'On record \u00b7 Diploma posts unlocked', false]);
    }
  }
  facts.push([
    'Sectors followed',
    (profile.interests || [])
      .map((v) => SECTORS.find((s) => s.v === v)?.l || v)
      .join(' \u00b7 ') || 'None',
    true,
  ]);
  facts.push([
    'Preferred states',
    (profile.preferred_states && profile.preferred_states.length
      ? profile.preferred_states
      : ['All India']
    ).join(' \u00b7 '),
    true,
  ]);
  facts.push([
    'Competitive-exam posts',
    profile.include_competitive_exams ? 'Included' : 'Direct recruitment only',
    false,
  ]);

  let notifyStatus: string;
  if (!notifyEnabled) {
    notifyStatus =
      'Off. Turn it on to see an alert 3 days before a saved notice closes while GovPulse is open.';
  } else if (notifyPermission === 'granted') {
    notifyStatus =
      'On. Alerts appear while GovPulse is open in this browser, 3 days before a saved deadline.';
  } else if (notifyPermission === 'denied') {
    notifyStatus = 'On in Saved. System alerts are blocked by your browser settings.';
  } else if (notifyPermission === 'unsupported') {
    notifyStatus =
      'On in Saved. This browser cannot show system alerts, so the countdown is the reminder.';
  } else {
    notifyStatus = 'On in Saved. Allow notifications to receive system alerts.';
  }

  const totalActive = matchedCount + blockedCount;
  const coveragePct = totalActive > 0 ? Math.round((matchedCount / totalActive) * 100) : 0;
  const stateSummary =
    profile.preferred_states && profile.preferred_states.length
      ? profile.preferred_states.includes('All India')
        ? 'All India'
        : profile.preferred_states.length <= 2
          ? profile.preferred_states.join(', ')
          : `${profile.preferred_states.length} states`
      : 'All India';

  return (
    <>
      <header className="profile-banner">
        <div className="profile-banner__top">
          <button
            type="button"
            className="avatar-btn"
            aria-label={`Change profile picture: ${initials(profile.name)}`}
            onClick={onOpenAvatarPicker}
          >
            <ProfileAvatar name={profile.name} avatarId={avatarId} size="xl" />
            <span className="avatar-btn__edit" aria-hidden="true">
              <IconPencil />
            </span>
          </button>
          <div className="profile-head__text">
            <h1 tabIndex={-1}>{profile.name || 'Your profile'}</h1>
            <p>
              Age {profile.age ?? '\u2014'} ·{' '}
              {profile.category === 'OBC' ? 'OBC-NCL' : profile.category || 'General'} ·{' '}
              {short(degreeLabel, 34)}
            </p>
          </div>
          <button type="button" className="btn btn--ghost" onClick={onEditProfile}>
            Edit profile
          </button>
        </div>

        <div className="profile-banner__pills">
          <span className="pill">{stateSummary}</span>
          <span className="pill">{exp ? exp.l : `${profile.experience_years} yrs exp`}</span>
          {(profile.degree === 'BTech' || profile.degree === 'MTech') && (
            <span className="pill">
              {profile.has_gate_score ? 'GATE score on record' : 'No GATE score'}
            </span>
          )}
          {profile.has_diploma && <span className="pill">Diploma (lateral entry)</span>}
          <span className="pill">
            {profile.include_competitive_exams ? 'Competitive exams on' : 'Direct recruitment only'}
          </span>
        </div>

        <div className="coverage">
          <div className="coverage__head">
            <span>Match coverage</span>
            <strong>
              {matchedCount} of {totalActive} active notices ({coveragePct}%)
            </strong>
          </div>
          <div
            className="coverage__bar"
            role="progressbar"
            aria-valuenow={coveragePct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Match coverage"
          >
            <span style={{ width: `${coveragePct}%` }} />
          </div>
        </div>
      </header>

      <section className="pcard">
        <h2>Eligibility Profile</h2>
        <p className="pcard__hint">
          Used to filter job openings. Changes update your matches immediately.
        </p>
        <dl className="facts">
          {facts.map(([label, value, wide]) => (
            <div key={label} className={`fact${wide ? ' fact--wide' : ''}`}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="pcard" id="reminders">
        <h2>Deadline Reminders</h2>
        <p className="pcard__hint">Get browser alerts 3 days before saved deadlines.</p>
        <div className="switch-row">
          <div className="switch-row__text">
            <strong>Alert me before a saved deadline</strong>
            <span id="notify-status">{notifyStatus}</span>
          </div>
          <button
            type="button"
            className="switch"
            role="switch"
            aria-checked={notifyEnabled}
            aria-label="Closing-date reminders"
            onClick={onToggleNotify}
          />
        </div>
      </section>

      <section className="pcard">
        <h2>Notices</h2>
        <dl className="facts">
          <div className="fact">
            <dt>Eligible now</dt>
            <dd>{matchedCount}</dd>
          </div>
          <div className="fact">
            <dt>Ruled out</dt>
            <dd>{blockedCount}</dd>
          </div>
          <div className="fact">
            <dt>Saved</dt>
            <dd>{savedCount}</dd>
          </div>
          <div className="fact">
            <dt>Last scan</dt>
            <dd>
              {loadedAt
                ? loadedAt.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
                : '\u2014'}
            </dd>
          </div>
        </dl>
        <div className="pcard__foot">
          <button
            type="button"
            className="btn btn--primary btn--sm"
            disabled={scanning}
            onClick={onScan}
          >
            {scanning ? 'Scanning feeds…' : 'Scan latest notices'}
          </button>
          <button type="button" className="btn btn--ghost btn--sm" onClick={onRefreshShortlist}>
            Refresh shortlist
          </button>
        </div>
      </section>

      <p className="device-note">
        <IconDevice />
        <span>
          Your profile is stored on this device and with the GovPulse server so matches can be
          built. Always verify fees, dates and eligibility on the official notification.
        </span>
      </p>
    </>
  );
}
