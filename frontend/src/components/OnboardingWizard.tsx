import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ALL_SECTORS,
  CATEGORIES,
  DEGREES,
  EXPERIENCE,
  RELAX,
  SECTORS,
  STATES,
  WIZARD_STEPS,
  streamOptions,
} from '../constants/taxonomy';
import type { OnboardingDraft, UserProfile } from '../types/job';
import { ageFromDob, dobBounds, dobFromAge } from '../utils/date';
import { LS, loadJson, readStore, saveJson } from '../utils/storage';
import { BrandMark } from './BrandMark';
import { OptionChipGroup, ToggleLine } from './FormControls';
import { IconAlert, IconCheck, IconClose, IconInfo, IconSearch } from './Icons';
import { ThemeToggle } from './ThemeToggle';

interface OnboardingWizardProps {
  existingProfile: UserProfile | null;
  editing: boolean;
  isDark: boolean;
  submitting: boolean;
  submitError: string | null;
  onToggleTheme: () => void;
  onCancelEdit: () => void;
  onSubmit: (payload: UserProfile, dob: string) => Promise<void>;
}

function buildInitialDraft(existingProfile: UserProfile | null, editing: boolean): OnboardingDraft {
  if (editing && existingProfile) {
    const savedDob = readStore(LS.dob);
    const dob =
      savedDob && ageFromDob(savedDob) !== null
        ? savedDob
        : existingProfile.age
          ? dobFromAge(existingProfile.age)
          : '';
    const expStr =
      EXPERIENCE.find((e) => Number(e.v) === Number(existingProfile.experience_years))?.v ?? '0';
    return {
      name: existingProfile.name || '',
      dob,
      category: existingProfile.category || 'General',
      degree: existingProfile.degree || '',
      stream: existingProfile.stream || 'All',
      experience_years: expStr,
      has_gate_score: Boolean(existingProfile.has_gate_score),
      has_diploma: Boolean(existingProfile.has_diploma),
      interests:
        Array.isArray(existingProfile.interests) && existingProfile.interests.length
          ? existingProfile.interests
          : ALL_SECTORS.slice(),
      preferred_states:
        Array.isArray(existingProfile.preferred_states) && existingProfile.preferred_states.length
          ? existingProfile.preferred_states
          : ['All India'],
      include_competitive_exams: existingProfile.include_competitive_exams !== false,
      step: 0,
    };
  }

  const savedDraft = loadJson<Partial<OnboardingDraft> | null>(LS.draft, null);
  return {
    name: savedDraft?.name || readStore('govpulse.name') || '',
    dob: savedDraft?.dob || readStore(LS.dob) || '',
    category: (savedDraft?.category as UserProfile['category']) || 'General',
    degree: savedDraft?.degree || '',
    stream: savedDraft?.stream || '',
    experience_years: savedDraft?.experience_years || '0',
    has_gate_score: Boolean(savedDraft?.has_gate_score),
    has_diploma: Boolean(savedDraft?.has_diploma),
    interests:
      Array.isArray(savedDraft?.interests) && savedDraft.interests.length
        ? savedDraft.interests
        : ALL_SECTORS.slice(),
    preferred_states:
      Array.isArray(savedDraft?.preferred_states) && savedDraft.preferred_states.length
        ? savedDraft.preferred_states
        : ['All India'],
    include_competitive_exams: savedDraft?.include_competitive_exams !== false,
    step: typeof savedDraft?.step === 'number' ? savedDraft.step : 0,
  };
}

