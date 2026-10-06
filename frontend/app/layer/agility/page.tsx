"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

const SUITES = {
  "X25519MLKEM768": { kex: "ML-KEM-768", sign: "ML-DSA-65", level: "quantum-safe" },
  "MLKEM768_MLDSA87": { kex: "ML-KEM-768", sign: "ML-DSA-87", level: "quantum-safe" },
  "HYBRID_ECDHE_P256_MLKEM768": { kex: "ECDHE-P256 + ML-KEM-768", sign: "ML-DSA-65", level: "hybrid" },
  "HYBRID_ECDSA_P256_MLDSA65": { kex: "ML-KEM-768", sign: "ECDSA-P256 + ML-DSA-65", level: "hybrid" },
};

function Stat({ label, value, tone = "text-lattice-text" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="panel p-4">
      <div className="eyebrow">{label}</div>
      <div className={`tnum mt-2 text-lg ${tone}`}>{value}</div>
    </div>
  );
}

function KV({ label, value, tone = "text-lattice-text" }: { label: string; value: any; tone?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-lattice-line py-3 last:border-b-0">
      <span className="eyebrow">{label}</span>
      <span className={`tnum break-all text-right text-sm ${tone}`}>{value}</span>
    </div>
  );
}

export default function AgilityPage() {
  const [appName, setAppName] = useState("");
  const [apps, setApps] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const [benefit, setBenefit] = useState<any>(null);

  const load = async () => {
    const { data } = await api.get("/agility/apps");
    setApps(data || []);
  };

  const register = async () => {
    if (!appName.trim()) return;
    const { data } = await api.post("/agility/register", { app_name: appName.trim() });
    setMsg(`App "${data.name}" registered — default suite ${data.current_algorithm}`);
    load();
  };

  const switchTo = async (app: any, alg: string) => {
    await api.post("/agility/update", { app_name: app.name, new_algorithm: alg });
    setMsg(`${app.name} moved to ${alg}`);
    load();
  };

  const showBenefit = async (app: any) => {
    const { data } = await api.post("/agility/benefit", { app_name: app.name, new_algorithm: app.current_algorithm });
    setBenefit({ ...data, app: app.name });
  };

  const quantumSafe = apps.filter((a) => a.algorithm_family?.level === "quantum-safe").length;
  const hybrid = apps.filter((a) => a.algorithm_family?.level === "hybrid").length;

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 06 · Agility</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice Agility</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            One control plane for crypto policy. Flip any registered app to a new approved suite instantly — no redeploy, no SDK chase.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Apps" value={String(apps.length)} />
          <Stat label="Approved suites" value={String(Object.keys(SUITES).length)} />
          <Stat label="Quantum-safe" value={String(quantumSafe)} />
          <Stat label="Hybrid" value={String(hybrid)} />
        </div>

        <div className="mt-6 space-y-4">
          {msg && <div className="panel-2 px-4 py-3 text-sm leading-6 text-lattice-muted">{msg}</div>}

          <section className="panel p-6">
            <div className="eyebrow">App registration</div>
            <h2 className="mt-1.5 text-base font-semibold">Register an application</h2>
            <div className="mt-5 flex flex-col gap-3 sm:flex-row">
              <input
                value={appName}
                onChange={(e) => setAppName(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && register()}
                placeholder="mission-critical-app"
                className="field flex-1"
              />
              <button onClick={register} className="btn btn-primary">Register app</button>
              <button onClick={load} className="btn btn-ghost">Load apps</button>
            </div>
          </section>

          {apps.map((app) => (
            <section key={app.app_id} className="panel p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="eyebrow tnum">{app.app_id} · {app.migration_stage}</div>
                  <h2 className="mt-1.5 text-base font-semibold">{app.name}</h2>
                </div>
                <button onClick={() => showBenefit(app)} className="btn btn-ghost text-xs px-3.5 py-2">
                  Migration benefit
                </button>
              </div>

              <div className="mt-4">
                <KV label="Current suite" value={app.current_algorithm} tone="text-lattice-cyan" />
                <KV label="Level" value={app.algorithm_family?.level ?? "—"} />
              </div>

              <div className="mt-5">
                <div className="eyebrow mb-2">Switch to</div>
                <div className="flex flex-wrap gap-2">
                  {Object.keys(SUITES)
                    .filter((s) => s !== app.current_algorithm)
                    .map((alg) => (
                      <button
                        key={alg}
                        onClick={() => switchTo(app, alg)}
                        className="btn btn-ghost font-mono text-xs px-3.5 py-2"
                      >
                        → {alg}
                      </button>
                    ))}
                </div>
              </div>
            </section>
          ))}

          {!apps.length && (
            <p className="text-sm text-lattice-dim">
              No apps registered. Register your first app to flip its crypto from one pane.
            </p>
          )}

          {benefit && (
            <section className="panel p-6">
              <div className="eyebrow">Migration benefit · {benefit.app}</div>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div className="panel-2 p-4">
                  <div className="tnum text-3xl text-lattice-ok">-{benefit.breach_risk_reduction_pct}%</div>
                  <div className="eyebrow mt-2">Breach risk reduction</div>
                </div>
                <div className="panel-2 p-4">
                  <div className="tnum text-3xl">{benefit.break_year}</div>
                  <div className="eyebrow mt-2">Year this crypto breaks</div>
                </div>
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
