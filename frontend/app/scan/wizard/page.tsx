"use client";
import { useState, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";

const STEPS = [
  { key: "targets", label: "Targets", number: 1 },
  { key: "depth", label: "Depth", number: 2 },
  { key: "schedule", label: "Schedule", number: 3 },
  { key: "review", label: "Review", number: 4 },
];

const PRESET_DOMAINS = [
  { name: "My Domains", domains: [] as string[], description: "Domains from your connected accounts" },
  { name: "Top 100", domains: [
    "google.com", "microsoft.com", "amazon.com", "apple.com", "meta.com",
    "netflix.com", "github.com", "cloudflare.com", "stripe.com", "vercel.com",
  ].slice(0, 10), description: "Popular SaaS & infrastructure domains" },
  { name: "Financial", domains: [
    "jpmorganchase.com", "bankofamerica.com", "wellsfargo.com", "citi.com",
    "goldmansachs.com", "morganstanley.com", "visa.com", "mastercard.com",
    "paypal.com", "stripe.com",
  ], description: "Major financial institutions" },
];

const DEPTH_OPTIONS = [
  { key: "certs", label: "Certificates (CT)", description: "Certificate Transparency logs, expiry, algorithms, chain validation", icon: "📜" },
  { key: "tls", label: "TLS / Network", description: "Cipher suites, TLS versions, key exchange, certificate deployment", icon: "🔐" },
  { key: "containers", label: "Containers", description: "Container images, base layers, embedded secrets, SBOM analysis", icon: "📦" },
  { key: "code", label: "Source Code", description: "Crypto usage in repos, hardcoded keys, algorithm inventory", icon: "💻" },
];

const SCHEDULE_OPTIONS = [
  { key: "once", label: "One-time", description: "Run once immediately", icon: "▶" },
  { key: "daily", label: "Daily", description: "Run every day at specified time", icon: "📅" },
  { key: "weekly", label: "Weekly", description: "Run weekly on selected day", icon: "📆" },
  { key: "monthly", label: "Monthly", description: "Run monthly on selected date", icon: "🗓" },
  { key: "cron", label: "Custom Cron", description: "Advanced cron expression", icon: "⚙" },
];

export default function ScanWizardPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [step, setStep] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Form data
  const [targets, setTargets] = useState<string>("");
  const [selectedPreset, setSelectedPreset] = useState<string>("custom");
  const [depthChecks, setDepthChecks] = useState<Record<string, boolean>>({
    certs: true, tls: true, containers: false, code: false,
  });
  const [schedule, setSchedule] = useState({
    type: "once" as "once" | "daily" | "weekly" | "monthly" | "cron",
    time: "02:00",
    dayOfWeek: 0,
    dayOfMonth: 1,
    cron: "0 2 * * *",
    timezone: "UTC",
  });
  const [estimatedTime, setEstimatedTime] = useState(0);

  // Load preset domains on mount
  useEffect(() => {
    api.get("/domains/mine").then((r) => {
      PRESET_DOMAINS[0].domains = r.data.domains || [];
    }).catch(() => {});
  }, []);

  // Handle preset selection
  useEffect(() => {
    if (selectedPreset !== "custom") {
      const preset = PRESET_DOMAINS.find(p => p.name.toLowerCase().replace(/\s+/g, "") === selectedPreset);
      if (preset) {
        setTargets(preset.domains.join("\n"));
      }
    }
  }, [selectedPreset]);

  // Estimate scan time
  useEffect(() => {
    const domainCount = targets.split("\n").filter(d => d.trim()).length;
    const activeDepth = Object.values(depthChecks).filter(Boolean).length;
    const baseMinutes = Math.max(1, domainCount * activeDepth * 1.5);
    setEstimatedTime(Math.ceil(baseMinutes));
  }, [targets, depthChecks]);

  const nextStep = () => {
    if (step === 0 && !targets.trim()) {
      setError("Please enter at least one target domain");
      return;
    }
    if (step === 1 && !Object.values(depthChecks).some(Boolean)) {
      setError("Please select at least one scan depth");
      return;
    }
    setError("");
    setStep(s => Math.min(s + 1, STEPS.length - 1));
  };

  const prevStep = () => {
    setError("");
    setStep(s => Math.max(s - 1, 0));
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError("");

    const domainList = targets.split("\n").map(d => d.trim()).filter(Boolean);
    const primaryDomain = domainList[0] || "multi-target";

    try {
      const { data } = await api.post("/scan/start", {
        domain: primaryDomain,
        domains: domainList.length > 1 ? domainList : undefined,
        scan_certs: depthChecks.certs,
        scan_network: depthChecks.tls,
        scan_containers: depthChecks.containers,
        scan_code: depthChecks.code,
        schedule: schedule.type !== "once" ? {
          type: schedule.type,
          time: schedule.time,
          day_of_week: schedule.dayOfWeek,
          day_of_month: schedule.dayOfMonth,
          cron: schedule.cron,
          timezone: schedule.timezone,
        } : undefined,
      });
      router.push(`/results/${data.scan_id}`);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to start scan");
      setLoading(false);
    }
  };

  const formatScheduleSummary = () => {
    const s = schedule;
    switch (s.type) {
      case "once": return "Run once immediately";
      case "daily": return `Daily at ${s.time} ${s.timezone}`;
      case "weekly": return `Weekly on ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][s.dayOfWeek]} at ${s.time} ${s.timezone}`;
      case "monthly": return `Monthly on day ${s.dayOfMonth} at ${s.time} ${s.timezone}`;
      case "cron": return `Custom cron: ${s.cron} (${s.timezone})`;
    }
  };

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="max-w-3xl mx-auto px-6 h-14 flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">▲</span>
            <span className="font-semibold tracking-tight">Lattice</span>
            <span className="eyebrow hidden sm:block">Scan Wizard</span>
          </Link>
          <Link href="/dashboard" className="btn btn-ghost text-sm">← Dashboard</Link>
        </div>
      </nav>

      <main className="max-w-3xl mx-auto px-6 py-8">
        {/* Progress indicator */}
        <div className="mb-8 fade-up">
          <div className="flex items-center justify-between">
            {STEPS.map((s, i) => (
              <React.Fragment key={s.key}>
                <div className="flex flex-col items-center">
                  <div className={`
                    flex items-center justify-center w-10 h-10 rounded-full border-2 text-sm font-semibold tnum
                    ${i < step ? "bg-lattice-cyan border-lattice-cyan text-lattice-bg"
                      : i === step ? "border-lattice-cyan text-lattice-cyan bg-lattice-bg"
                      : "border-lattice-line text-lattice-dim bg-lattice-bg"}
                  `}>
                    {i < step ? "✓" : s.number}
                  </div>
                  <span className={`text-xs mt-1.5 ${i <= step ? "text-lattice-text" : "text-lattice-dim"}`}>
                    {s.label}
                  </span>
                </div>
                {i < STEPS.length - 1 && (
                  <div className={`
                    flex-1 h-1 mx-2 rounded
                    ${i < step ? "bg-lattice-cyan" : "bg-lattice-line"}
                  `} />
                )}
              </React.Fragment>
            ))}
          </div>
        </div>

        <form onSubmit={(e) => { e.preventDefault(); if (step === STEPS.length - 1) handleSubmit(); else nextStep(); }}>
          {/* Step 1: Targets */}
          {step === 0 && (
            <div className="fade-up" key="targets">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 1 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Scan Targets</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Enter domains to scan. One per line. Wildcards supported (e.g., *.example.com).
                </p>
              </div>

              <div className="space-y-5">
                {/* Preset selector */}
                <div>
                  <label className="eyebrow block mb-2">Quick presets</label>
                  <div className="flex flex-wrap gap-2">
                    {PRESET_DOMAINS.map((preset) => (
                      <button
                        key={preset.name}
                        type="button"
                        onClick={() => setSelectedPreset(preset.name.toLowerCase().replace(/\s+/g, ""))}
                        className={`px-4 py-2 rounded-lg border text-sm transition ${
                          selectedPreset === preset.name.toLowerCase().replace(/\s+/g, "")
                            ? "border-lattice-cyan/60 bg-lattice-cyan/[0.07] text-lattice-cyan"
                            : "border-lattice-line bg-lattice-panel2 text-lattice-muted hover:border-white/20 hover:text-lattice-text"
                        }`}
                      >
                        {preset.name}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => { setSelectedPreset("custom"); setTargets(""); }}
                      className={`px-4 py-2 rounded-lg border text-sm transition ${
                        selectedPreset === "custom"
                          ? "border-lattice-cyan/60 bg-lattice-cyan/[0.07] text-lattice-cyan"
                          : "border-lattice-line bg-lattice-panel2 text-lattice-muted hover:border-white/20 hover:text-lattice-text"
                      }`}>
                      Custom
                    </button>
                  </div>
                  {selectedPreset !== "custom" && (
                    <p className="text-xs text-lattice-dim mt-2">{PRESET_DOMAINS.find(p => p.name.toLowerCase().replace(/\s+/g, "") === selectedPreset)?.description}</p>
                  )}
                </div>

                {/* Domain input */}
                <div>
                  <label htmlFor="scan-targets" className="eyebrow block mb-2">
                    Target domains <span className="text-lattice-dim font-normal">({targets.split("\n").filter(d => d.trim()).length})</span>
                  </label>
                  <textarea
                    id="scan-targets"
                    value={targets}
                    onChange={(e) => { setTargets(e.target.value); setSelectedPreset("custom"); }}
                    placeholder="example.com&#10;api.example.com&#10;*.internal.example.com"
                    rows={6}
                    className="field font-mono text-sm resize-y"
                    spellCheck={false}
                  />
                  <p className="text-xs text-lattice-dim mt-1.5">
                    One domain per line. Subdomain wildcards supported. Max 50 domains per scan.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Step 2: Depth */}
          {step === 1 && (
            <div className="fade-up" key="depth">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 2 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Scan Depth</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Choose what to analyze. Each depth adds time but covers more attack surface.
                </p>
              </div>

              <div className="space-y-3">
                {DEPTH_OPTIONS.map((opt) => (
                  <label key={opt.key} className="flex items-start gap-4 p-4 panel panel-hover border-lattice-line cursor-pointer group">
                    <input
                      type="checkbox"
                      checked={depthChecks[opt.key]}
                      onChange={(e) => setDepthChecks(prev => ({ ...prev, [opt.key]: e.target.checked }))}
                      className="mt-1 w-4 h-4 accent-lattice-cyan border-lattice-line bg-lattice-bg rounded"
                    />
                    <span className="text-2xl">{opt.icon}</span>
                    <div className="flex-1 min-w-0">
                      <div className="font-medium group-hover:text-lattice-cyan transition">{opt.label}</div>
                      <div className="text-sm text-lattice-muted mt-0.5">{opt.description}</div>
                    </div>
                    <span className={`text-xs font-mono tnum px-2 py-0.5 rounded ${depthChecks[opt.key] ? "bg-lattice-cyan/15 text-lattice-cyan border border-lattice-cyan/30" : "text-lattice-dim"}`}>
                      {depthChecks[opt.key] ? "ON" : "OFF"}
                    </span>
                  </label>
                ))}
              </div>

              <div className="mt-6 p-4 panel bg-lattice-panel2 border-lattice-line">
                <div className="flex items-center justify-between">
                  <span className="eyebrow">Estimated scan time</span>
                  <span className="tnum text-xl font-semibold text-lattice-cyan">{estimatedTime} min</span>
                </div>
                <p className="text-xs text-lattice-dim mt-1">
                  Based on {targets.split("\n").filter(d => d.trim()).length} domain(s) × {Object.values(depthChecks).filter(Boolean).length} depth module(s).
                </p>
              </div>
            </div>
          )}

          {/* Step 3: Schedule */}
          {step === 2 && (
            <div className="fade-up" key="schedule">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 3 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Schedule</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Run once or set up recurring scans to track risk over time.
                </p>
              </div>

              <div className="space-y-3 mb-6">
                {SCHEDULE_OPTIONS.map((opt) => (
                  <label key={opt.key} className="flex items-center gap-4 p-4 panel panel-hover border-lattice-line cursor-pointer group">
                    <input
                      type="radio"
                      name="schedule-type"
                      checked={schedule.type === opt.key}
                      onChange={() => setSchedule(prev => ({ ...prev, type: opt.key as any }))}
                      className="w-4 h-4 accent-lattice-cyan border-lattice-line bg-lattice-bg"
                    />
                    <span className="text-2xl">{opt.icon}</span>
                    <div className="flex-1">
                      <div className="font-medium group-hover:text-lattice-cyan transition">{opt.label}</div>
                      <div className="text-sm text-lattice-muted">{opt.description}</div>
                    </div>
                  </label>
                ))}
              </div>

              {/* Schedule options */}
              {schedule.type !== "once" && (
                <div className="panel p-4 space-y-4 border-lattice-line fade-up">
                  <div className="eyebrow mb-2">Schedule details</div>
                  
                  {schedule.type === "daily" && (
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="schedule-time" className="eyebrow block mb-1">Time (UTC)</label>
                        <input
                          id="schedule-time"
                          type="time"
                          value={schedule.time}
                          onChange={(e) => setSchedule(prev => ({ ...prev, time: e.target.value }))}
                          className="field"
                        />
                      </div>
                    </div>
                  )}

                  {schedule.type === "weekly" && (
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="schedule-dow" className="eyebrow block mb-1">Day of week</label>
                        <select
                          id="schedule-dow"
                          value={schedule.dayOfWeek}
                          onChange={(e) => setSchedule(prev => ({ ...prev, dayOfWeek: parseInt(e.target.value) }))}
                          className="field"
                        >
                          {["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].map((d, i) => (
                            <option key={d} value={i}>{d}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label htmlFor="schedule-time-w" className="eyebrow block mb-1">Time (UTC)</label>
                        <input
                          id="schedule-time-w"
                          type="time"
                          value={schedule.time}
                          onChange={(e) => setSchedule(prev => ({ ...prev, time: e.target.value }))}
                          className="field"
                        />
                      </div>
                    </div>
                  )}

                  {schedule.type === "monthly" && (
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label htmlFor="schedule-dom" className="eyebrow block mb-1">Day of month</label>
                        <select
                          id="schedule-dom"
                          value={schedule.dayOfMonth}
                          onChange={(e) => setSchedule(prev => ({ ...prev, dayOfMonth: parseInt(e.target.value) }))}
                          className="field"
                        >
                          {Array.from({ length: 28 }, (_, i) => i + 1).map((d) => (
                            <option key={d} value={d}>{d}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label htmlFor="schedule-time-m" className="eyebrow block mb-1">Time (UTC)</label>
                        <input
                          id="schedule-time-m"
                          type="time"
                          value={schedule.time}
                          onChange={(e) => setSchedule(prev => ({ ...prev, time: e.target.value }))}
                          className="field"
                        />
                      </div>
                    </div>
                  )}

                  {schedule.type === "cron" && (
                    <div className="space-y-4">
                      <div>
                        <label htmlFor="schedule-cron" className="eyebrow block mb-1">Cron expression</label>
                        <input
                          id="schedule-cron"
                          type="text"
                          value={schedule.cron}
                          onChange={(e) => setSchedule(prev => ({ ...prev, cron: e.target.value }))}
                          placeholder="0 2 * * *"
                          className="field font-mono text-sm"
                        />
                        <p className="text-xs text-lattice-dim mt-1">Standard cron format: minute hour day month weekday</p>
                      </div>
                    </div>
                  )}

                  {/* Timezone for all scheduled types */}
                  <div>
                    <label htmlFor="schedule-tz" className="eyebrow block mb-1">Timezone</label>
                    <select
                      id="schedule-tz"
                      value={schedule.timezone}
                      onChange={(e) => setSchedule(prev => ({ ...prev, timezone: e.target.value }))}
                      className="field"
                    >
                      {["UTC", "America/New_York", "America/Los_Angeles", "Europe/London", "Europe/Berlin", "Asia/Tokyo", "Asia/Singapore", "Asia/Kolkata", "Australia/Sydney"].map((tz) => (
                        <option key={tz} value={tz}>{tz}</option>
                      ))}
                    </select>
                  </div>
                </div>
              )}

              {/* Timezone for one-time (just show it) */}
              {schedule.type === "once" && (
                <div className="panel p-4 border-lattice-line fade-up">
                  <div className="eyebrow mb-2">Timezone</div>
                  <select
                    value={schedule.timezone}
                    onChange={(e) => setSchedule(prev => ({ ...prev, timezone: e.target.value }))}
                    className="field w-auto"
                  >
                    {["UTC", "America/New_York", "America/Los_Angeles", "Europe/London", "Europe/Berlin", "Asia/Tokyo", "Asia/Singapore", "Asia/Kolkata", "Australia/Sydney"].map((tz) => (
                      <option key={tz} value={tz}>{tz}</option>
                    ))}
                  </select>
                  <p className="text-xs text-lattice-dim mt-1">Scan runs immediately in this timezone.</p>
                </div>
              )}
            </div>
          )}

          {/* Step 4: Review */}
          {step === 3 && (
            <div className="fade-up" key="review">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 4 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Review &amp; Confirm</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Verify your scan configuration before starting.
                </p>
              </div>

              <div className="space-y-5">
                {/* Targets summary */}
                <div className="panel p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <span className="panel h-6 w-6 grid place-items-center text-lattice-cyan text-xs">🎯</span>
                    <span className="eyebrow">Targets</span>
                  </div>
                  <div className="font-mono text-sm bg-lattice-bg p-3 rounded max-h-40 overflow-y-auto">
                    {targets.split("\n").filter(d => d.trim()).map((d, i) => (
                      <div key={i} className="text-lattice-text">{d}</div>
                    ))}
                    {targets.split("\n").filter(d => d.trim()).length === 0 && (
                      <div className="text-lattice-dim">No targets selected</div>
                    )}
                  </div>
                  <p className="text-xs text-lattice-dim mt-2">
                    {targets.split("\n").filter(d => d.trim()).length} domain(s)
                  </p>
                </div>

                {/* Depth summary */}
                <div className="panel p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <span className="panel h-6 w-6 grid place-items-center text-lattice-cyan text-xs">🔬</span>
                    <span className="eyebrow">Scan Depth</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {DEPTH_OPTIONS.filter(opt => depthChecks[opt.key]).map(opt => (
                      <span key={opt.key} className="pill pill-accent text-xs">
                        {opt.icon} {opt.label}
                      </span>
                    ))}
                    {Object.values(depthChecks).filter(Boolean).length === 0 && (
                      <span className="text-lattice-dim text-sm">None selected</span>
                    )}
                  </div>
                </div>

                {/* Schedule summary */}
                <div className="panel p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <span className="panel h-6 w-6 grid place-items-center text-lattice-cyan text-xs">📅</span>
                    <span className="eyebrow">Schedule</span>
                  </div>
                  <p className="text-sm">{formatScheduleSummary()}</p>
                </div>

                {/* Estimate */}
                <div className="panel p-4 bg-lattice-panel2 border-lattice-cyan/30">
                  <div className="flex items-center justify-between">
                    <span className="eyebrow">Estimated duration</span>
                    <span className="tnum text-xl font-semibold text-lattice-cyan">{estimatedTime} minutes</span>
                  </div>
                  <p className="text-xs text-lattice-dim mt-1">
                    Actual time may vary based on target responsiveness and network conditions.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Error message */}
          {error && (
            <div className="mt-4 p-3 border-l border-lattice-crit/60 pl-3 bg-lattice-crit/5 rounded-r-lg">
              <p className="text-sm text-lattice-crit">{error}</p>
            </div>
          )}

          {/* Navigation */}
          <div className="mt-8 flex items-center justify-between gap-4 border-t border-lattice-line pt-6">
            <Link href="/dashboard" className="btn btn-ghost">
              Cancel
            </Link>
            <div className="flex items-center gap-3 ml-auto">
              {step > 0 && (
                <button type="button" onClick={prevStep} className="btn btn-ghost" disabled={loading}>
                  ← Back
                </button>
              )}
              {step < STEPS.length - 1 ? (
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? "Starting…" : "Next →"}
                </button>
              ) : (
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? "Starting scan…" : "Start Scan"}
                </button>
              )}
            </div>
          </div>
        </form>
      </main>
    </div>
  );
}