export function OnboardingWizard({
  existingProfile,
  editing,
  isDark,
  submitting,
  submitError,
  onToggleTheme,
  onCancelEdit,
  onSubmit,
}: OnboardingWizardProps) {
  const [draft, setDraft] = useState<OnboardingDraft>(() =>
    buildInitialDraft(existingProfile, editing),
  );
  const [step, setStep] = useState<number>(() => {
    if (editing) return 0;
    const initial = buildInitialDraft(existingProfile, false);
    return Math.max(0, Math.min(WIZARD_STEPS.length - 1, initial.step || 0));
  });
  const [maxVisited, setMaxVisited] = useState<number>(() =>
    editing ? WIZARD_STEPS.length - 1 : step,
  );
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [stateQuery, setStateQuery] = useState('');
  const titleRef = useRef<HTMLHeadingElement | null>(null);
  const bounds = useMemo(() => dobBounds(), []);

  useEffect(() => {
    if (!editing) {
      saveJson(LS.draft, { ...draft, step });
    }
  }, [draft, step, editing]);

  const streams = useMemo(() => streamOptions(draft.degree), [draft.degree]);
  const showGate = draft.degree === 'BTech' || draft.degree === 'MTech';
  const computedAge = useMemo(() => ageFromDob(draft.dob), [draft.dob]);
  const relaxYears = RELAX[draft.category] || 0;
  const filteredStates = useMemo(() => {
    const q = stateQuery.trim().toLowerCase();
    if (!q) return STATES;
    return STATES.filter(
      (st) => st.l.toLowerCase().includes(q) || st.v.toLowerCase().includes(q),
    );
  }, [stateQuery]);

  const validateStep = (s: number): Record<string, string> => {
    const next: Record<string, string> = {};
    if (s === 0) {
      if (!draft.name.trim()) next.name = 'Please enter your name.';
    } else if (s === 1) {
      if (!draft.dob) {
        next.dob = 'Please enter your date of birth.';
      } else if (computedAge === null || computedAge < 16 || computedAge > 65) {
        next.dob = 'Age must be between 16 and 65 years for government & PSU jobs.';
      }
      if (!draft.category) next.category = 'Please choose your reservation category.';
    } else if (s === 2) {
      if (!draft.degree) {
        next.degree = 'Please select your highest qualification.';
      } else if (streams.length > 0 && !draft.stream) {
        next.stream = 'Please choose your branch or specialisation.';
      }
    } else if (s === 3) {
      if (!draft.interests.length) {
        next.interests = 'Select at least one sector.';
      }
    } else if (s === 4) {
      if (!draft.preferred_states.length) {
        next.states = 'Select All India or at least one state.';
      }
    }
    return next;
  };

  const goStep = (next: number) => {
    const bounded = Math.max(0, Math.min(WIZARD_STEPS.length - 1, next));
    setErrors({});
    setStep(bounded);
    setMaxVisited((prev) => Math.max(prev, bounded));
    window.setTimeout(() => {
      titleRef.current?.focus({ preventScroll: true });
    }, 10);
  };

  const handleNextOrSubmit = async () => {
    const stepErrs = validateStep(step);
    if (Object.keys(stepErrs).length) {
      setErrors(stepErrs);
      return;
    }
    if (step < WIZARD_STEPS.length - 1) {
      goStep(step + 1);
      return;
    }

    for (let i = 0; i < WIZARD_STEPS.length; i++) {
      const errs = validateStep(i);
      if (Object.keys(errs).length) {
        setStep(i);
        setErrors(errs);
        return;
      }
    }

    const age = ageFromDob(draft.dob) ?? 25;
    const payload: UserProfile = {
      ...(editing && existingProfile?.profile_id ? { profile_id: existingProfile.profile_id } : {}),
      name: draft.name.trim(),
      age,
      category: draft.category,
      degree: draft.degree,
      stream: streams.length ? draft.stream : 'All',
      experience_years: Number(draft.experience_years || 0),
      has_gate_score: showGate ? draft.has_gate_score : false,
      has_diploma: showGate ? draft.has_diploma : false,
      interests: draft.interests.length ? draft.interests : ALL_SECTORS.slice(),
      preferred_states: draft.preferred_states.length ? draft.preferred_states : ['All India'],
      include_competitive_exams: draft.include_competitive_exams,
    };
    await onSubmit(payload, draft.dob);
  };

  const toggleSector = (val: string) => {
    setErrors((e) => ({ ...e, interests: '' }));
    setDraft((d) => {
      const exists = d.interests.includes(val);
      const interests = exists ? d.interests.filter((x) => x !== val) : [...d.interests, val];
      return { ...d, interests };
    });
  };

  const toggleState = (val: string) => {
    setErrors((e) => ({ ...e, states: '' }));
    setDraft((d) => {
      if (val === 'All India') {
        return { ...d, preferred_states: ['All India'] };
      }
      const withoutAll = d.preferred_states.filter((x) => x !== 'All India');
      const exists = withoutAll.includes(val);
      const next = exists ? withoutAll.filter((x) => x !== val) : [...withoutAll, val];
      return { ...d, preferred_states: next.length ? next : ['All India'] };
    });
  };

  return (
    <div className="onb" id="onboarding">
      <div className="onb__wrap">
        <div>
          <div className="onb__brand">
            <BrandMark subtitle="AI notice desk" />
            <ThemeToggle isDark={isDark} onToggle={onToggleTheme} />
          </div>

          <div className="onb__intro">
            <h1>Only the government jobs you actually qualify for.</h1>
            <p className="onb__lede">
              Tell us your date of birth, category, qualification, and preferred states. We filter
              central, state, PSU, and banking notices automatically and track every deadline.
            </p>
          </div>

          <ol className="wizrail" aria-label="Setup steps">
            {WIZARD_STEPS.map((ws, idx) => {
              const isDone = idx < step;
              const isActive = idx === step;
              const canJump = editing || idx <= maxVisited;
              return (
                <li
                  key={ws.title}
                  className={`wizrail__item${isDone ? ' is-done' : ''}${isActive ? ' is-active' : ''}`}
                >
                  <button
                    type="button"
                    className="wizrail__btn"
                    disabled={!canJump}
                    onClick={() => {
                      if (canJump) goStep(idx);
                    }}
                  >
                    <span className="wizrail__n">{isDone ? <IconCheck /> : idx + 1}</span>
                    <span>
                      <strong>{ws.title}</strong>
                      <em>{ws.sub}</em>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>

          <p className="onb__note">
            No account or password needed. Your profile stays on this device and syncs with the
            GovPulse matching engine.
          </p>
        </div>

        <div className="wiz__card">
          <div className="wiz__top">
            <div className="pips" aria-hidden="true">
              {WIZARD_STEPS.map((ws, idx) => (
                <i
                  key={ws.title}
                  className={idx < step ? 'is-done' : idx === step ? 'is-current' : undefined}
                />
              ))}
            </div>
            <p className="wiz__count">
              Step <b>{step + 1}</b> of {WIZARD_STEPS.length} · {WIZARD_STEPS[step].heading}
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleNextOrSubmit();
            }}
            noValidate
          >
            {step === 0 && (
              <section className="step">
                <h2 className="step__title" tabIndex={-1} ref={titleRef}>
                  What should we call you?
                </h2>
                <p className="step__hint">Used to personalise your notice desk.</p>
                <div className="field">
                  <label className="field__label" htmlFor="f-name">
                    Full name
                  </label>
                  <input
                    id="f-name"
                    className="input"
                    type="text"
                    placeholder="e.g. Aarav Sharma"
                    autoComplete="name"
                    maxLength={80}
                    aria-invalid={Boolean(errors.name)}
                    value={draft.name}
                    onChange={(e) => {
                      setErrors((er) => ({ ...er, name: '' }));
                      setDraft((d) => ({ ...d, name: e.target.value }));
                    }}
                  />
                  {errors.name && (
                    <p className="field__error">
                      <IconAlert />
                      <span>{errors.name}</span>
                    </p>
                  )}
                </div>
              </section>
            )}

            {step === 1 && (
              <section className="step">
                <h2 className="step__title" tabIndex={-1} ref={titleRef}>
                  Date of birth &amp; category
                </h2>
                <p className="step__hint">
                  Used to check upper age limits and government age relaxation rules.
                </p>
                <div className="field">
                  <label className="field__label" htmlFor="f-dob">
                    Date of birth
                  </label>
                  <input
                    id="f-dob"
                    className="input"
                    type="date"
                    min={bounds.min}
                    max={bounds.max}
                    aria-invalid={Boolean(errors.dob)}
                    value={draft.dob}
                    onChange={(e) => {
                      setErrors((er) => ({ ...er, dob: '' }));
                      setDraft((d) => ({ ...d, dob: e.target.value }));
                    }}
                  />
                  {errors.dob && (
                    <p className="field__error">
                      <IconAlert />
                      <span>{errors.dob}</span>
                    </p>
                  )}
                  <div className={`age-readout${computedAge === null ? ' age-readout--muted' : ''}`}>
                    <IconInfo />
                    <span>
                      {computedAge !== null
                        ? `Age today: ${computedAge} years${
                            relaxYears
                              ? ` (+${relaxYears} yr ${draft.category} relaxation applied automatically)`
                              : ' (standard General / UR age limit)'
                          }`
                        : 'Select your date of birth to calculate eligibility age.'}
                    </span>
                  </div>
                </div>

                <OptionChipGroup
                  legendId="cat-legend"
                  label="Reservation category"
                  name="category"
                  mode="radio"
                  options={CATEGORIES}
                  selected={draft.category}
                  error={errors.category}
                  onChange={(val) => {
                    setErrors((er) => ({ ...er, category: '' }));
                    setDraft((d) => ({ ...d, category: val as UserProfile['category'] }));
                  }}
                />
              </section>
            )}

            {step === 2 && (
              <section className="step">
                <h2 className="step__title" tabIndex={-1} ref={titleRef}>
                  Highest qualification
                </h2>
                <p className="step__hint">
                  Choose the highest degree or certificate you currently hold.
                </p>

                <OptionChipGroup
                  legendId="deg-legend"
                  label="Qualification"
                  name="degree"
                  mode="radio"
                  options={DEGREES}
                  selected={draft.degree}
                  error={errors.degree}
                  onChange={(degVal) => {
                    const nextStreams = streamOptions(degVal);
                    setErrors((er) => ({ ...er, degree: '', stream: '' }));
                    setDraft((d) => ({
                      ...d,
                      degree: degVal,
                      stream: nextStreams.some((s) => s.v === d.stream)
                        ? d.stream
                        : nextStreams.length === 1
                          ? nextStreams[0].v
                          : '',
                    }));
                  }}
                />

                {streams.length > 0 && (
                  <OptionChipGroup
                    legendId="stream-legend"
                    label="Your branch or specialisation"
                    name="stream"
                    mode="radio"
                    options={streams}
                    selected={draft.stream}
                    error={errors.stream}
                    onChange={(val) => {
                      setErrors((er) => ({ ...er, stream: '' }));
                      setDraft((d) => ({ ...d, stream: val }));
                    }}
                  />
                )}

                {showGate && (
                  <>
                    <ToggleLine
                      checked={draft.has_gate_score}
                      title="I have a valid GATE score"
                      subtitle="Unlocks PSU & Scientist posts that require GATE"
                      onChange={(checked) =>
                        setDraft((d) => ({ ...d, has_gate_score: checked }))
                      }
                    />
                    <ToggleLine
                      checked={draft.has_diploma}
                      title="I also hold a Diploma (lateral entry)"
                      subtitle="Unlocks Diploma-level Junior Engineer & PSU Technician posts"
                      onChange={(checked) =>
                        setDraft((d) => ({ ...d, has_diploma: checked }))
                      }
                    />
                  </>
                )}
              </section>
            )}

            {step === 3 && (
              <section className="step">
                <h2 className="step__title" tabIndex={-1} ref={titleRef}>
                  Experience &amp; preferred sectors
                </h2>
                <p className="step__hint">
                  Filter out posts requiring more experience and focus on sectors you want.
                </p>

                <OptionChipGroup
                  legendId="exp-legend"
                  label="Work experience"
                  name="experience_years"
                  mode="radio"
                  options={EXPERIENCE}
                  selected={draft.experience_years}
                  onChange={(val) => setDraft((d) => ({ ...d, experience_years: val }))}
                />

                <OptionChipGroup
                  legendId="sec-legend"
                  label="Sectors to follow"
                  name="interests"
                  mode="checkbox"
                  options={SECTORS}
                  selected={draft.interests}
                  error={errors.interests}
                  onChange={toggleSector}
                />

                <ToggleLine
                  checked={draft.include_competitive_exams}
                  title="Include national competitive exams (UPSC, SSC, Banking, Railways)"
                  subtitle="Turn off to see only direct recruitment & PSU openings"
                  onChange={(checked) =>
                    setDraft((d) => ({ ...d, include_competitive_exams: checked }))
                  }
                />
              </section>
            )}

            {step === 4 && (
              <section className="step">
                <h2 className="step__title" tabIndex={-1} ref={titleRef}>
                  Preferred states
                </h2>
                <p className="step__hint">
                  Central &amp; PSU jobs show everywhere. Choose states for state-government
                  openings, or pick All India.
                </p>

                <div className="field">
                  <div className="search state-search">
                    <IconSearch />
                    <label className="sr-only" htmlFor="state-search">
                      Search states or union territories
                    </label>
                    <input
                      id="state-search"
                      type="text"
                      placeholder="Search state or union territory"
                      autoComplete="off"
                      value={stateQuery}
                      onChange={(e) => setStateQuery(e.target.value)}
                    />
                    {stateQuery && (
                      <button
                        type="button"
                        className="state-search__clear"
                        aria-label="Clear state search"
                        onClick={() => setStateQuery('')}
                      >
                        <IconClose />
                      </button>
                    )}
                  </div>
                  <p className="state-selected-hint">
                    Selected:{' '}
                    <strong>
                      {draft.preferred_states.includes('All India')
                        ? 'All India'
                        : `${draft.preferred_states.length} (${draft.preferred_states.join(', ')})`}
                    </strong>
                  </p>
                </div>

                {filteredStates.length > 0 ? (
                  <OptionChipGroup
                    legendId="state-legend"
                    label="States / Union Territories (multi-select)"
                    name="preferred_states"
                    mode="checkbox"
                    options={filteredStates}
                    selected={draft.preferred_states}
                    scrollable
                    error={errors.states}
                    onChange={toggleState}
                  />
                ) : (
                  <div className="state-empty">
                    <p>No state or union territory matches &ldquo;{stateQuery.trim()}&rdquo;.</p>
                    <button
                      type="button"
                      className="btn btn--ghost btn--sm"
                      onClick={() => setStateQuery('')}
                    >
                      Show all states
                    </button>
                  </div>
                )}
              </section>
            )}

            {submitError && (
              <div className="alert" id="wizard-error" role="alert">
                <IconAlert />
                <div>
                  <strong>Could not save profile</strong>
                  <span>{submitError}</span>
                </div>
              </div>
            )}

            <div className="wiz__foot">
              {step > 0 && (
                <button
                  type="button"
                  className="btn btn--ghost"
                  onClick={() => goStep(step - 1)}
                >
                  Back
                </button>
              )}
              {editing && (
                <button type="button" className="btn btn--quiet" onClick={onCancelEdit}>
                  Cancel
                </button>
              )}
              <div className="wiz__foot-right">
                <button type="submit" className="btn btn--primary" disabled={submitting}>
                  {submitting
                    ? 'Saving…'
                    : editing && step === WIZARD_STEPS.length - 1
                      ? 'Save & update'
                      : WIZARD_STEPS[step].cta}
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
