import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchMatchedJobs,
  fetchProfile,
  fetchUpcoming,
  saveProfile,
  triggerDiscover,
} from "./api/client";
import { JobDetailModal } from "./components/JobDetailModal";
import { MobileTabbar, MobileTopbar } from "./components/MobileNav";
import { Sidebar } from "./components/Sidebar";
import { Toast } from "./components/Toast";
import { AssistantPage } from "./pages/AssistantPage";
import { MatchesPage } from "./pages/MatchesPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { ProfilePage } from "./pages/ProfilePage";
import { SavedPage } from "./pages/SavedPage";
import { UpcomingPage } from "./pages/UpcomingPage";
import type {
  AppTab,
  AssistantConfig,
  Job,
  UpcomingCycle,
  UserProfile,
} from "./types/job";

const LS_KEYS = {
  profileId: "govpulse.profile_id",
  profilePayload: "govpulse.profile",
  saved: "govpulse.saved_jobs",
  theme: "govpulse.theme",
  assistant: "govpulse.assistant_cfg",
};

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function App() {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem(LS_KEYS.theme);
    if (saved === "dark" || saved === "light") return saved;
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  });

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);

  const [tab, setTab] = useState<AppTab>("matches");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [blocked, setBlocked] = useState<Job[]>([]);
  const [upcoming, setUpcoming] = useState<UpcomingCycle[]>([]);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const [savedMap, setSavedMap] = useState<Record<number, Job>>(() =>
    readJson<Record<number, Job>>(LS_KEYS.saved, {})
  );
  const [detailJob, setDetailJob] = useState<Job | null>(null);
  const [attachedAiJob, setAttachedAiJob] = useState<Job | null>(null);

  const [assistantCfg, setAssistantCfg] = useState<AssistantConfig>(() =>
    readJson<AssistantConfig>(LS_KEYS.assistant, {
      apiKey: "",
      baseUrl: "https://generativelanguage.googleapis.com/v1beta/openai/",
      model: "gemini-3.5-flash-lite",
    })
  );

  const [toastState, setToastState] = useState<{
    message: string;
    kind: "ok" | "error";
  } | null>(null);

  const showToast = useCallback((message: string, kind: "ok" | "error" = "ok") => {
    setToastState({ message, kind });
  }, []);

  useEffect(() => {
    if (!toastState) return;
    const t = setTimeout(() => setToastState(null), 5500);
    return () => clearTimeout(t);
  }, [toastState]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(LS_KEYS.theme, theme);
  }, [theme]);

  const loadDataForProfile = useCallback(async (prof: UserProfile) => {
    setLoading(true);
    try {
      let activeProf = prof;
      let matched;
      try {
        matched = await fetchMatchedJobs(activeProf.profile_id!);
      } catch (err) {
        const status = (err as { status?: number }).status;
        if (status === 404) {
          activeProf = await saveProfile(activeProf);
          localStorage.setItem(LS_KEYS.profileId, activeProf.profile_id!);
          localStorage.setItem(LS_KEYS.profilePayload, JSON.stringify(activeProf));
          setProfile(activeProf);
          matched = await fetchMatchedJobs(activeProf.profile_id!);
        } else {
          throw err;
        }
      }
      setJobs(matched.jobs);
      setBlocked(matched.blocked);
      const up = await fetchUpcoming(activeProf.profile_id);
      setUpcoming(up.cycles);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Could not load matches.",
        "error"
      );
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    async function boot() {
      const pid = localStorage.getItem(LS_KEYS.profileId);
      const cached = readJson<UserProfile | null>(LS_KEYS.profilePayload, null);
      if (pid && cached && cached.name && cached.degree) {
        const merged = { ...cached, profile_id: pid };
        setProfile(merged);
        await loadDataForProfile(merged);
        return;
      }
      if (pid) {
        try {
          const p = await fetchProfile(pid);
          setProfile(p);
          localStorage.setItem(LS_KEYS.profilePayload, JSON.stringify(p));
          await loadDataForProfile(p);
          return;
        } catch {
          localStorage.removeItem(LS_KEYS.profileId);
        }
      }
      setShowOnboarding(true);
      setLoading(false);
    }
    boot();
  }, [loadDataForProfile]);

  async function handleSaveProfile(next: UserProfile) {
    setSavingProfile(true);
    try {
      const saved = await saveProfile(next);
      localStorage.setItem(LS_KEYS.profileId, saved.profile_id!);
      localStorage.setItem(LS_KEYS.profilePayload, JSON.stringify(saved));
      setProfile(saved);
      setShowOnboarding(false);
      await loadDataForProfile(saved);
      showToast("Profile updated and matches refreshed.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Could not save profile.",
        "error"
      );
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleScan() {
    if (scanning) return;
    setScanning(true);
    showToast("Scanning official portals and RSS feeds…");
    try {
      const res = await triggerDiscover();
      if (profile) await loadDataForProfile(profile);
      showToast(
        res.inserted > 0
          ? `Found ${res.inserted} new job(s). Shortlist updated.`
          : "Feeds checked. Your shortlist is up to date."
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Scan failed.",
        "error"
      );
    } finally {
      setScanning(false);
    }
  }

  function handleToggleSave(job: Job) {
    setSavedMap((prev) => {
      const copy = { ...prev };
      if (copy[job.id]) {
        delete copy[job.id];
        showToast("Removed from Saved.");
      } else {
        copy[job.id] = job;
        showToast("Saved. Deadline tracked in Saved tab.");
      }
      localStorage.setItem(LS_KEYS.saved, JSON.stringify(copy));
      return copy;
    });
  }

  function handleAskAi(job: Job) {
    setAttachedAiJob(job);
    setTab("assistant");
  }

  function handleSaveAssistantCfg(cfg: AssistantConfig) {
    setAssistantCfg(cfg);
    localStorage.setItem(LS_KEYS.assistant, JSON.stringify(cfg));
  }

  const savedIds = useMemo(
    () => new Set(Object.keys(savedMap).map(Number)),
    [savedMap]
  );
  const savedJobs = useMemo(() => Object.values(savedMap), [savedMap]);

  if (showOnboarding || !profile) {
    return (
      <>
        <OnboardingPage
          initialProfile={profile}
          saving={savingProfile}
          onCancel={profile ? () => setShowOnboarding(false) : undefined}
          onSave={handleSaveProfile}
        />
        {toastState && (
          <Toast
            message={toastState.message}
            kind={toastState.kind}
            onClose={() => setToastState(null)}
          />
        )}
      </>
    );
  }

  return (
    <div className="shell">
      <Sidebar
        activeTab={tab}
        onSelectTab={setTab}
        matchesCount={jobs.length}
        upcomingCount={upcoming.length}
        savedCount={savedJobs.length}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        scanning={scanning}
        onScan={handleScan}
      />

      <div className="main">
        <MobileTopbar
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
          scanning={scanning}
          onScan={handleScan}
        />

        <main className="view">
          {tab === "matches" && (
            <MatchesPage
              jobs={jobs}
              blocked={blocked}
              loading={loading}
              savedIds={savedIds}
              onToggleSave={handleToggleSave}
              onOpenDetail={setDetailJob}
              onAskAi={handleAskAi}
              onScan={handleScan}
            />
          )}

          {tab === "upcoming" && (
            <UpcomingPage cycles={upcoming} loading={loading} />
          )}

          {tab === "saved" && (
            <SavedPage
              savedJobs={savedJobs}
              onToggleSave={handleToggleSave}
              onOpenDetail={setDetailJob}
              onAskAi={handleAskAi}
              onBrowseMatches={() => setTab("matches")}
              onOpenAlerts={() => setTab("profile")}
            />
          )}

          {tab === "assistant" && (
            <AssistantPage
              profile={profile}
              attachedJob={attachedAiJob}
              onClearAttachedJob={() => setAttachedAiJob(null)}
              config={assistantCfg}
              onSaveConfig={handleSaveAssistantCfg}
              onToast={showToast}
            />
          )}

          {tab === "profile" && (
            <ProfilePage
              profile={profile}
              matchedCount={jobs.length}
              blockedCount={blocked.length}
              savedCount={savedJobs.length}
              scanning={scanning}
              onEditProfile={() => setShowOnboarding(true)}
              onScan={handleScan}
              onToast={showToast}
            />
          )}
        </main>
      </div>

      <MobileTabbar
        activeTab={tab}
        onSelectTab={setTab}
        savedCount={savedJobs.length}
      />

      <JobDetailModal
        job={detailJob}
        isSaved={detailJob ? savedIds.has(detailJob.id) : false}
        onClose={() => setDetailJob(null)}
        onToggleSave={handleToggleSave}
        onAskAi={handleAskAi}
      />

      {toastState && (
        <Toast
          message={toastState.message}
          kind={toastState.kind}
          onClose={() => setToastState(null)}
        />
      )}
    </div>
  );
}

export default App;
