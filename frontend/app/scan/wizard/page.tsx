"use client";
import { useState, useEffect, Fragment, Suspense } from "react";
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

function WizardContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [step, setStep] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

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

  useEffect(() => {
    api.get("/domains/mine").then((r) => {
      PRESET_DOMAINS[0].domains = r.data.domains || [];
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedPreset !== "custom") {
      const preset = PRESET_DOMAINS.find(p => p.name.toLowerCase().replace(/\s+/g, "") === selectedPreset);
      if (preset) {
        setTargets(preset.domains.join("\n"));
      }
    }
  }, [selectedPreset]);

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
      default: return "Unknown schedule";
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
              <Fragment key={s.key}>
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
              </Fragment>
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

              <div className="mb-4">
                <label className="block text-sm font-medium mb-2">Preset</label>
                <select
                  value={selectedPreset}
                  onChange={(e) => setSelectedPreset(e.target.value)}
                  className="field w-full"
                >
                  <option value="custom">Custom domains</option>
                  {PRESET_DOMAINS.map((p) => (
                    <option key={p.name} value={p.name.toLowerCase().replace(/\s+/g, "")}>
                      {p.name} ({p.domains.length} domains)
                    </option>
                  ))}
                </select>
              </div>

              <textarea
                value={targets}
                onChange={(e) => setTargets(e.target.value)}
                rows={6}
                className="field w-full font-mono text-sm"
                placeholder="example.com
*.example.com
api.example.com"
              />
              <p className="mt-2 text-xs text-lattice-dim">
                {targets.split("\n").filter(d => d.trim()).length} domain(s) will be scanned
              </p>
            </div>
          )}

          {/* Step 2: Depth */}
          {step === 1 && (
            <div className="fade-up" key="depth">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 2 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Scan Depth</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Choose what to analyze. More checks = longer scan time.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {DEPTH_OPTIONS.map((opt) => (
                  <label
                    key={opt.key}
                    className={`relative p-4 border-2 rounded-lg cursor-pointer transition-colors ${
                      depthChecks[opt.key]
                        ? "border-lattice-cyan bg-lattice-cyan/5"
                        : "border-lattice-line hover:border-lattice-dim"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={depthChecks[opt.key]}
                      onChange={(e) => setDepthChecks({ ...depthChecks, [opt.key]: e.target.checked })}
                      className="sr-only"
                    />
                    <div className="flex items-start gap-3">
                      <span className="text-3xl">{opt.icon}</span>
                      <div>
                        <div className="font-semibold">{opt.label}</div>
                        <div className="text-sm text-lattice-muted mt-1">{opt.description}</div>
                      </div>
                    </div>
                    {depthChecks[opt.key] && (
                      <span className="absolute -top-2 -right-2 w-5 h-5 rounded-full bg-lattice-cyan text-lattice-bg text-xs font-bold grid place-items-center">✓</span>
                    )}
                  </label>
                ))}
              </div>
              <p className="mt-4 text-sm text-lattice-muted">
                Estimated scan time: <span className="tnum font-semibold">{estimatedTime} min</span>
              </p>
            </div>
          )}

          {/* Step 3: Schedule */}
          {step === 2 && (
            <div className="fade-up" key="schedule">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 3 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Schedule</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Choose when to run. One-time runs immediately.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 mb-6">
                {SCHEDULE_OPTIONS.map((opt) => (
                  <label
                    key={opt.key}
                    className={`relative p-4 border-2 rounded-lg cursor-pointer transition-colors ${
                      schedule.type === opt.key
                        ? "border-lattice-cyan bg-lattice-cyan/5"
                        : "border-lattice-line hover:border-lattice-dim"
                    }`}
                  >
                    <input
                      type="radio"
                      name="schedule"
                      checked={schedule.type === opt.key}
                      onChange={() => setSchedule({ ...schedule, type: opt.key as "once" | "daily" | "weekly" | "monthly" | "cron" })}
                      className="sr-only"
                    />
                    <div className="flex items-start gap-3">
                      <span className="text-3xl">{opt.icon}</span>
                      <div>
                        <div className="font-semibold">{opt.label}</div>
                        <div className="text-sm text-lattice-muted mt-1">{opt.description}</div>
                      </div>
                    </div>
                  </label>
                ))}
              </div>

              {schedule.type !== "once" && (
                <div className="space-y-4 p-4 border border-lattice-line rounded-lg bg-lattice-bg/50">
                  <div className="eyebrow">Schedule Details</div>
                  {schedule.type === "daily" && (
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div>
                        <label className="block text-sm font-medium mb-1">Time (UTC)</label>
                        <input type="time" value={schedule.time} onChange={(e) => setSchedule({ ...schedule, time: e.target.value })} className="field w-full" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Timezone</label>
                        <select value={schedule.timezone} onChange={(e) => setSchedule({ ...schedule, timezone: e.target.value })} className="field w-full">
                          <option value="UTC">UTC</option>
                          <option value="America/New_York">America/New_York</option>
                          <option value="Europe/London">Europe/London</option>
                          <option value="Asia/Tokyo">Asia/Tokyo</option>
                        </select>
                      </div>
                    </div>
                  )}
                  {schedule.type === "weekly" && (
                    <div className="grid gap-3 sm:grid-cols-4">
                      <div>
                        <label className="block text-sm font-medium mb-1">Day</label>
                        <select value={schedule.dayOfWeek} onChange={(e) => setSchedule({ ...schedule, dayOfWeek: parseInt(e.target.value) })} className="field w-full">
                          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d, i) => (
                            <option key={d} value={i}>{d}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Time (UTC)</label>
                        <input type="time" value={schedule.time} onChange={(e) => setSchedule({ ...schedule, time: e.target.value })} className="field w-full" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Timezone</label>
                        <select value={schedule.timezone} onChange={(e) => setSchedule({ ...schedule, timezone: e.target.value })} className="field w-full">
                          <option value="UTC">UTC</option>
                          <option value="America/New_York">America/New_York</option>
                          <option value="Europe/London">Europe/London</option>
                          <option value="Asia/Tokyo">Asia/Tokyo</option>
                        </select>
                      </div>
                    </div>
                  )}
                  {schedule.type === "monthly" && (
                    <div className="grid gap-3 sm:grid-cols-4">
                      <div>
                        <label className="block text-sm font-medium mb-1">Day of Month</label>
                        <input type="number" min={1} max={28} value={schedule.dayOfMonth} onChange={(e) => setSchedule({ ...schedule, dayOfMonth: parseInt(e.target.value) })} className="field w-full" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Time (UTC)</label>
                        <input type="time" value={schedule.time} onChange={(e) => setSchedule({ ...schedule, time: e.target.value })} className="field w-full" />
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Timezone</label>
                        <select value={schedule.timezone} onChange={(e) => setSchedule({ ...schedule, timezone: e.target.value })} className="field w-full">
                          <option value="UTC">UTC</option>
                          <option value="America/New_York">America/New_York</option>
                          <option value="Europe/London">Europe/London</option>
                          <option value="Asia/Tokyo">Asia/Tokyo</option>
                        </select>
                      </div>
                    </div>
                  )}
                  {schedule.type === "cron" && (
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label className="block text-sm font-medium mb-1">Cron Expression</label>
                        <input type="text" value={schedule.cron} onChange={(e) => setSchedule({ ...schedule, cron: e.target.value })} className="field w-full font-mono text-sm" placeholder="0 2 * * *" />
                        <p className="text-xs text-lattice-dim mt-1">Standard cron format (min hour day month weekday)</p>
                      </div>
                      <div>
                        <label className="block text-sm font-medium mb-1">Timezone</label>
                        <select value={schedule.timezone} onChange={(e) => setSchedule({ ...schedule, timezone: e.target.value })} className="field w-full">
                          <option value="UTC">UTC</option>
                          <option value="America/New_York">America/New_York</option>
                          <option value="Europe/London">Europe/London</option>
                          <option value="Asia/Tokyo">Asia/Tokyo</option>
                        </select>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Step 4: Review */}
          {step === 3 && (
            <div className="fade-up" key="review">
              <div className="mb-6">
                <div className="eyebrow mb-2">Step 4 of 4</div>
                <h1 className="text-2xl font-semibold tracking-tight">Review &amp; Start</h1>
                <p className="text-lattice-muted text-sm mt-2">
                  Confirm your settings before starting the scan.
                </p>
              </div>

              <div className="space-y-6">
                <div className="panel p-5">
                  <div className="eyebrow">Targets</div>
                  <pre className="mt-3 font-mono text-sm bg-lattice-bg p-3 rounded">{targets || "—"}</pre>
                </div>

                <div className="panel p-5">
                  <div className="eyebrow">Depth</div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {Object.entries(depthChecks).filter(([, v]) => v).map(([k]) => (
                      <span key={k} className="pill bg-lattice-cyan/15 text-lattice-cyan">
                        {DEPTH_OPTIONS.find(d => d.key === k)?.label}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="panel p-5">
                  <div className="eyebrow">Schedule</div>
                  <div className="mt-3 text-sm">
                    {schedule.type === "once" ? "Run once immediately" : formatScheduleSummary()}
                  </div>
                </div>

                <div className="panel p-5 bg-lattice-cyan/5 border-lattice-cyan/20">
                  <div className="eyebrow text-lattice-cyan">Estimated Time</div>
                  <div className="mt-3 text-2xl font-semibold text-lattice-cyan tnum">{estimatedTime} min</div>
                  <div className="text-xs text-lattice-dim mt-1">Approximate — actual time varies by target responsiveness</div>
                </div>
              </div>
            </div>
          )}

          {/* Navigation */}
          <div className="mt-8 flex items-center justify-between pt-6 border-t border-lattice-line">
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
        </form>

        {error && (
          <div className="mt-4 p-4 bg-lattice-crit/10 border border-lattice-crit/30 rounded-lg text-lattice-crit text-sm">
            {error}
          </div>
        )}
      </main>
    </div>
  );
}

export default function ScanWizardPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-lattice-bg grid place-items-center"><div className="eyebrow">Loading…</div></div>}>
      <WizardContent />
    </Suspense>
  );
}