export const LS = {
  profile: 'govpulse.profileId',
  payload: 'govpulse.profilePayload',
  dob: 'govpulse.dob',
  saved: 'govpulse.saved',
  notify: 'govpulse.notify',
  draft: 'govpulse.draft',
  theme: 'govpulse.theme',
  viewed: 'govpulse.viewed',
  newJobs: 'govpulse.newJobs',
  lastVisit: 'govpulse.lastVisit',
  avatar: 'govpulse.avatar',
} as const;

const memoryStore: Record<string, string> = {};

export function readStore(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return memoryStore[key] ?? null;
  }
}

export function writeStore(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    memoryStore[key] = value;
  }
}

export function removeStore(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    delete memoryStore[key];
  }
}

export function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = readStore(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function saveJson(key: string, value: unknown): void {
  writeStore(key, JSON.stringify(value));
}

export function logoCacheKey(host: string): string {
  return `govpulse.logo.${host}`;
}
