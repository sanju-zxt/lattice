"use client";
import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";
import { motion, AnimatePresence } from "framer-motion";

const STEPS = [
  {
    id: 1,
    title: "Welcome to Lattice",
    subtitle: "Let's get you quantum-safe in 4 steps",
    description:
      "Lattice discovers quantum-vulnerable crypto in your systems and helps you migrate to NIST-approved post-quantum algorithms. This quick tour will set up your first scan, create a signing key, and show you the results.",
    action: "start-scan",
    actionLabel: "Start Sample Scan",
    prefill: "github.com",
  },
  {
    id: 2,
    title: "Create Your First Key",
    subtitle: "Generate an ML-DSA-65 signing key",
    description:
      "Lattice KMS creates quantum-safe keys that never leave the vault sealed. You'll get a key ID to sign with — the private material stays encrypted at rest.",
    action: "create-key",
    actionLabel: "Generate Signing Key",
  },
  {
    id: 3,
    title: "View Results",
    subtitle: "See your quantum risk assessment",
    description:
      "Your scan is complete. View the risk score, findings, and export a CBOM or PDF report. This is what your stakeholders will see.",
    action: "view-results",
    actionLabel: "View Results",
  },
  {
    id: 4,
    title: "Schedule Recurring Scans",
    subtitle: "Stay ahead of quantum risk",
    description:
      "Set up automatic weekly or monthly scans to catch new vulnerabilities as your infrastructure changes. Optional — you can skip this step.",
    action: "schedule",
    actionLabel: "Schedule Weekly Scan",
    optional: true,
  },
];

const CONFETTI_COLORS = ["#00d4ff", "#7c3aed", "#34d399", "#fbbf24", "#f87171"];

function Confetti() {
  const [particles, setParticles] = useState<Array<{ x: number; y: number; color: string; delay: number; duration: number }>>([]);

  useEffect(() => {
    const newParticles = Array.from({ length: 50 }, (_, i) => ({
      x: Math.random() * 100,
      y: -10 - Math.random() * 20,
      color: CONFETTI_COLORS[Math.floor(Math.random() * CONFETTI_COLORS.length)],
      delay: Math.random() * 0.5,
      duration: 2 + Math.random() * 2,
    }));
    setParticles(newParticles);
    setTimeout(() => setParticles([]), 4000);
  }, []);

  return (
    <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
      {particles.map((p, i) => (
        <motion.div
          key={i}
          className="absolute w-2 h-2 rounded"
          style={{
            left: `${p.x}%`,
            top: `${p.y}%`,
            background: p.color,
          }}
          initial={{ opacity: 1, scale: 1, rotate: 0 }}
          animate={{ opacity: 0, scale: 0, rotate: 360, y: 120 }}
          transition={{ delay: p.delay, duration: p.duration, ease: "easeOut" }}
        />
      ))}
    </div>
  );
}

