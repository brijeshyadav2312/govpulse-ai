import type { JobOpening } from '../types/job';

export function safeUrl(raw?: string | null): string {
  if (!raw) return '';
  const u = String(raw).trim();
  if (u.startsWith('/')) return u;
  try {
    const parsed = new URL(u);
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.href : '';
  } catch {
    return '';
  }
}

export function initials(name?: string | null): string {
  return (
    String(name || '')
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w[0] || '')
      .join('')
      .toUpperCase() || 'GP'
  );
}

export function short(s: string | undefined | null, n: number): string {
  const t = String(s || '').replace(/\s+/g, ' ').trim();
  if (t.length <= n) return t;
  const cut = t.slice(0, n);
  const sp = cut.lastIndexOf(' ');
  return `${sp > n * 0.6 ? cut.slice(0, sp) : cut}\u2026`;
}

export function formatReason(raw?: string | null): string {
  let s = String(raw || '').trim();
  if (!s) return '';
  s = s
    .replace(/\bIT_CS\b/g, 'IT & CS')
    .replace(/\bAnyGraduate\b/g, 'Any Graduate')
    .replace(/^Matches (.+) stream$/i, '$1 branch')
    .replace(/^Open to freshers & experienced$/i, 'Freshers & experienced')
    .replace(/^Age (\d+) <= (\d+)$/i, 'Age $1 (Max $2)')
    .replace(/^Fits ([\d.]+) yr exp$/i, '$1+ yrs experience')
    .replace(/^Maximum age is not stated.*$/i, 'Verify max age on notice')
    .replace(/^Application deadline is not stated.*$/i, 'Verify deadline on notice')
    .replace(/\s+[—–-]\s+/g, ', ');
  if (/^(PSU|Central Gov|State Gov|Semi-Gov|Autonomous|Bank\/Regulator)$/.test(s)) {
    s = `${s} sector`;
  }
  return s;
}

export function jobHaystack(j: JobOpening): string {
  return [
    j.organization,
    j.post_title,
    j.qualification,
    j.org_type,
    j.role_level,
    (j.domains || []).join(' '),
    j.summary,
    j.advt_number,
    j.age_limit,
    j.salary_or_pay_level,
    j.total_vacancies,
    j.blocked_by,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();
}

export function matchesQuery(hay: string, q: string): boolean {
  if (!q) return true;
  if (hay.includes(q)) return true;
  const tokens = q.split(/[^a-z0-9]+/).filter((t) => t.length >= 2);
  if (!tokens.length) return false;
  return tokens.every((t) => hay.includes(t));
}

export function matchesRow(j: JobOpening, q: string, sector: string): boolean {
  if (sector && sector !== 'All' && (j.org_type || 'Other') !== sector) return false;
  return matchesQuery(jobHaystack(j), q);
}

export function logoDomainFromUrl(u: string): string {
  try {
    const parsed = new URL(u, window.location.origin);
    return (parsed.searchParams.get('domain') || '').trim().toLowerCase();
  } catch {
    return '';
  }
}

export function monogramMeta(org?: string | null, logoUrl?: string | null, domain?: string | null) {
  const name = String(org || 'Government');
  const m = name.match(/\(([^)]+)\)\s*$/);
  const base = (m ? m[1] : name).replace(/[^A-Za-z ]/g, ' ').trim();
  const words = base.split(/\s+/).filter(Boolean);
  const txt = (
    words.length > 1 ? words[0][0] + words[1][0] : (words[0] || 'G').slice(0, 2)
  ).toUpperCase();
  let hue = 0;
  for (let i = 0; i < name.length; i++) hue = (hue * 31 + name.charCodeAt(i)) % 4;
  const fallbackCls = `mono mono--${['a', 'b', 'c', 'd'][hue]}`;

  const cleanLogo = safeUrl(logoUrl);
  let host = String(domain || logoDomainFromUrl(cleanLogo) || '')
    .trim()
    .toLowerCase();
  if (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$/.test(host)) {
    host = '';
  }
  return { txt, fallbackCls, cleanLogo, host };
}
