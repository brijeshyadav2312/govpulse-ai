import { useState } from "react";
import type { Category, UserProfile } from "../types/job";

const DEGREES = [
  { v: "BTech", l: "B.Tech / B.E." },
  { v: "MTech", l: "M.Tech / M.E." },
  { v: "Diploma", l: "Engineering Diploma" },
  { v: "MCA", l: "MCA / M.Sc (CS/IT)" },
  { v: "MBA", l: "MBA / PGDM" },
  { v: "AnyGraduate", l: "Any Bachelor's Degree" },
  { v: "12th", l: "12th Pass" },
  { v: "10th", l: "10th / ITI" },
  { v: "LLB", l: "LLB (Law)" },
  { v: "MBBS", l: "MBBS / Medical" },
  { v: "CA", l: "CA / ICWA / CS" },
];

const STREAMS: Record<string, { v: string; l: string }[]> = {
  BTech: [
    { v: "IT_CS", l: "IT / Computer Science" },
    { v: "ECE", l: "Electronics & Comm. (ECE)" },
    { v: "Electrical", l: "Electrical Engineering" },
    { v: "Mechanical", l: "Mechanical Engineering" },
    { v: "Chemical", l: "Chemical Engineering" },
    { v: "Civil", l: "Civil Engineering" },
    { v: "All", l: "Other / Any Engineering" },
  ],
  MTech: [
    { v: "IT_CS", l: "IT / Computer Science" },
    { v: "ECE", l: "Electronics / VLSI" },
    { v: "Electrical", l: "Electrical Engineering" },
    { v: "Mechanical", l: "Mechanical Engineering" },
    { v: "Chemical", l: "Chemical Engineering" },
    { v: "Civil", l: "Civil Engineering" },
    { v: "All", l: "Other Specialization" },
  ],
  Diploma: [
    { v: "IT_CS", l: "IT / Computer Science" },
    { v: "ECE", l: "Electronics" },
    { v: "Electrical", l: "Electrical" },
    { v: "Mechanical", l: "Mechanical" },
    { v: "Chemical", l: "Chemical" },
    { v: "Civil", l: "Civil" },
    { v: "All", l: "Other Trade" },
  ],
  MCA: [{ v: "IT_CS", l: "Computer Applications / IT" }],
  MBA: [
    { v: "HR", l: "Human Resources (HR)" },
    { v: "Finance", l: "Finance / Banking" },
    { v: "All", l: "Operations / General Mgmt" },
  ],
  LLB: [{ v: "Legal", l: "Law / Legal" }],
  MBBS: [{ v: "Medical", l: "Medical / Healthcare" }],
  CA: [{ v: "Finance", l: "Finance / Audit" }],
};

const SECTORS = [
  "PSU",
  "Central Gov",
  "State Gov",
  "Semi-Gov",
  "Bank/Regulator",
  "Police/Defence",
  "Railway",
];

const CATEGORIES: { v: Category; l: string }[] = [
  { v: "General", l: "General / UR" },
  { v: "OBC", l: "OBC-NCL (+3 yrs)" },
  { v: "SC", l: "SC (+5 yrs)" },
  { v: "ST", l: "ST (+5 yrs)" },
  { v: "PwBD", l: "PwBD (+10 yrs)" },
  { v: "Ex-Serviceman", l: "Ex-Serviceman (+5 yrs)" },
];

interface OnboardingPageProps {
  initialProfile: UserProfile | null;
  saving: boolean;
  onCancel?: () => void;
  onSave: (profile: UserProfile) => void;
}

