export type Category = "General" | "OBC" | "SC" | "ST" | "PwBD" | "Ex-Serviceman";

export interface UserProfile {
  profile_id?: string;
  name: string;
  age: number;
  category: Category;
  degree: string;
  stream: string;
  experience_years: number;
  has_gate_score: boolean;
  interests: string[];
  include_competitive_exams: boolean;
}

export interface Job {
  id: number;
  organization: string;
  org_type: string;
  post_title: string;
  role_level: string;
  domains: string[];
  advt_number: string;
  total_vacancies: string;
  qualification: string;
  age_limit: string;
  salary_or_pay_level: string;
  application_fee: string;
  selection_process: string;
  last_date: string;
  official_url: string;
  apply_url: string;
  summary: string;
  trust_level: "VERIFIED" | "PARTIAL" | "UNVERIFIED";
  verification_note: string;
  logo_url?: string;
  match_score?: number;
  match_reasons?: string[];
  unknowns?: string[];
  eligible?: boolean;
  blocked_by?: string;
}

export interface MatchedResponse {
  profile: UserProfile;
  total_active_in_db: number;
  matched_count: number;
  blocked_count: number;
  jobs: Job[];
  blocked: Job[];
}

export interface UpcomingCycle {
  cycle_id: string;
  title: string;
  organization: string;
  org_type: string;
  typical_window: string;
  eligible_degrees: string[];
  eligible_branches: string[];
  max_age_effective: number | null;
  requires_gate: boolean;
  is_competitive_exam: boolean;
  official_portal: string;
  highlights: string;
}

export interface AnalyticsData {
  total_active_jobs: number;
  closing_within_7_days: number;
  total_profiles: number;
  active_alert_subscribers: number;
  seen_urls: number;
  by_org_type: Record<string, number>;
  by_domain: Record<string, number>;
  by_trust_level: Record<string, number>;
}

export interface AlertSubscription {
  profile_id: string;
  telegram_chat_id: string;
  email: string;
  enabled: boolean;
  updated_at?: string;
}

export interface AssistantConfig {
  apiKey: string;
  baseUrl: string;
  model: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: string[];
  model?: string;
}

export type AppTab = "matches" | "upcoming" | "saved" | "assistant" | "profile";
