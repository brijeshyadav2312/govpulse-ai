import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ApiError,
  getMatchedJobsApi,
  getProfileApi,
  saveProfileApi,
  triggerDiscoverApi,
} from './api/client';
import { DetailSheet } from './components/DetailSheet';
import { MatchesView } from './components/MatchesView';
import { OnboardingWizard } from './components/OnboardingWizard';
import {
  AVATAR_PRESETS,
  AvatarPickerModal,
  type AvatarId,
} from './components/ProfileAvatar';
import { ProfileView } from './components/ProfileView';
import { SavedView } from './components/SavedView';
import { SidebarRail } from './components/SidebarRail';
import { TabBar } from './components/TabBar';
import { Toast } from './components/Toast';
import { Topbar } from './components/Topbar';
import { ALL_SECTORS } from './constants/taxonomy';
import { useEventStream } from './hooks/useEventStream';
import { useTheme } from './hooks/useTheme';
import type { JobOpening, TabId, ToastState, UserProfile } from './types/job';
import { daysLeft, dobFromAge, jobTime } from './utils/date';
import { LS, loadJson, readStore, removeStore, saveJson, writeStore } from './utils/storage';

type SavedMap = Record<string, JobOpening>;

function notifyPermission(): NotificationPermission | 'unsupported' {
  if (typeof window === 'undefined' || !('Notification' in window)) return 'unsupported';
  return Notification.permission;
}