export function OnboardingPage({
  initialProfile,
  saving,
  onCancel,
  onSave,
}: OnboardingPageProps) {
  const [name, setName] = useState(initialProfile?.name || "");
  const [age, setAge] = useState(initialProfile?.age ?? 25);
  const [category, setCategory] = useState<Category>(initialProfile?.category || "General");
  const [degree, setDegree] = useState(initialProfile?.degree || "BTech");
  const [stream, setStream] = useState(initialProfile?.stream || "IT_CS");
  const [exp, setExp] = useState(initialProfile?.experience_years ?? 0);
  const [gate, setGate] = useState(initialProfile?.has_gate_score ?? false);
  const [interests, setInterests] = useState<string[]>(
    initialProfile?.interests?.length
      ? initialProfile.interests
      : ["PSU", "Central Gov", "Bank/Regulator"]
  );
  const [compExams, setCompExams] = useState(
    initialProfile?.include_competitive_exams ?? true
  );
  const [error, setError] = useState("");

  const streamChoices = STREAMS[degree] || [];
  const isEng = ["BTech", "MTech", "Diploma"].includes(degree);

  function handleDegreeSelect(nextDeg: string) {
    setDegree(nextDeg);
    const opts = STREAMS[nextDeg];
    setStream(opts && opts.length ? opts[0].v : "All");
  }

  function toggleSector(s: string) {
    setInterests((prev) =>
      prev.includes(s)
        ? prev.length > 1
          ? prev.filter((x) => x !== s)
          : prev
        : [...prev, s]
    );
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setError("Please enter your name.");
      return;
    }
    if (age < 16 || age > 65) {
      setError("Age must be between 16 and 65.");
      return;
    }
    setError("");
    onSave({
      profile_id: initialProfile?.profile_id,
      name: name.trim(),
      age: Number(age),
      category,
      degree,
      stream: streamChoices.length ? stream : "All",
      experience_years: Number(exp),
      has_gate_score: isEng ? gate : false,
      interests,
      include_competitive_exams: compExams,
    });
  }

  return (
    <div className="onb">
      <form className="onb__card" onSubmit={handleSubmit}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
          <span className="brand__mark">
            <img src="/govpulse-logo.png" alt="" />
          </span>
          <div>
            <div style={{ fontWeight: 700, fontSize: 18 }}>GovPulse AI</div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Find government jobs you actually qualify for
            </div>
          </div>
        </div>

        <div style={{ display: "grid", gap: 14 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 12 }}>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                Full Name
              </label>
              <input
                className="input"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Brijesh"
              />
            </div>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                Age (Years)
              </label>
              <input
                className="input"
                type="number"
                min={16}
                max={65}
                value={age}
                onChange={(e) => setAge(Number(e.target.value))}
              />
            </div>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                Category (Age Relaxation)
              </label>
              <select
                className="input"
                value={category}
                onChange={(e) => setCategory(e.target.value as Category)}
              >
                {CATEGORIES.map((c) => (
                  <option key={c.v} value={c.v}>
                    {c.l}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                Highest Qualification
              </label>
              <select
                className="input"
                value={degree}
                onChange={(e) => handleDegreeSelect(e.target.value)}
              >
                {DEGREES.map((d) => (
                  <option key={d.v} value={d.v}>
                    {d.l}
                  </option>
                ))}
              </select>
            </div>

            {streamChoices.length > 0 && (
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                  Branch / Specialization
                </label>
                <select
                  className="input"
                  value={stream}
                  onChange={(e) => setStream(e.target.value)}
                >
                  {streamChoices.map((s) => (
                    <option key={s.v} value={s.v}>
                      {s.l}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, alignItems: "end" }}>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 5 }}>
                Work Experience (Years)
              </label>
              <input
                className="input"
                type="number"
                min={0}
                max={40}
                step={0.5}
                value={exp}
                onChange={(e) => setExp(Number(e.target.value))}
              />
            </div>
            {isEng && (
              <label style={{ display: "flex", alignItems: "center", gap: 8, paddingBottom: 10, fontSize: 13, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={gate}
                  onChange={(e) => setGate(e.target.checked)}
                />
                I have a valid GATE score
              </label>
            )}
          </div>

          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 7 }}>
              Preferred Sectors
            </label>
            <div className="chip-grid">
              {SECTORS.map((s) => (
                <button
                  key={s}
                  type="button"
                  className={`chip-opt ${interests.includes(s) ? "is-selected" : ""}`}
                  onClick={() => toggleSector(s)}
                >
                  {interests.includes(s) ? "✓ " : ""}
                  {s}
                </button>
              ))}
            </div>
          </div>

          <label
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: 10,
              padding: 12,
              borderRadius: 10,
              background: "var(--surface-2)",
              border: "1px solid var(--border)",
              cursor: "pointer",
              fontSize: 13,
            }}
          >
            <input
              type="checkbox"
              checked={compExams}
              onChange={(e) => setCompExams(e.target.checked)}
              style={{ marginTop: 3 }}
            />
            <span>
              <strong>Include age-eligible Competitive Exams</strong>
              <span style={{ display: "block", fontSize: 12, color: "var(--muted)" }}>
                Show SSC CGL, CHSL, UPSC, State PCS, IBPS/SBI PO &amp; Clerk openings you qualify for.
              </span>
            </span>
          </label>

          {error && (
            <div style={{ color: "var(--danger)", fontSize: 13, fontWeight: 600 }}>
              {error}
            </div>
          )}

          <div style={{ display: "flex", gap: 10, marginTop: 4 }}>
            {onCancel && (
              <button type="button" className="btn btn--ghost" onClick={onCancel}>
                Cancel
              </button>
            )}
            <button
              type="submit"
              className="btn btn--primary"
              disabled={saving}
              style={{ flex: 1 }}
            >
              {saving ? "Saving…" : "Show My Matched Jobs →"}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
