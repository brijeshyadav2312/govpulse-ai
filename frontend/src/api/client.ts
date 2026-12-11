import type { MatchedJobsResponse, UserProfile } from '../types/job';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    const detail =
      data && typeof data === 'object' && 'detail' in data
        ? (data as { detail?: unknown }).detail
        : data;
    const msg =
      typeof detail === 'string' && detail
        ? detail
        : `The server answered with ${res.status}.`;
    throw new ApiError(msg, res.status);
  }
  return data as T;
}

export function saveProfileApi(payload: UserProfile): Promise<UserProfile> {
  return request<UserProfile>('/api/profile', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function getProfileApi(profileId: string): Promise<UserProfile> {
  return request<UserProfile>(`/api/profile/${encodeURIComponent(profileId)}`);
}

export function getMatchedJobsApi(profileId: string): Promise<MatchedJobsResponse> {
  return request<MatchedJobsResponse>(
    `/api/jobs/matched?profile_id=${encodeURIComponent(profileId)}`,
  );
}

export function triggerDiscoverApi(): Promise<{ status?: string; message?: string; inserted?: number }> {
  return request('/api/discover?background=true', { method: 'POST' });
}
