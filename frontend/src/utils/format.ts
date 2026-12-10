import type { Job } from "../types/job";

const MONTHS: Record<string, number> = {
  jan: 0, january: 0, feb: 1, february: 1, mar: 2, march: 2,
  apr: 3, april: 3, may: 4, jun: 5, june: 5, jul: 6, july: 6,
  aug: 7, august: 7, sep: 8, sept: 8, september: 8, oct: 9, october: 9,
  nov: 10, november: 10, dec: 11, december: 11,
};

export function parseDeadlineDate(raw?: string): Date | null {
  if (!raw) return null;
  const s = String(raw).trim();
  let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/);
  if (m) return new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]));
  m = s.match(/^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})$/);
  if (m && MONTHS[m[2].toLowerCase()] !== undefined) {
    return new Date(Number(m[3]), MONTHS[m[2].toLowerCase()], Number(m[1]));
  }
  return null;
}

export function daysUntil(date: Date): number {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const target = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  return Math.round((target.getTime() - today.getTime()) / 86400000);
}

export function deadlineInfo(raw?: string): {
  label: string;
  dateText: string;
  days: number | null;
  urgency: "closed" | "urgent" | "soon" | "normal";
} {
  const d = parseDeadlineDate(raw);
  if (!d) {
    return { label: "See notice", dateText: raw || "Not listed", days: null, urgency: "normal" };
  }
  const days = daysUntil(d);
  const dateText = d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  if (days < 0) return { label: "Closed", dateText, days, urgency: "closed" };
  if (days === 0) return { label: "Closes today", dateText, days, urgency: "urgent" };
  if (days <= 3) return { label: `Closes in ${days}d`, dateText, days, urgency: "urgent" };
  if (days <= 10) return { label: `Closes in ${days}d`, dateText, days, urgency: "soon" };
  return { label: `${days} days left`, dateText, days, urgency: "normal" };
}

export function formatReason(raw: string): string {
  let s = raw.trim();
  if (!s) return "";
  s = s
    .replace(/\bIT_CS\b/g, "IT & CS")
    .replace(/\bAnyGraduate\b/g, "Any Graduate")
    .replace(/^Matches (.+) stream$/i, "$1 branch")
    .replace(/^Open to freshers & experienced$/i, "Freshers & experienced")
    .replace(/^Age (\d+) <= (\d+)$/i, "Age $1 (Max $2)")
    .replace(/^Fits ([\d.]+) yr exp$/i, "$1+ yrs experience");
  if (/^(PSU|Central Gov|State Gov|Semi-Gov|Autonomous|Bank\/Regulator)$/.test(s)) {
    s = `${s} sector`;
  }
  return s;
}

export function orgInitials(org: string): string {
  const paren = org.match(/\(([^)]+)\)\s*$/);
  const base = (paren ? paren[1] : org).replace(/[^A-Za-z ]/g, " ").trim();
  const words = base.split(/\s+/).filter(Boolean);
  if (words.length > 1) return (words[0][0] + words[1][0]).toUpperCase();
  return (words[0] || "GP").slice(0, 2).toUpperCase();
}

export function buildWhatsAppShareUrl(job: Job): string {
  const link = job.apply_url || job.official_url || "";
  const lines = [
    `*${job.organization}* — ${job.post_title}`,
    `• *Vacancies:* ${job.total_vacancies || "See notice"}`,
    `• *Eligibility:* ${job.qualification}`,
    `• *Last Date:* ${job.last_date}`,
    link ? `• *Apply / Notice:* ${link}` : "",
    "",
    "Shared via GovPulse AI",
  ]
    .filter(Boolean)
    .join("\n");
  return `https://wa.me/?text=${encodeURIComponent(lines)}`;
}
