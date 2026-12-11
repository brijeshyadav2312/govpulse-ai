import { useEffect, useMemo, useState } from 'react';
import type { JobOpening, ScopeId, SortId } from '../types/job';
import { daysLeft, jobTime } from '../utils/date';
import { matchesRow, short } from '../utils/format';
import { EmptyState } from './EmptyState';
import { IconAlert, IconLock, IconSearch } from './Icons';
import { JobCard } from './JobCard';
import { ScreenHeader } from './ScreenHeader';

interface MatchesViewProps {
  jobs: JobOpening[];
  blocked: JobOpening[];
  loading: boolean;
  error: string | null;
  needsResave: boolean;
  savedIds: Record<string, unknown>;
  newIds: Record<string, number>;
  onToggleSave: (job: JobOpening) => void;
  onOpenDetail: (id: string) => void;
  onMarkViewed: (id: string) => void;
  onRetry: () => void;
  onEditProfile: () => void;
  onScan: () => void;
  onWidenSectors: () => void;
}

const SECTOR_ORDER = [
  'All',
  'Central Gov',
  'State Gov',
  'PSU',
  'Semi-Gov',
  'Autonomous',
  'Bank/Regulator',
];

export function MatchesView({
  jobs,
  blocked,
  loading,
  error,
  needsResave,
  savedIds,
  newIds,
  onToggleSave,
  onOpenDetail,
  onMarkViewed,
  onRetry,
  onEditProfile,
  onScan,
  onWidenSectors,
}: MatchesViewProps) {
  const [scope, setScope] = useState<ScopeId>('eligible');
  const [filter, setFilter] = useState<string>('All');
  const [sort, setSort] = useState<SortId>('best');
  const [query, setQuery] = useState<string>('');
  const [compactPlaceholder, setCompactPlaceholder] = useState(() =>
    typeof window !== 'undefined' ? window.matchMedia('(max-width:479px)').matches : false,
  );

  useEffect(() => {
    const mq = window.matchMedia('(max-width:479px)');
    const onChange = () => setCompactPlaceholder(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  const scopeList = scope === 'blocked' ? blocked : jobs;

  const counts = useMemo(() => {
    const map: Record<string, number> = { All: scopeList.length };
    scopeList.forEach((j) => {
      const k = j.org_type || 'Other';
      map[k] = (map[k] || 0) + 1;
    });
    return map;
  }, [scopeList]);

  useEffect(() => {
    if (filter !== 'All' && !counts[filter]) {
      setFilter('All');
    }
  }, [counts, filter]);

  const orderedSectors = useMemo(() => {
    const extra = Object.keys(counts).filter((k) => !SECTOR_ORDER.includes(k));
    return SECTOR_ORDER.concat(extra).filter((k) => k === 'All' || counts[k]);
  }, [counts]);

  const filteredList = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = scopeList.filter((j) => matchesRow(j, q, filter));
    return [...list].sort((a, b) => {
      if (sort === 'newest') {
        const ta = jobTime(a);
        const tb = jobTime(b);
        if (ta !== tb) return tb - ta;
        return Number(b.id || 0) - Number(a.id || 0);
      }
      if (sort === 'closing') {
        let da = daysLeft(a.last_date);
        let db = daysLeft(b.last_date);
        if (da === null) da = 9999;
        if (db === null) db = 9999;
        if (da < 0) da = 9998;
        if (db < 0) db = 9998;
        return da - db;
      }
      return (b.match_score || 0) - (a.match_score || 0);
    });
  }, [scopeList, query, filter, sort]);

  const soonCount = useMemo(
    () =>
      scopeList.filter((j) => {
        const d = daysLeft(j.last_date);
        return d !== null && d >= 0 && d <= 7;
      }).length,
    [scopeList],
  );

  const freshCount = useMemo(
    () => scopeList.filter((j) => Boolean(newIds[String(j.id)])).length,
    [scopeList, newIds],
  );

  const isBlockedScope = scope === 'blocked';
  const q = query.trim().toLowerCase();
  const otherScope: ScopeId = isBlockedScope ? 'eligible' : 'blocked';
  const otherRows = otherScope === 'blocked' ? blocked : jobs;
  const otherHits = otherRows.filter((j) => matchesRow(j, q, filter)).length;
  const otherLabel = otherScope === 'blocked' ? 'Not eligible' : 'Eligible';

  return (
    <>
      <ScreenHeader
        eyebrow={
          isBlockedScope ? (
            <>
              Not eligible · {scopeList.length} {scopeList.length === 1 ? 'notice' : 'notices'}
              {freshCount > 0 && <span id="head-new"> · {freshCount} new</span>}
            </>
          ) : (
            <>
              Matches · {jobs.length} eligible
              {freshCount > 0 && <span id="head-new"> · {freshCount} new</span>} · {soonCount}{' '}
              closing this week
            </>
          )
        }
        title={isBlockedScope ? 'Not eligible for these openings' : 'Eligible Government & PSU Jobs'}
        lede={
          isBlockedScope
            ? 'These openings do not match your current profile. Open any card to view the blocking reason.'
            : 'Filtered by your profile. Bookmark any job to track its application deadline.'
        }
      />

      <div className="toolbar">
        <div className="search">
          <IconSearch />
          <label className="sr-only" htmlFor="feed-search">
            Search notices
          </label>
          <input
            id="feed-search"
            type="search"
            placeholder={
              compactPlaceholder ? 'Search notices' : 'Search post, organisation or qualification'
            }
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <div className="segmented" role="group" aria-label="Sort notices">
          {(
            [
              ['best', 'Best match'],
              ['closing', 'Closing soon'],
              ['newest', 'Newest'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={sort === id ? 'is-on' : undefined}
              aria-pressed={sort === id}
              onClick={() => setSort(id)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div id="matches-filters">
        <div className="filters" role="group" aria-label="Filter notices">
          <button
            type="button"
            className={`chip chip--scope${scope === 'eligible' ? ' is-on' : ''}`}
            aria-pressed={scope === 'eligible'}
            onClick={() => setScope('eligible')}
          >
            Eligible <span>{jobs.length}</span>
          </button>
          <button
            type="button"
            className={`chip chip--scope${scope === 'blocked' ? ' is-on' : ''}`}
            aria-pressed={scope === 'blocked'}
            onClick={() => setScope('blocked')}
          >
            Not eligible <span>{blocked.length}</span>
          </button>
          <span className="filters__sep" aria-hidden="true" />
          {orderedSectors.map((k) => (
            <button
              key={k}
              type="button"
              className={`chip${filter === k ? ' is-on' : ''}`}
              aria-pressed={filter === k}
              onClick={() => setFilter(k)}
            >
              {k === 'All' ? 'All sectors' : k} <span>{counts[k]}</span>
            </button>
          ))}
        </div>
      </div>

      <div id="matches-list" aria-live="polite">
        {error ? (
          <div className="error-card">
            <IconAlert />
            <div className="error-card__body">
              <strong>The shortlist is not loading</strong>
              <span>{error}</span>
            </div>
            <button type="button" className="btn btn--ghost btn--sm" onClick={onRetry}>
              Try again
            </button>
            {needsResave && (
              <button type="button" className="btn btn--primary btn--sm" onClick={onEditProfile}>
                Review my details
              </button>
            )}
          </div>
        ) : loading && !scopeList.length ? (
          <div className="cards">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="card skel" aria-hidden="true">
                <div className="skel__row">
                  <span className="skel__tile" />
                  <span className="skel__lines">
                    <i />
                    <i />
                  </span>
                </div>
                <i className="skel__h" />
                <i className="skel__l" />
                <i className="skel__l skel__l--sm" />
                <div className="skel__foot">
                  <i />
                  <i />
                </div>
              </div>
            ))}
          </div>
        ) : !filteredList.length ? (
          !scopeList.length ? (
            isBlockedScope ? (
              <EmptyState
                icon={<IconLock />}
                title="No excluded jobs"
                description="All active openings currently match your profile."
                actions={
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    onClick={() => setScope('eligible')}
                  >
                    Back to eligible jobs
                  </button>
                }
              />
            ) : (
              <EmptyState
                icon={<IconSearch />}
                title="No matching jobs found"
                description={
                  blocked.length
                    ? 'No active jobs match your current filters. View the excluded list or widen your selected sectors.'
                    : 'No active jobs found. Scan for latest notices or widen your selected sectors.'
                }
                actions={
                  <>
                    {blocked.length > 0 && (
                      <button
                        type="button"
                        className="btn btn--primary btn--sm"
                        onClick={() => setScope('blocked')}
                      >
                        View {blocked.length} excluded
                      </button>
                    )}
                    <button type="button" className="btn btn--ghost btn--sm" onClick={onScan}>
                      Scan latest notices
                    </button>
                    {blocked.length === 0 && (
                      <button
                        type="button"
                        className="btn btn--ghost btn--sm"
                        onClick={onWidenSectors}
                      >
                        Include all sectors
                      </button>
                    )}
                  </>
                }
              />
            )
          ) : (
            <EmptyState
              icon={<IconSearch />}
              title={
                query
                  ? `No notice matches \u201c${short(query, 40)}\u201d`
                  : 'Nothing in this sector yet'
              }
              description={`${
                otherHits > 0
                  ? q
                    ? `${otherHits} ${otherHits === 1 ? 'matching notice is ' : 'matching notices are '}in ${otherLabel}. `
                    : `${otherHits} ${otherHits === 1 ? 'notice in this sector is ' : 'notices in this sector are '}in ${otherLabel}. `
                  : ''
              }${
                isBlockedScope
                  ? 'Try a shorter search, or choose a different sector. Only notices you are not eligible for are shown here.'
                  : 'Try a shorter search, or choose a different sector. Your saved notices are untouched.'
              }`}
              actions={
                <>
                  {otherHits > 0 && (
                    <button
                      type="button"
                      className="btn btn--ghost btn--sm"
                      onClick={() => setScope(otherScope)}
                    >
                      Show {otherHits} in {otherLabel}
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    onClick={() => {
                      setQuery('');
                      setFilter('All');
                    }}
                  >
                    Show all notices
                  </button>
                </>
              }
            />
          )
        ) : (
          <div className="cards">
            {filteredList.map((j) => {
              const idStr = String(j.id);
              return (
                <JobCard
                  key={idStr}
                  job={j}
                  isSaved={Boolean(savedIds[idStr])}
                  isNew={Boolean(newIds[idStr])}
                  onToggleSave={onToggleSave}
                  onOpenDetail={onOpenDetail}
                  onMarkViewed={onMarkViewed}
                />
              );
            })}
          </div>
        )}
      </div>
    </>
  );
}