export default function App() {
  const { isDark, toggleTheme } = useTheme();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(true);
  const [onboardingMode, setOnboardingMode] = useState<'none' | 'new' | 'edit'>('none');
  const [submittingProfile, setSubmittingProfile] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const [tab, setTab] = useState<TabId>('matches');
  const [jobs, setJobs] = useState<JobOpening[]>([]);
  const [blocked, setBlocked] = useState<JobOpening[]>([]);
  const [loadingMatches, setLoadingMatches] = useState(false);
  const [matchError, setMatchError] = useState<string | null>(null);
  const [needsResave, setNeedsResave] = useState(false);
  const [loadedAt, setLoadedAt] = useState<Date | null>(null);

  const [saved, setSaved] = useState<SavedMap>(() => loadJson<SavedMap>(LS.saved, {}));
  const [notifyEnabled, setNotifyEnabled] = useState<boolean>(() => readStore(LS.notify) === '1');
  const [newIds, setNewIds] = useState<Record<string, number>>(() =>
    loadJson<Record<string, number>>(LS.newJobs, {}),
  );
  const [detailId, setDetailId] = useState<string | null>(null);
  const [avatarPickerOpen, setAvatarPickerOpen] = useState(false);
  const [avatarId, setAvatarId] = useState<AvatarId>(() => {
    const stored = readStore(LS.avatar);
    return AVATAR_PRESETS.some((p) => p.id === stored) ? (stored as AvatarId) : 'initials';
  });
  const [scanning, setScanning] = useState(false);
  const [toast, setToast] = useState<ToastState | null>(null);

  const prevVisitRef = useRef<number>(Number(readStore(LS.lastVisit)) || 0);
  const flashTimerRef = useRef<number | null>(null);
  const scanTimerRef = useRef<number | null>(null);
  const mainViewRef = useRef<HTMLElement | null>(null);
  const inflightRef = useRef<Promise<void> | null>(null);

  const showToast = useCallback((message: string, kind: 'ok' | 'error' = 'ok') => {
    setToast({ id: Date.now(), message, kind });
    if (flashTimerRef.current !== null) window.clearTimeout(flashTimerRef.current);
    flashTimerRef.current = window.setTimeout(() => {
      setToast(null);
    }, 6000);
  }, []);

  useEffect(() => {
    const inApp = onboardingMode === 'none' && profile !== null;
    document.body.classList.toggle('app-mode', inApp);
    return () => {
      document.body.classList.remove('app-mode');
    };
  }, [onboardingMode, profile]);

  const allJobs = useMemo(() => jobs.concat(blocked), [jobs, blocked]);

  const savedList = useMemo(() => {
    const liveMap = new Map<string, JobOpening>();
    allJobs.forEach((j) => liveMap.set(String(j.id), j));
    return Object.keys(saved)
      .map((k) => {
        const snap = saved[k];
        const live = liveMap.get(k);
        const base: JobOpening = live ? { ...live } : { ...snap, stale: true };
        base.savedAt = snap.savedAt;
        return base;
      })
      .sort((a, b) => {
        let da = daysLeft(a.last_date);
        let db = daysLeft(b.last_date);
        if (da === null) da = 9999;
        if (db === null) db = 9999;
        if (da < 0) da = 9000 - da;
        if (db < 0) db = 9000 - db;
        return da - db;
      });
  }, [saved, allJobs]);

  const reminderCheck = useCallback(
    (enabled = notifyEnabled, list = savedList) => {
      if (!enabled || notifyPermission() !== 'granted') return;
      list.forEach((j) => {
        const d = daysLeft(j.last_date);
        if (d === null || d < 0 || d > 3) return;
        const key = `govpulse.notified.${j.id}.${d}`;
        if (readStore(key)) return;
        try {
          new Notification(
            d === 0 ? 'Last date is today' : `Last date in ${d} day${d === 1 ? '' : 's'}`,
            {
              body: `${j.organization} \u2014 ${j.post_title}`,
              tag: `govpulse-${j.id}`,
            },
          );
          writeStore(key, '1');
        } catch {
          // ignore notification failure
        }
      });
    },
    [notifyEnabled, savedList],
  );

  const syncNewJobs = useCallback((eligible: JobOpening[], ruledOut: JobOpening[]) => {
    const combined = eligible.concat(ruledOut);
    const current: Record<string, 1> = {};
    combined.forEach((j) => {
      current[String(j.id)] = 1;
    });
    const viewed = loadJson<Record<string, string>>(LS.viewed, {});
    const next = loadJson<Record<string, number>>(LS.newJobs, {});
    const now = Date.now();
    const freshCutoff = now - 24 * 60 * 60 * 1000;
    if (prevVisitRef.current) {
      combined.forEach((j) => {
        const id = String(j.id);
        const jt = jobTime(j);
        if (!viewed[id] && jt > prevVisitRef.current && jt >= freshCutoff) {
          next[id] = 1;
        }
      });
    }
    Object.keys(next).forEach((id) => {
      if (!current[id] || viewed[id]) delete next[id];
    });
    Object.keys(viewed).forEach((id) => {
      if (!current[id]) delete viewed[id];
    });
    saveJson(LS.newJobs, next);
    saveJson(LS.viewed, viewed);
    writeStore(LS.lastVisit, String(Date.now()));
    setNewIds(next);
  }, []);

  const persistProfile = useCallback(async (payload: UserProfile, dob?: string): Promise<UserProfile> => {
    const data = await saveProfileApi(payload);
    if (!data || !data.profile_id) throw new Error('The server did not return a profile.');
    writeStore(LS.profile, data.profile_id);
    saveJson(LS.payload, data);
    if (payload.name) writeStore('govpulse.name', String(payload.name));
    if (dob) writeStore(LS.dob, dob);
    setProfile(data);
    setNeedsResave(false);
    return data;
  }, []);

  const restoreProfile = useCallback(
    async (profileId: string, baseProfile: UserProfile | null): Promise<boolean> => {
      const cached = loadJson<UserProfile | null>(LS.payload, null);
      const src = baseProfile || cached;
      if (!src || !src.name || !src.age || !src.degree) return false;
      const clean: UserProfile = {
        profile_id: profileId || src.profile_id,
        name: String(src.name),
        age: Number(src.age),
        category: src.category || 'General',
        degree: String(src.degree),
        stream: src.stream || 'All',
        experience_years: Number(src.experience_years || 0),
        has_gate_score: Boolean(src.has_gate_score),
        has_diploma: Boolean(src.has_diploma),
        interests:
          Array.isArray(src.interests) && src.interests.length
            ? src.interests
            : ['PSU', 'Central Gov', 'Bank/Regulator'],
        preferred_states:
          Array.isArray(src.preferred_states) && src.preferred_states.length
            ? src.preferred_states
            : ['All India'],
        include_competitive_exams: src.include_competitive_exams !== false,
      };
      try {
        await persistProfile(clean);
        return true;
      } catch {
        return false;
      }
    },
    [persistProfile],
  );

  const loadMatches = useCallback(
    async (targetProfile: UserProfile | null, opts?: { force?: boolean; quiet?: boolean }) => {
      if (!targetProfile?.profile_id) return;
      if (inflightRef.current && !opts?.force) return inflightRef.current;

      const pid = targetProfile.profile_id;
      if (!opts?.quiet) setLoadingMatches(true);
      setMatchError(null);

      const task = (async () => {
        try {
          const data = await getMatchedJobsApi(pid);
          const nextJobs = Array.isArray(data.jobs) ? data.jobs : [];
          const nextBlocked = Array.isArray(data.blocked) ? data.blocked : [];
          setJobs(nextJobs);
          setBlocked(nextBlocked);
          setLoadedAt(new Date());
          setMatchError(null);
          setNeedsResave(false);
          syncNewJobs(nextJobs, nextBlocked);
        } catch (err) {
          if (err instanceof ApiError && err.status === 404) {
            const restored = await restoreProfile(pid, targetProfile);
            if (restored) {
              try {
                const retry = await getMatchedJobsApi(pid);
                const nextJobs = Array.isArray(retry.jobs) ? retry.jobs : [];
                const nextBlocked = Array.isArray(retry.blocked) ? retry.blocked : [];
                setJobs(nextJobs);
                setBlocked(nextBlocked);
                setLoadedAt(new Date());
                setMatchError(null);
                setNeedsResave(false);
                syncNewJobs(nextJobs, nextBlocked);
                return;
              } catch {
                // fall through
              }
            }
            setNeedsResave(true);
            setMatchError(
              'This profile is no longer on the server. Review your details and save again to rebuild the shortlist.',
            );
          } else {
            setNeedsResave(false);
            setMatchError(
              err instanceof Error && err.message ? err.message : 'Unable to reach the server.',
            );
          }
        } finally {
          setLoadingMatches(false);
          inflightRef.current = null;
        }
      })();

      inflightRef.current = task;
      return task;
    },
    [restoreProfile, syncNewJobs],
  );

  // Boot sequence
  useEffect(() => {
    let active = true;
    (async () => {
      const pid = readStore(LS.profile);
      let payload = loadJson<UserProfile | null>(LS.payload, null);
      if (payload && payload.profile_id && pid && payload.profile_id !== pid) {
        payload = null;
      }

      if (pid && payload) {
        const merged = { ...payload, profile_id: pid };
        if (!active) return;
        setProfile(merged);
        setOnboardingMode('none');
        setBooting(false);
        await loadMatches(merged);
        return;
      }

      if (pid && !payload) {
        try {
          const fetched = await getProfileApi(pid);
          if (fetched && fetched.profile_id && active) {
            saveJson(LS.payload, fetched);
            setProfile(fetched);
            setOnboardingMode('none');
            setBooting(false);
            await loadMatches(fetched);
            return;
          }
        } catch {
          // fall through
        }
      }

      if (active) {
        setOnboardingMode('new');
        setBooting(false);
      }
    })();

    return () => {
      active = false;
    };
  }, [loadMatches]);

  // Real-time SSE updates (silent refresh on automatic background updates)
  useEventStream({
    onJobsUpdated: () => {
      if (profile) void loadMatches(profile, { force: true, quiet: true });
    },
    onScanComplete: (inserted) => {
      if (profile) void loadMatches(profile, { force: true, quiet: true });
      if (scanning) {
        if (scanTimerRef.current !== null) window.clearTimeout(scanTimerRef.current);
        setScanning(false);
        showToast(
          inserted > 0
            ? `Found ${inserted} new job${inserted === 1 ? '' : 's'}. Shortlist updated.`
            : 'Feeds checked. Your shortlist is up to date.',
        );
      }
    },
    onScanError: () => {
      if (scanning) {
        if (scanTimerRef.current !== null) window.clearTimeout(scanTimerRef.current);
        setScanning(false);
        showToast('Background scan failed. Try again shortly.', 'error');
      }
    },
  });

  const handleSelectTab = (next: TabId) => {
    setTab(next);
    if (mainViewRef.current) mainViewRef.current.scrollTop = 0;
    window.scrollTo(0, 0);
  };

  const handleMarkViewed = useCallback((id: string) => {
    const key = String(id);
    const viewed = loadJson<Record<string, string>>(LS.viewed, {});
    if (!viewed[key]) {
      viewed[key] = new Date().toISOString();
      saveJson(LS.viewed, viewed);
    }
    setNewIds((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      saveJson(LS.newJobs, next);
      return next;
    });
  }, []);

  const handleToggleSave = useCallback(
    (job: JobOpening) => {
      const key = String(job.id);
      setSaved((prev) => {
        const next = { ...prev };
        if (next[key]) {
          delete next[key];
          saveJson(LS.saved, next);
          showToast('Removed from Saved.');
        } else {
          next[key] = {
            id: job.id,
            organization: job.organization || 'Saved notice',
            post_title: job.post_title || 'Notice',
            last_date: job.last_date || '',
            org_type: job.org_type || '',
            state: job.state || 'All India',
            savedAt: new Date().toISOString(),
            official_url: job.official_url || '',
            apply_url: job.apply_url || '',
            role_level: job.role_level || '',
            salary_or_pay_level: job.salary_or_pay_level || '',
            total_vacancies: job.total_vacancies || '',
            qualification: job.qualification || '',
            age_limit: job.age_limit || '',
            min_age: job.min_age ?? null,
            max_age_general: job.max_age_general ?? null,
            application_fee: job.application_fee || '',
            selection_process: job.selection_process || '',
            requires_gate: Boolean(job.requires_gate),
            advt_number: job.advt_number || '',
            summary: job.summary || '',
            domains: job.domains || [],
            trust_level: job.trust_level || '',
            verification_note: job.verification_note || '',
            is_competitive_exam: Boolean(job.is_competitive_exam),
            min_experience_years:
              job.min_experience_years == null ? null : job.min_experience_years,
          };
          saveJson(LS.saved, next);
          showToast('Saved. Its last date is now counted down in Saved.');
        }
        return next;
      });
    },
    [showToast],
  );

  const handleToggleNotify = async () => {
    if (notifyEnabled) {
      setNotifyEnabled(false);
      writeStore(LS.notify, '0');
      showToast('Closing-date reminders off.');
      return;
    }
    let perm = notifyPermission();
    if (perm !== 'unsupported' && perm !== 'granted') {
      try {
        perm = await Notification.requestPermission();
      } catch {
        perm = notifyPermission();
      }
    }
    setNotifyEnabled(true);
    writeStore(LS.notify, '1');
    if (perm === 'granted') {
      showToast(
        'Reminders on. Alerts will appear while GovPulse is open, 3 days before a saved deadline.',
      );
      reminderCheck(true, savedList);
    } else if (perm === 'denied') {
      showToast('Reminders on in Saved. Your browser blocked system alerts.');
    } else {
      showToast('Reminders on. The countdown stays in Saved.');
    }
  };

  const handleScan = async () => {
    if (scanning) return;
    setScanning(true);
    showToast('Scanning official feeds for the latest notices…');
    try {
      await triggerDiscoverApi();
      if (scanTimerRef.current !== null) window.clearTimeout(scanTimerRef.current);
      scanTimerRef.current = window.setTimeout(() => {
        setScanning((cur) => {
          if (cur) {
            if (profile) void loadMatches(profile, { force: true, quiet: true });
            showToast('Feeds checked. Your shortlist is up to date.');
          }
          return false;
        });
      }, 45000);
    } catch (err) {
      setScanning(false);
      const msg =
        err instanceof Error && err.message
          ? err.message
          : 'Discovery failed. Try again shortly.';
      showToast(msg, 'error');
    }
  };

  const handleWidenSectors = async () => {
    if (!profile) return;
    const cached = loadJson<Partial<UserProfile> | null>(LS.payload, null);
    const payload: UserProfile = {
      ...profile,
      ...(cached || {}),
      profile_id: profile.profile_id,
      interests: ALL_SECTORS.slice(),
    };
    try {
      const updated = await persistProfile(payload);
      showToast('All six sectors are now included.');
      await loadMatches(updated, { force: true });
    } catch (err) {
      showToast(
        `Could not update the sectors. ${err instanceof Error ? err.message : 'Try again.'}`,
        'error',
      );
    }
  };

  const handleSubmitOnboarding = async (payload: UserProfile, dob: string) => {
    setSubmittingProfile(true);
    setSubmitError(null);
    const wasEditing = onboardingMode === 'edit';
    try {
      const savedProf = await persistProfile(payload, dob || dobFromAge(payload.age));
      removeStore(LS.draft);
      setOnboardingMode('none');
      setTab('matches');
      await loadMatches(savedProf, { force: true });
      showToast(wasEditing ? 'Profile updated. Shortlist refreshed.' : 'Your matches are ready.');
    } catch (err) {
      setSubmitError(
        err instanceof Error && err.message
          ? err.message
          : 'Could not save your profile. Please try again.',
      );
    } finally {
      setSubmittingProfile(false);
    }
  };

  const detailJob = useMemo(() => {
    if (!detailId) return null;
    const live = allJobs.find((j) => String(j.id) === detailId);
    if (live) return live;
    const snap = saved[detailId];
    return snap ? { ...snap, stale: true } : null;
  }, [detailId, allJobs, saved]);

  if (booting) {
    return null;
  }

  return (
    <>
      <a className="skip" href="#view">
        Skip to main content
      </a>

      {onboardingMode !== 'none' || !profile ? (
        <OnboardingWizard
          existingProfile={profile}
          editing={onboardingMode === 'edit'}
          isDark={isDark}
          submitting={submittingProfile}
          submitError={submitError}
          onToggleTheme={toggleTheme}
          onCancelEdit={() => {
            setSubmitError(null);
            setOnboardingMode('none');
          }}
          onSubmit={handleSubmitOnboarding}
        />
      ) : (
        <>
          <div className="shell" id="shell">
            <SidebarRail
              activeTab={tab}
              matchedCount={jobs.length}
              savedCount={Object.keys(saved).length}
              isDark={isDark}
              scanning={scanning}
              onSelectTab={handleSelectTab}
              onToggleTheme={toggleTheme}
              onScan={handleScan}
            />

            <div className="main">
              <Topbar
                isDark={isDark}
                scanning={scanning}
                onToggleTheme={toggleTheme}
                onOpenReminders={() => {
                  setTab('profile');
                  window.setTimeout(() => {
                    document
                      .getElementById('reminders')
                      ?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                  }, 60);
                }}
                onScan={handleScan}
              />

              <main className="view" id="view" tabIndex={-1} ref={mainViewRef}>
                {tab === 'matches' && (
                  <MatchesView
                    jobs={jobs}
                    blocked={blocked}
                    loading={loadingMatches}
                    error={matchError}
                    needsResave={needsResave}
                    savedIds={saved}
                    newIds={newIds}
                    onToggleSave={handleToggleSave}
                    onOpenDetail={(id) => {
                      handleMarkViewed(id);
                      setDetailId(id);
                    }}
                    onMarkViewed={handleMarkViewed}
                    onRetry={() => void loadMatches(profile, { force: true })}
                    onEditProfile={() => setOnboardingMode('edit')}
                    onScan={handleScan}
                    onWidenSectors={handleWidenSectors}
                  />
                )}

                {tab === 'saved' && (
                  <SavedView
                    savedJobs={savedList}
                    notifyEnabled={notifyEnabled}
                    notifyPermission={notifyPermission()}
                    onToggleNotify={handleToggleNotify}
                    onOpenDetail={(id) => setDetailId(id)}
                    onToggleSave={handleToggleSave}
                    onBrowseMatches={() => handleSelectTab('matches')}
                  />
                )}

                {tab === 'profile' && (
                  <ProfileView
                    profile={profile}
                    avatarId={avatarId}
                    matchedCount={jobs.length}
                    blockedCount={blocked.length}
                    savedCount={Object.keys(saved).length}
                    loadedAt={loadedAt}
                    notifyEnabled={notifyEnabled}
                    notifyPermission={notifyPermission()}
                    scanning={scanning}
                    onEditProfile={() => setOnboardingMode('edit')}
                    onOpenAvatarPicker={() => setAvatarPickerOpen(true)}
                    onToggleNotify={handleToggleNotify}
                    onScan={handleScan}
                    onRefreshShortlist={() => void loadMatches(profile, { force: true })}
                  />
                )}
              </main>
            </div>
          </div>

          <TabBar
            activeTab={tab}
            savedCount={Object.keys(saved).length}
            onSelectTab={handleSelectTab}
          />
        </>
      )}

      <DetailSheet
        job={detailJob}
        isSaved={detailJob ? Boolean(saved[String(detailJob.id)]) : false}
        userCategory={profile?.category}
        onClose={() => setDetailId(null)}
        onToggleSave={handleToggleSave}
      />

      <AvatarPickerModal
        open={avatarPickerOpen}
        name={profile?.name}
        currentAvatar={avatarId}
        onClose={() => setAvatarPickerOpen(false)}
        onSave={(nextAvatar) => {
          setAvatarId(nextAvatar);
          writeStore(LS.avatar, nextAvatar);
          showToast('Profile picture updated.');
        }}
      />

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </>
  );
}
