import { useEffect, useState } from "react";
import { BarChart3, Bell, Edit3, RefreshCw, Send } from "lucide-react";
import { fetchAlerts, fetchAnalytics, subscribeAlerts, testAlerts } from "../api/client";
import type { AnalyticsData, UserProfile } from "../types/job";

interface ProfilePageProps {
  profile: UserProfile;
  matchedCount: number;
  blockedCount: number;
  savedCount: number;
  scanning: boolean;
  onEditProfile: () => void;
  onScan: () => void;
  onToast: (msg: string, kind?: "ok" | "error") => void;
}

export function ProfilePage({
  profile,
  matchedCount,
  blockedCount,
  savedCount,
  scanning,
  onEditProfile,
  onScan,
  onToast,
}: ProfilePageProps) {
  const [telegramChatId, setTelegramChatId] = useState("");
  const [email, setEmail] = useState("");
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [savingAlerts, setSavingAlerts] = useState(false);
  const [testingAlerts, setTestingAlerts] = useState(false);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);

  useEffect(() => {
    if (profile.profile_id) {
      fetchAlerts(profile.profile_id)
        .then((sub) => {
          setTelegramChatId(sub.telegram_chat_id || "");
          setEmail(sub.email || "");
          setAlertsEnabled(sub.enabled);
        })
        .catch(() => {});
    }
    fetchAnalytics().then(setAnalytics).catch(() => {});
  }, [profile.profile_id]);

  async function handleSaveAlerts(e: React.FormEvent) {
    e.preventDefault();
    if (!profile.profile_id) return;
    setSavingAlerts(true);
    try {
      await subscribeAlerts({
        profile_id: profile.profile_id,
        telegram_chat_id: telegramChatId,
        email,
        enabled: alertsEnabled,
      });
      onToast("Off-tab alert preferences saved.");
      fetchAnalytics().then(setAnalytics).catch(() => {});
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Failed to save alerts.", "error");
    } finally {
      setSavingAlerts(false);
    }
  }

  async function handleTestAlert() {
    if (!profile.profile_id) return;
    setTestingAlerts(true);
    try {
      const res = await testAlerts({
        profile_id: profile.profile_id,
        telegram_chat_id: telegramChatId,
        email,
        enabled: true,
      });
      const summary = Object.entries(res.results)
        .map(([k, v]) => `${k}: ${v}`)
        .join(" | ");
      onToast(summary);
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Test alert failed.", "error");
    } finally {
      setTestingAlerts(false);
    }
  }

  return (
    <div>
      <header className="screen-head" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
        <div>
          <p className="eyebrow">Profile &amp; Admin Stats</p>
          <h1>{profile.name}</h1>
          <p className="lede">
            Age {profile.age} · {profile.category} · {profile.degree} ({profile.stream}) · {profile.experience_years} yrs exp
          </p>
        </div>
        <button type="button" className="btn btn--ghost" onClick={onEditProfile}>
          <Edit3 size={15} />
          Edit Profile
        </button>
      </header>

      {/* Eligibility Profile Card */}
      <section className="pcard">
        <h2>Eligibility Profile</h2>
        <p className="pcard__hint">Used to filter job openings. Changes update your matches immediately.</p>
        <dl className="facts">
          <div className="fact">
            <dt>Qualification</dt>
            <dd>{profile.degree} ({profile.stream})</dd>
          </div>
          <div className="fact">
            <dt>Age &amp; Category</dt>
            <dd>{profile.age} yrs · {profile.category}</dd>
          </div>
          <div className="fact">
            <dt>Experience</dt>
            <dd>{profile.experience_years} years</dd>
          </div>
          <div className="fact">
            <dt>GATE Score</dt>
            <dd>{profile.has_gate_score ? "Yes" : "No"}</dd>
          </div>
          <div className="fact">
            <dt>Competitive Exams</dt>
            <dd>{profile.include_competitive_exams ? "Included" : "Off"}</dd>
          </div>
          <div className="fact">
            <dt>Preferred Sectors</dt>
            <dd>{profile.interests.join(", ")}</dd>
          </div>
        </dl>
      </section>

      {/* Off-Tab Alerts (Telegram Bot & Email Digest) */}
      <section className="pcard" id="alerts">
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
          <Bell size={18} style={{ color: "var(--warn)" }} />
          <h2 style={{ margin: 0 }}>Off-Tab Alerts (Telegram &amp; Email)</h2>
        </div>
        <p className="pcard__hint">
          Receive your matched job digest and deadline alerts even when the website is closed.
        </p>

        <form onSubmit={handleSaveAlerts} style={{ display: "grid", gap: 12 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                Telegram Chat ID
              </label>
              <input
                className="input"
                type="text"
                value={telegramChatId}
                onChange={(e) => setTelegramChatId(e.target.value)}
                placeholder="e.g., 123456789 (via @userinfobot)"
              />
            </div>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                Email Address (Digest)
              </label>
              <input
                className="input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
              />
            </div>
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={alertsEnabled}
              onChange={(e) => setAlertsEnabled(e.target.checked)}
            />
            Enable off-tab alerts for my profile
          </label>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="submit" className="btn btn--primary btn--sm" disabled={savingAlerts}>
              {savingAlerts ? "Saving…" : "Save Alert Settings"}
            </button>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              disabled={testingAlerts}
              onClick={handleTestAlert}
            >
              <Send size={14} />
              {testingAlerts ? "Sending…" : "Send Test Digest"}
            </button>
          </div>
        </form>
      </section>

      {/* Analytics / Admin Stats */}
      <section className="pcard">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap", marginBottom: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <BarChart3 size={18} style={{ color: "var(--accent)" }} />
            <h2 style={{ margin: 0 }}>Analytics &amp; Admin Stats</h2>
          </div>
          <button
            type="button"
            className="btn btn--primary btn--sm"
            disabled={scanning}
            onClick={onScan}
          >
            <RefreshCw size={14} className={scanning ? "spin" : ""} />
            {scanning ? "Scanning…" : "Scan latest notices"}
          </button>
        </div>

        <dl className="facts" style={{ marginBottom: 14 }}>
          <div className="fact">
            <dt>Your Eligible</dt>
            <dd>{matchedCount}</dd>
          </div>
          <div className="fact">
            <dt>Excluded</dt>
            <dd>{blockedCount}</dd>
          </div>
          <div className="fact">
            <dt>Saved</dt>
            <dd>{savedCount}</dd>
          </div>
          <div className="fact">
            <dt>Total Active in DB</dt>
            <dd>{analytics?.total_active_jobs ?? "—"}</dd>
          </div>
          <div className="fact">
            <dt>Closing in 7 Days</dt>
            <dd>{analytics?.closing_within_7_days ?? "—"}</dd>
          </div>
          <div className="fact">
            <dt>Registered Profiles</dt>
            <dd>{analytics?.total_profiles ?? "—"}</dd>
          </div>
          <div className="fact">
            <dt>Alert Subscribers</dt>
            <dd>{analytics?.active_alert_subscribers ?? "—"}</dd>
          </div>
          <div className="fact">
            <dt>URLs Deduplicated</dt>
            <dd>{analytics?.seen_urls ?? "—"}</dd>
          </div>
        </dl>

        {analytics && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
            <div className="fact">
              <dt>Active Jobs by Sector</dt>
              <dd style={{ fontWeight: 500, fontSize: 13, marginTop: 6 }}>
                {Object.entries(analytics.by_org_type)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join(" · ") || "None"}
              </dd>
            </div>
            <div className="fact">
              <dt>Top Domains</dt>
              <dd style={{ fontWeight: 500, fontSize: 13, marginTop: 6 }}>
                {Object.entries(analytics.by_domain)
                  .slice(0, 6)
                  .map(([k, v]) => `${k}: ${v}`)
                  .join(" · ") || "None"}
              </dd>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
