"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

const SCOPE_OPTIONS = ["network", "code", "certs", "all"];

const PROGRESS_STEPS = [
  { key: "network", label: "Network / TLS" },
  { key: "cert", label: "Certificates" },
  { key: "code", label: "Source Code" },
  { key: "container", label: "Containers" },
];

const scopeLabel = (type: string) =>
  type === "certs" ? "Certificates" : type === "all" ? "Full scan" : type;

export default function ScanPage() {
  const [domain, setDomain] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [scanType, setScanType] = useState("network");
  const [scanning, setScanning] = useState(false);
  const [scanId, setScanId] = useState(null);
  const [progress, setProgress] = useState({ network: 0, code: 0, cert: 0, container: 0 });
  const [error, setError] = useState("");

  const startScan = async (e: any) => {
    e.preventDefault();
    if (!domain && !githubUrl) { setError("Enter a domain or GitHub URL"); return; }
    setError(""); setScanning(true);

    try {
      const { data } = await api.post("/scan/start", {
        domain, github_url: githubUrl || null,
        scan_network: scanType === "network" || scanType === "all",
        scan_code: scanType === "code" || scanType === "all",
        scan_certs: scanType === "certs" || scanType === "all",
        scan_containers: scanType === "containers" || scanType === "all",
      });
      setScanId(data.scan_id);

      // Poll progress
      const poll = setInterval(async () => {
        try {
          const { data: status } = await api.get(`/scan/${data.scan_id}`);
          setProgress({
            network: status.network_progress || 0,
            code: status.code_progress || 0,
            cert: status.cert_progress || 0,
            container: status.container_progress || 0,
          });
          if (status.status === "completed") {
            clearInterval(poll);
            window.location.href = `/results/${data.scan_id}`;
          }
          if (status.status === "failed") {
            clearInterval(poll);
            setError("Scan failed. Please try again.");
            setScanning(false);
          }
        } catch {}
      }, 2000);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to start scan");
      setScanning(false);
    }
  };

  const overallProgress = Math.round((progress.network + progress.code + progress.cert + progress.container) / 4);

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="max-w-2xl mx-auto px-6 py-12">
        <Link href="/dashboard" className="text-sm text-lattice-muted hover:text-lattice-text">
          ← Back to dashboard
        </Link>

        <header className="mt-6 mb-8 fade-up">
          <div className="eyebrow mb-3">New scan</div>
          <h1 className="text-2xl md:text-3xl font-semibold tracking-tight">
            Start a quantum security scan
          </h1>
          <p className="text-lattice-muted text-sm mt-2 leading-relaxed">
            Lattice enumerates the cryptography actually present in your target, then
            assesses each primitive against Shor&apos;s and Grover&apos;s algorithms.
          </p>
        </header>

        {!scanning ? (
          <form onSubmit={startScan} className="panel shadow-panel p-6 fade-up">
            <div className="space-y-6">
              <div>
                <label htmlFor="scan-domain" className="eyebrow block mb-2">01 — Domain</label>
                <input
                  id="scan-domain"
                  type="text"
                  value={domain}
                  onChange={(e) => setDomain(e.target.value)}
                  placeholder="example.com"
                  className="field"
                />
              </div>

              <div>
                <label htmlFor="scan-repo" className="eyebrow block mb-2">02 — Repository (optional)</label>
                <input
                  id="scan-repo"
                  type="text"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  placeholder="https://github.com/org/repo"
                  className="field"
                />
              </div>

              <div>
                <div className="eyebrow mb-2">03 — Scope</div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                  {SCOPE_OPTIONS.map((type) => (
                    <button
                      key={type}
                      type="button"
                      onClick={() => setScanType(type)}
                      aria-pressed={scanType === type}
                      className={`px-3 py-2.5 rounded-lg border text-sm capitalize transition text-left ${
                        scanType === type
                          ? "border-lattice-cyan/60 bg-lattice-cyan/[0.07] text-lattice-cyan font-medium"
                          : "border-lattice-line bg-lattice-panel2 text-lattice-muted hover:border-white/20 hover:text-lattice-text"
                      }`}
                    >
                      {scopeLabel(type)}
                    </button>
                  ))}
                </div>
              </div>

              {error && (
                <p className="border-l border-lattice-crit/60 pl-3 text-sm text-lattice-crit">{error}</p>
              )}

              <button type="submit" className="btn btn-primary w-full">Start scan</button>
            </div>
          </form>
        ) : (
          <div className="fade-up">
            <div className="panel shadow-panel p-6">
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <div className="eyebrow mb-1.5">Scanning</div>
                  <div className="font-medium truncate">{domain || githubUrl || "target"}</div>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className="pill pill-accent">in progress</span>
                  <span className="tnum text-xl leading-none">{overallProgress}%</span>
                </div>
              </div>

              <div className="mt-5 h-1.5 rounded-full bg-lattice-bg overflow-hidden">
                <div
                  className="h-full bg-lattice-cyan transition-all duration-500"
                  style={{ width: `${overallProgress}%` }}
                />
              </div>

              <div className="mt-6 border-t border-lattice-line pt-5 space-y-4">
                {PROGRESS_STEPS.map((step, i) => {
                  const value = progress[step.key as keyof typeof progress] ?? 0;
                  const done = value >= 100;
                  return (
                    <div key={step.key}>
                      <div className="flex items-center justify-between mb-1.5 gap-4">
                        <span className="eyebrow">
                          {String(i + 1).padStart(2, "0")} — {step.label}
                        </span>
                        <span className={`tnum text-xs ${done ? "text-lattice-ok" : "text-lattice-muted"}`}>
                          {value}%
                        </span>
                      </div>
                      <div className="h-1 rounded-full bg-lattice-bg overflow-hidden">
                        <div
                          className={`h-full transition-all duration-500 ${done ? "bg-lattice-ok" : "bg-lattice-cyan"}`}
                          style={{ width: `${value}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <p className="text-xs text-lattice-dim text-center mt-4">
              You&apos;ll be redirected to the results when the scan completes.
            </p>
          </div>
        )}

        {/* Link to wizard */}
        <div className="mt-8 text-center fade-up">
          <Link href="/scan/wizard" className="btn btn-ghost">
            Advanced: Multi-target, scheduled, or custom depth → Scan Wizard
          </Link>
        </div>
      </div>
    </div>
  );
}
