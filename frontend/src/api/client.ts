import type {
  AlertSubscription,
  AnalyticsData,
  ChatMessage,
  MatchedResponse,
  UpcomingCycle,
  UserProfile,
} from "../types/job";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : `Server returned HTTP ${res.status}`;
    const err = new Error(detail) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return data as T;
}

export function saveProfile(profile: UserProfile): Promise<UserProfile> {
  return apiFetch<UserProfile>("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(profile),
  });
}

export function fetchProfile(profileId: string): Promise<UserProfile> {
  return apiFetch<UserProfile>(`/api/profile/${encodeURIComponent(profileId)}`);
}

export function fetchMatchedJobs(profileId: string): Promise<MatchedResponse> {
  return apiFetch<MatchedResponse>(
    `/api/jobs/matched?profile_id=${encodeURIComponent(profileId)}`
  );
}

export function triggerDiscover(): Promise<{ message: string; inserted: number }> {
  return apiFetch<{ message: string; inserted: number }>("/api/discover", {
    method: "POST",
  });
}

export function fetchUpcoming(profileId?: string): Promise<{ count: number; cycles: UpcomingCycle[] }> {
  const q = profileId ? `?profile_id=${encodeURIComponent(profileId)}` : "";
  return apiFetch<{ count: number; cycles: UpcomingCycle[] }>(`/api/upcoming${q}`);
}

export function fetchAnalytics(): Promise<AnalyticsData> {
  return apiFetch<AnalyticsData>("/api/analytics");
}

export function fetchAlerts(profileId: string): Promise<AlertSubscription> {
  return apiFetch<AlertSubscription>(`/api/alerts/${encodeURIComponent(profileId)}`);
}

export function subscribeAlerts(sub: AlertSubscription): Promise<AlertSubscription> {
  return apiFetch<AlertSubscription>("/api/alerts/subscribe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(sub),
  });
}

export function testAlerts(sub: AlertSubscription): Promise<{ results: Record<string, string> }> {
  return apiFetch<{ results: Record<string, string> }>("/api/alerts/test", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(sub),
  });
}

export function askAssistant(params: {
  api_key: string;
  base_url: string;
  model: string;
  profile_id?: string;
  job_id?: number;
  messages: Pick<ChatMessage, "role" | "content">[];
}): Promise<{ reply: string; model: string; sources: string[] }> {
  return apiFetch<{ reply: string; model: string; sources: string[] }>(
    "/api/assistant/chat",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    }
  );
}
