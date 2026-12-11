export type TabId = 'matches' | 'saved' | 'profile';
export type ScopeId = 'eligible' | 'blocked';
export type SortId = 'best' | 'closing' | 'newest';
export type ThemeMode = 'light' | 'dark';

export interface UserProfile {
  profile_id?: string;
  name: string;
  age: number;
  category: 'General' | 'OBC' | 'SC' | 'ST' | 'PwBD' | 'Ex-Serviceman';
  degree: string;
  stream: string;
  experience_years: number;
  has_gate_score: boolean;
  has_diploma?: boolean;
  interests: string[];
  preferred_states: string[];
  include_competitive_exams: boolean;
}

export interface JobOpening {
  id: number | string;
  organization: string;
  post_title: string;
  org_type?: string;
  state?: string;
  role_level?: string;
  salary_or_pay_level?: string;
  total_vacancies?: string;
  qualification?: string;
  age_limit?: string;
  min_age?: number | null;
  max_age_general?: number | null;
  application_fee?: string;
  selection_process?: string;
  requires_gate?: boolean;
  last_date?: string;
  discovered_at?: string;
  posted_at?: string | null;
  advt_number?: string;
  summary?: string;
  domains?: string[];
  official_url?: string;
  apply_url?: string;
  logo_url?: string;
  logo_domain?: string;
  trust_level?: 'VERIFIED' | 'PARTIAL' | string;
  verification_note?: string;
  is_competitive_exam?: boolean;
  min_experience_years?: number | null;
  eligible?: boolean;
  blocked_by?: string;
  match_score?: number;
  match_reasons?: string[];
  unknowns?: string[];
  stale?: boolean;
  savedAt?: string;
}

export interface MatchedJobsResponse {
  profile: UserProfile;
  total_active_in_db: number;
  matched_count: number;
  blocked_count: number;
  jobs: JobOpening[];
  blocked: JobOpening[];
}

export interface OnboardingDraft {
  name: string;
  dob: string;
  category: UserProfile['category'];
  degree: string;
  stream: string;
  experience_years: string;
  has_gate_score: boolean;
  has_diploma: boolean;
  interests: string[];
  preferred_states: string[];
  include_competitive_exams: boolean;
  step?: number;
}

export interface ToastState {
  id: number;
  message: string;
  kind: 'ok' | 'error';
}
