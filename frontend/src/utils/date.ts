import type { JobOpening } from '../types/job';

export function parseDate(raw?: string | null): Date | null {
  if (!raw) return null;
  const s = String(raw);
  const iso = s.match(/(\d{4})-(\d{2})-(\d{2})/);
  if (iso) {
    const d = new Date(+iso[1], +iso[2] - 1, +iso[3]);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  const dmy = new Date(s.replace(/(\d{1,2})[/-](\d{1,2})[/-](\d{4})/, '$3-$2-$1'));
  return Number.isNaN(dmy.getTime()) ? null : dmy;
}

export function fmtDate(d: Date | null): string {
  return d
    ? d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
    : 'Not stated';
}

export function daysUntil(d: Date | null): number | null {
  if (!d) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  return Math.round((target.getTime() - today.getTime()) / 86400000);
}

export function daysLeft(raw?: string | null): number | null {
  return daysUntil(parseDate(raw));
}

export interface DeadlineInfo {
  cls: string;
  main: string;
  date: string;
  days: number | null;
}

export function deadlineBits(raw?: string | null): DeadlineInfo {
  const d = parseDate(raw);
  const days = d ? daysUntil(d) : null;
  if (!d || days === null) {
    return { cls: '', main: 'Date on the notice', date: 'Not listed', days: null };
  }
  const cls = days < 0 ? 'is-closed' : days <= 3 ? 'is-urgent' : days <= 10 ? 'is-soon' : '';
  const main =
    days < 0
      ? 'Closed'
      : days === 0
        ? 'Last day today'
        : `Closes in ${days} day${days === 1 ? '' : 's'}`;
  return { cls, main, date: fmtDate(d), days };
}

export function ageFromDob(iso: string): number | null {
  const m = String(iso || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return null;
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  if (Number.isNaN(d.getTime()) || d.getDate() !== +m[3]) return null;
  const t = new Date();
  let a = t.getFullYear() - d.getFullYear();
  const mo = t.getMonth() - d.getMonth();
  if (mo < 0 || (mo === 0 && t.getDate() < d.getDate())) a--;
  return a >= 0 && a < 120 ? a : null;
}

export function dobFromAge(age: number): string {
  const d = new Date();
  d.setFullYear(d.getFullYear() - Math.max(16, Math.min(90, Math.round(age))));
  return d.toISOString().slice(0, 10);
}

export function dobBounds(): { min: string; max: string } {
  const max = new Date();
  max.setFullYear(max.getFullYear() - 16);
  const min = new Date();
  min.setFullYear(min.getFullYear() - 90);
  return { min: min.toISOString().slice(0, 10), max: max.toISOString().slice(0, 10) };
}

export function jobTime(j: JobOpening): number {
  if (!j.discovered_at) return 0;
  const raw = String(j.discovered_at).trim().replace(' ', 'T');
  const iso = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw) ? raw : `${raw}Z`;
  const t = Date.parse(iso);
  return Number.isNaN(t) ? 0 : t;
}

export function releaseTime(j: JobOpening): number {
  if (j.posted_at) {
    const raw = String(j.posted_at).trim().replace(' ', 'T');
    const iso = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw)
      ? raw
      : /^\d{4}-\d{2}-\d{2}$/.test(raw)
        ? `${raw}T00:00:00`
        : `${raw}Z`;
    const t = Date.parse(iso);
    if (!Number.isNaN(t)) return t;
  }
  return jobTime(j);
}
