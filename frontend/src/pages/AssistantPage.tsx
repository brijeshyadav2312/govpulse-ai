import { useState } from "react";
import { Bot, ExternalLink, KeyRound, Send, ShieldCheck, X } from "lucide-react";
import { askAssistant } from "../api/client";
import type { AssistantConfig, ChatMessage, Job, UserProfile } from "../types/job";

const PRESETS = [
  {
    label: "Gemini (OpenAI-compatible)",
    baseUrl: "https://generativelanguage.googleapis.com/v1beta/openai/",
    model: "gemini-3.5-flash-lite",
  },
  {
    label: "OpenAI",
    baseUrl: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
  },
  {
    label: "Groq",
    baseUrl: "https://api.groq.com/openai/v1",
    model: "llama-3.3-70b-versatile",
  },
];

interface AssistantPageProps {
  profile: UserProfile | null;
  attachedJob: Job | null;
  onClearAttachedJob: () => void;
  config: AssistantConfig;
  onSaveConfig: (cfg: AssistantConfig) => void;
  onToast: (msg: string, kind?: "ok" | "error") => void;
}

export function AssistantPage({
  profile,
  attachedJob,
  onClearAttachedJob,
  config,
  onSaveConfig,
  onToast,
}: AssistantPageProps) {
  const [apiKey, setApiKey] = useState(config.apiKey);
  const [baseUrl, setBaseUrl] = useState(
    config.baseUrl || PRESETS[0].baseUrl
  );
  const [model, setModel] = useState(config.model || PRESETS[0].model);
  const [showSettings, setShowSettings] = useState(!config.apiKey);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  function handleSaveKey(e: React.FormEvent) {
    e.preventDefault();
    if (!apiKey.trim()) {
      onToast("Enter your OpenAI-compatible API key.", "error");
      return;
    }
    const next = {
      apiKey: apiKey.trim(),
      baseUrl: baseUrl.trim() || PRESETS[0].baseUrl,
      model: model.trim() || PRESETS[0].model,
    };
    onSaveConfig(next);
    setShowSettings(false);
    onToast("API key saved on this device.");
  }

  async function sendQuestion(questionText?: string) {
    const q = (questionText ?? input).trim();
    if (!q || sending) return;
    if (!config.apiKey.trim()) {
      setShowSettings(true);
      onToast("Please attach and save your API key first.", "error");
      return;
    }

    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: q }];
    setMessages(nextMessages);
    if (!questionText) setInput("");
    setSending(true);

    try {
      const res = await askAssistant({
        api_key: config.apiKey,
        base_url: config.baseUrl,
        model: config.model,
        profile_id: profile?.profile_id,
        job_id: attachedJob?.id,
        messages: nextMessages.map((m) => ({ role: m.role, content: m.content })),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          sources: res.sources,
          model: res.model,
        },
      ]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to contact AI provider.";
      onToast(msg, "error");
    } finally {
      setSending(false);
    }
  }

  const quickPrompts = attachedJob
    ? [
        "Am I eligible for this post based on my profile?",
        "Summarize the selection process, fee, and last date.",
        "What documents and preparation steps should I check?",
      ]
    : [
        "How do I choose between PSU and Bank SO openings?",
        "What should I check before applying for any government post?",
      ];

  return (
    <div>
      <header className="screen-head">
        <p className="eyebrow">AI Assistant · Grounded Mode</p>
        <h1>Exam &amp; Eligibility AI Assistant</h1>
        <p className="lede">
          Attach your OpenAI-compatible API key (Gemini, OpenAI, or Groq) and ask follow-up questions. Answers are strictly grounded in the official notice data.
        </p>
      </header>

      {/* API Key Configuration Panel */}
      <section className="pcard">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <KeyRound size={18} style={{ color: "var(--accent)" }} />
            <div>
              <h2 style={{ margin: 0 }}>API Key Connection</h2>
              <p style={{ fontSize: 12, color: "var(--muted)" }}>
                {config.apiKey
                  ? `Connected (${config.model || PRESETS[0].model}) · Stored locally on your device`
                  : "No API key saved yet"}
              </p>
            </div>
          </div>
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => setShowSettings((s) => !s)}
          >
            {showSettings ? "Hide Settings" : "Configure Key"}
          </button>
        </div>

        {showSettings && (
          <form onSubmit={handleSaveKey} style={{ display: "grid", gap: 12, marginTop: 14, paddingTop: 14, borderTop: "1px solid var(--border)" }}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className={`chip ${baseUrl === p.baseUrl ? "is-on" : ""}`}
                  onClick={() => {
                    setBaseUrl(p.baseUrl);
                    setModel(p.model);
                  }}
                >
                  {p.label}
                </button>
              ))}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                  API Key
                </label>
                <input
                  className="input"
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Paste your Gemini / OpenAI-compatible key"
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                  OpenAI-Compatible Base URL
                </label>
                <input
                  className="input"
                  type="url"
                  value={baseUrl}
                  onChange={(e) => setBaseUrl(e.target.value)}
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                  Model
                </label>
                <input
                  className="input"
                  type="text"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                />
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button type="submit" className="btn btn--primary btn--sm">
                Save API Key
              </button>
            </div>
          </form>
        )}
      </section>

      {/* Attached Job Context Pill */}
      {attachedJob && (
        <div
          className="pcard"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
            borderColor: "var(--accent)",
            background: "var(--accent-soft)",
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: "var(--accent-ink)" }}>
              Attached Job Context
            </div>
            <div style={{ fontSize: 14, fontWeight: 700 }}>
              {attachedJob.organization} — {attachedJob.post_title}
            </div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Last Date: {attachedJob.last_date} · {attachedJob.qualification}
            </div>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onClearAttachedJob}
            aria-label="Detach job"
          >
            <X size={16} />
          </button>
        </div>
      )}

      {/* Grounded Chat Box */}
      <div className="chat-box">
        {messages.length === 0 ? (
          <div style={{ margin: "auto", textAlign: "center", maxWidth: 480, padding: 12 }}>
            <Bot size={32} style={{ margin: "0 auto 10px", color: "var(--accent)" }} />
            <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 4 }}>
              Anti-Hallucination Grounded Q&amp;A
            </div>
            <p style={{ fontSize: 13, color: "var(--muted)", marginBottom: 14 }}>
              {attachedJob
                ? "Ask anything about this job—eligibility, age limit, fee, selection stages, or deadlines."
                : "Click \"Ask AI\" on any job card in Matches to attach its official notice here, or ask a general question below."}
            </p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "center" }}>
              {quickPrompts.map((qp) => (
                <button
                  key={qp}
                  type="button"
                  className="chip"
                  onClick={() => sendQuestion(qp)}
                >
                  {qp}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m, idx) => (
            <div key={idx} className={`msg msg--${m.role}`}>
              <div>{m.content}</div>
              {m.sources && m.sources.length > 0 && (
                <div className="msg__sources">
                  <div style={{ display: "flex", alignItems: "center", gap: 5, fontWeight: 600, marginBottom: 4 }}>
                    <ShieldCheck size={13} style={{ color: "var(--ok)" }} />
                    Verified Official Sources ({m.model})
                  </div>
                  {m.sources.map((src) => (
                    <div key={src}>
                      <a href={src} target="_blank" rel="noopener noreferrer">
                        {src} <ExternalLink size={11} style={{ display: "inline" }} />
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
        {sending && (
          <div className="msg msg--assistant" style={{ color: "var(--muted)" }}>
            Checking official notice details…
          </div>
        )}
      </div>

      {/* Chat Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        style={{ display: "flex", gap: 8, marginTop: 12 }}
      >
        <input
          className="input"
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            attachedJob
              ? `Ask about ${attachedJob.organization}…`
              : "Ask a question about eligibility, dates, or exams…"
          }
        />
        <button
          type="submit"
          className="btn btn--primary"
          disabled={sending || !input.trim()}
        >
          <Send size={15} />
          Ask
        </button>
      </form>
    </div>
  );
}