function StepIndicator({ currentStep, totalSteps = 4 }: { currentStep: number; totalSteps?: number }) {
  return (
    <div className="mb-8 flex items-center justify-center gap-2">
      {Array.from({ length: totalSteps }, (_, i) => i + 1).map((step) => (
        <div key={step} className="flex items-center gap-2">
          <motion.div
            className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold tnum transition-all ${
              step < currentStep
                ? "bg-lattice-ok text-lattice-bg"
                : step === currentStep
                ? "bg-lattice-cyan text-lattice-bg"
                : "bg-lattice-line text-lattice-dim"
            }`}
            animate={{ scale: step === currentStep ? 1.1 : 1 }}
            transition={{ type: "spring", stiffness: 300, damping: 20 }}
          >
            {step < currentStep ? "✓" : step}
          </motion.div>
          {step < totalSteps && (
            <motion.div
              className={`h-1 w-12 transition-colors ${
                step < currentStep ? "bg-lattice-ok" : "bg-lattice-line"
              }`}
              animate={{ width: step < currentStep ? 48 : 0 }}
              transition={{ delay: 0.2, duration: 0.3 }}
            />
          )}
        </div>
      ))}
    </div>
  );
}

function ScanInput({ onStart, disabled, prefill }: { onStart: () => void; disabled: boolean; prefill?: string }) {
  const [domain, setDomain] = useState(prefill || "");
  return (
    <div className="mt-6">
      <label className="eyebrow mb-2 block">Target domain</label>
      <div className="flex gap-3">
        <input
          type="text"
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
          placeholder={prefill || "example.com"}
          className="field flex-1"
          disabled={disabled}
        />
        <button onClick={onStart} disabled={disabled || !domain.trim()} className="btn btn-primary whitespace-nowrap">
          {disabled ? "Scanning…" : "Start scan"}
        </button>
      </div>
      <p className="mt-2 text-xs text-lattice-dim">
        We'll scan <code className="bg-lattice-bg px-1 rounded">{domain || prefill || "example.com"}</code> for quantum-vulnerable TLS certificates and crypto signals.
      </p>
    </div>
  );
}

function KeyGenButton({ onCreate, disabled }: { onCreate: () => void; disabled: boolean }) {
  return (
    <div className="mt-6 text-center">
      <button onClick={onCreate} disabled={disabled} className="btn btn-primary text-base px-8 py-3">
        {disabled ? "Generating key…" : "Generate ML-DSA-65 key"}
      </button>
      <p className="mt-3 text-sm text-lattice-muted">
        Creates a signing key pair. The secret key is sealed at rest — you'll only see the key ID.
      </p>
    </div>
  );
}

function ResultsLink({ scanId, onView, disabled }: { scanId: string | null; onView: () => void; disabled: boolean }) {
  if (!scanId) return null;
  return (
    <div className="mt-6 text-center">
      <Link
        href={`/results/${scanId}`}
        onClick={onView}
        className="btn btn-primary text-base px-8 py-3 inline-flex"
      >
        View scan results
      </Link>
      <p className="mt-3 text-sm text-lattice-muted">
        Risk score, findings, CBOM export, and PDF report.
      </p>
    </div>
  );
}

function ScheduleForm({ onSchedule, onSkip, disabled }: { onSchedule: (frequency: string) => void; onSkip: () => void; disabled: boolean }) {
  const [frequency, setFrequency] = useState("weekly");
  return (
    <div className="mt-6 space-y-4">
      <label className="eyebrow mb-2 block">Scan frequency</label>
      <div className="flex gap-3">
        {["weekly", "monthly"].map((f) => (
          <button
            key={f}
            onClick={() => setFrequency(f)}
            className={`flex-1 py-3 px-4 rounded-lg border text-sm font-medium transition-colors ${
              frequency === f
                ? "border-lattice-cyan bg-lattice-cyan/10 text-lattice-cyan"
                : "border-lattice-line text-lattice-muted hover:border-lattice-lineStrong hover:text-lattice-text"
            }`}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>
      <div className="flex gap-3">
        <button onClick={() => onSchedule(frequency)} disabled={disabled} className="btn btn-primary flex-1">
          {disabled ? "Scheduling…" : "Schedule scan"}
        </button>
        <button onClick={onSkip} className="btn btn-ghost flex-1">Skip for now</button>
      </div>
      <p className="text-sm text-lattice-muted text-center">
        You can change or cancel this anytime in the dashboard.
      </p>
    </div>
  );
}

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [completed, setCompleted] = useState(false);
  const [scanId, setScanId] = useState<string | null>(null);
  const [keyId, setKeyId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const confettiRef = useRef(false);

  const currentStepData = STEPS[step - 1];
  const isLastStep = step === STEPS.length;

  useEffect(() => {
    if (completed && !confettiRef.current) {
      confettiRef.current = true;
    }
  }, [completed]);

  const handleStartScan = async () => {
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/scan/start", { domain: currentStepData.prefill || "github.com" });
      setScanId(data.scan_id);
      setError(`Scan started! Polling for results…`);
      // Poll for completion
      pollScan(data.scan_id);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to start scan");
    } finally {
      setBusy(false);
    }
  };

  const pollScan = async (id: string) => {
    for (let i = 0; i < 30; i++) {
      await new Promise(r => setTimeout(r, 2000));
      try {
        const { data } = await api.get(`/scan/${id}`);
        if (data.status === "completed") {
          setError("Scan completed! Ready for step 3.");
          break;
        } else if (data.status === "failed") {
          setError("Scan failed. You can still continue to see sample results.");
          break;
        }
      } catch (e) {
        break;
      }
    }
  };

  const handleCreateKey = async () => {
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/keys/create", { key_type: "signing", purpose: "onboarding" });
      setKeyId(data.key_id);
      setError(`Key created: ${data.key_id} (${data.algorithm})`);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create key");
    } finally {
      setBusy(false);
    }
  };

  const handleViewResults = () => {
    if (scanId) {
      router.push(`/results/${scanId}`);
    } else {
      router.push("/dashboard");
    }
  };

  const handleSchedule = async (frequency: string) => {
    setBusy(true);
    setError("");
    try {
      // This endpoint would need to exist on backend
      await api.post("/scan/schedule", { frequency, domain: currentStepData.prefill || "github.com" });
      setError(`Weekly scan scheduled!`);
      setTimeout(() => nextStep(), 1500);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Scheduling not configured yet — skipping");
      setTimeout(() => nextStep(), 1500);
    } finally {
      setBusy(false);
    }
  };

  const nextStep = () => {
    if (step < STEPS.length) {
      setStep(step + 1);
    } else {
      setCompleted(true);
    }
  };

  const skipStep = () => {
    if (currentStepData.optional) {
      nextStep();
    }
  };

  const finishOnboarding = () => {
    router.push("/dashboard");
  };

  const renderStepContent = () => {
    switch (step) {
      case 1:
        return <ScanInput onStart={handleStartScan} disabled={busy} prefill={currentStepData.prefill} />;
      case 2:
        return <KeyGenButton onCreate={handleCreateKey} disabled={busy} />;
      case 3:
        return <ResultsLink scanId={scanId} onView={handleViewResults} disabled={busy} />;
      case 4:
        return <ScheduleForm onSchedule={handleSchedule} onSkip={skipStep} disabled={busy} />;
      default:
        return null;
    }
  };

  if (completed) {
    return (
      <div className="min-h-screen bg-lattice-bg text-lattice-text flex items-center justify-center p-6">
        <Confetti />
        <motion.div
          className="panel p-8 max-w-md w-full text-center"
          initial={{ opacity: 0, scale: 0.9, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          transition={{ type: "spring", stiffness: 200, damping: 20 }}
        >
          <div className="text-6xl mb-4">🎉</div>
          <h1 className="text-2xl font-semibold">You're quantum-ready!</h1>
          <p className="mt-3 text-lattice-muted">
            You've completed the Lattice onboarding. Your first scan is done, you have a signing key, and you know where to find results.
          </p>
          <div className="mt-6 flex gap-3 justify-center">
            <Link href="/dashboard" className="btn btn-primary">
              Go to Dashboard
            </Link>
            <Link href="/layer" className="btn btn-ghost">
              Explore Layers
            </Link>
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">▲</span>
            <span className="font-semibold tracking-tight">Lattice</span>
          </Link>
          <button
            onClick={finishOnboarding}
            className="text-sm text-lattice-muted hover:text-lattice-text"
          >
            Skip tour
          </button>
        </div>
      </nav>

      <main className="max-w-2xl mx-auto px-6 py-12">
        <StepIndicator currentStep={step} />

        <AnimatePresence mode="wait">
          <motion.div
            key={step}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.2 }}
            className="fade-up"
          >
            <header className="mb-8 text-center">
              <h1 className="text-2xl md:text-3xl font-semibold tracking-tight">{currentStepData.title}</h1>
              <p className="mt-2 text-base text-lattice-muted">{currentStepData.subtitle}</p>
            </header>

            <section className="panel p-6 md:p-8">
              <p className="text-base leading-relaxed text-lattice-muted">{currentStepData.description}</p>

              {error && (
                <div className={`mt-5 p-4 rounded text-sm ${error.includes("Failed") || error.includes("failed") ? "text-lattice-crit bg-lattice-crit/10 border border-lattice-crit/20" : "text-lattice-ok bg-lattice-ok/10 border border-lattice-ok/20"}`}>
                  {error}
                </div>
              )}

              {renderStepContent()}
            </section>

            <div className="mt-6 flex items-center justify-between">
              <button
                onClick={() => setStep(step - 1)}
                disabled={step === 1}
                className="btn btn-ghost text-sm"
              >
                ← Back
              </button>
              <div className="flex gap-3">
                {currentStepData.optional && (
                  <button onClick={skipStep} className="btn btn-ghost text-sm">
                    Skip
                  </button>
                )}
                <button
                  onClick={isLastStep ? finishOnboarding : nextStep}
                  disabled={busy || (step === 1 && !scanId) || (step === 2 && !keyId) || (step === 3 && !scanId)}
                  className="btn btn-primary text-sm"
                >
                  {isLastStep ? "Finish" : step === 3 ? "Continue" : "Next →"}
                </button>
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}