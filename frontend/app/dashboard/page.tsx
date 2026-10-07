"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";

const riskBand = (score: number | null | undefined) => {
  if (score == null) return { label: "unscored", cls: "" };
  if (score >= 80) return { label: "critical", cls: "pill-crit" };
  if (score >= 50) return { label: "high", cls: "pill-warn" };
  if (score >= 25) return { label: "medium", cls: "pill-warn" };
  if (score > 0) return { label: "low", cls: "pill" };
  return { label: "safe", cls: "pill-ok" };
};

const statusClass = (status: string) =>
  status === "completed" ? "pill-ok"
  : status === "failed" ? "pill-crit"
  : status === "running" ? "pill-accent"
  : "pill";

const formatDate = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString(undefined, {
        month: "short", day: "numeric", year: "numeric",
        hour: "2-digit", minute: "2-digit",
      })
    : "—";

export default function DashboardPage() {
  const router = useRouter();
  const [stats, setStats] = useState<any>(null);
  const [me, setMe] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/dashboard/stats").then((r) => { setStats(r.data); return api.get("/auth/me"); })
      .then((r) => { setMe(r.data); setLoading(false); })
      .catch(() => { /* 401 interceptor redirects */ });
  }, []);

  const logout = () => { localStorage.removeItem("lattice_token"); router.push("/"); };

  const layers = [
    { name: "Lattice Proxy", desc: "Quantum-safe TLS termination", href: "/layer/proxy", value: stats?.layers?.proxies, unit: "domains" },
    { name: "Lattice SDK", desc: "ML-DSA / ML-KEM primitives", href: "/layer/sdk", value: stats?.layers?.sdk_keys, unit: "keys" },
    { name: "Lattice KMS", desc: "Quantum-safe key management", href: "/layer/keys", value: stats?.layers?.sdk_keys, unit: "keys" },
    { name: "Lattice CA", desc: "ML-DSA-65 certificates", href: "/layer/certs", value: stats?.layers?.certs_issued, unit: "issued" },
    { name: "Zero Trust", desc: "Post-quantum mTLS identity", href: "/layer/zerotrust", value: null, unit: "" },
    { name: "Agility", desc: "Central algorithm policy", href: "/layer/agility", value: stats?.layers?.agility_apps, unit: "apps" },
  ];

  const avgBand = riskBand(stats?.avg_risk_score ?? 0);

  if (loading) return (
    <div className="min-h-screen bg-lattice-bg grid place-items-center">
      <div className="eyebrow fade-up">Loading dashboard…</div>
    </div>
  );

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">▲</span>
            <span className="font-semibold tracking-tight">Lattice</span>
            <span className="eyebrow hidden sm:block">Post-quantum risk</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link href="/billing" className="text-sm text-lattice-muted hover:text-lattice-text">Billing</Link>
            <Link href="/scan" className="btn btn-primary">Start scan</Link>
            <button onClick={logout} className="btn btn-ghost">Log out</button>
          </div>
        </div>
      </nav>

      <main className="max-w-6xl mx-auto px-6 py-10">
        <header className="mb-8 fade-up">
          <div className="eyebrow mb-3">Dashboard</div>
          <h1 className="text-2xl md:text-3xl font-semibold tracking-tight">
            Welcome back, {me?.full_name?.split(" ")[0] || me?.company_name || "founder"}
          </h1>
          <p className="text-lattice-muted text-sm mt-2">
            Your estate&apos;s quantum exposure at a glance.
          </p>
        </header>

        {/* Stat row — API data only */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8 fade-up">
          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Total scans</div>
            <div className="tnum text-3xl mt-2.5">{stats?.total_scans ?? 0}</div>
            <div className="text-xs text-lattice-dim mt-2">
              <span className="tnum">{stats?.scans_last_7_days ?? 0}</span> in the last 7 days
            </div>
          </div>

          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Average risk score</div>
            <div className="flex items-baseline gap-2.5 mt-2.5">
              <span className="tnum text-3xl leading-none">{stats?.avg_risk_score ?? 0}</span>
              <span className={`pill ${avgBand.cls}`}>{avgBand.label}</span>
            </div>
            <div className="text-xs text-lattice-dim mt-2">
              across <span className="tnum">{stats?.completed_scans ?? 0}</span> completed scans
            </div>
          </div>

          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Vulnerable findings</div>
            <div className="tnum text-3xl mt-2.5">{stats?.total_findings ?? 0}</div>
            <div className="flex items-center gap-3 text-xs mt-2 text-lattice-dim">
              <span><span className="tnum text-lattice-crit">{stats?.critical_findings ?? 0}</span> critical</span>
              <span><span className="tnum text-lattice-warn">{stats?.high_findings ?? 0}</span> high</span>
            </div>
          </div>

          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Completed scans</div>
            <div className="tnum text-3xl mt-2.5">{stats?.completed_scans ?? 0}</div>
            <div className="text-xs text-lattice-dim mt-2">
              of <span className="tnum">{stats?.total_scans ?? 0}</span> total
            </div>
          </div>
        </div>

        {/* Recent scans */}
        <section className="panel shadow-panel mb-10 fade-up">
          <div className="flex items-center justify-between px-5 py-4 border-b border-lattice-line">
            <div className="eyebrow">Recent scans</div>
            <Link href="/scan" className="text-sm text-lattice-cyan hover:text-lattice-cyan/80">New scan →</Link>
          </div>

          {stats?.recent_scans?.length ? (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Domain</th>
                    <th>Status</th>
                    <th>Risk</th>
                    <th className="text-right">Started</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_scans.map((s: any) => {
                    const band = riskBand(s.risk_score);
                    return (
                      <tr
                        key={s.id}
                        className="cursor-pointer"
                        onClick={(e) => {
                          if (!(e.target as HTMLElement).closest("a")) router.push(`/results/${s.id}`);
                        }}
                      >
                        <td>
                          <Link href={`/results/${s.id}`} className="font-medium hover:text-lattice-cyan">
                            {s.domain}
                          </Link>
                        </td>
                        <td><span className={`pill ${statusClass(s.status)}`}>{s.status}</span></td>
                        <td>
                          {s.risk_score != null ? (
                            <span className="inline-flex items-center gap-2.5">
                              <span className="tnum">{s.risk_score}</span>
                              <span className={`pill ${band.cls}`}>{band.label}</span>
                            </span>
                          ) : (
                            <span className="text-lattice-dim">—</span>
                          )}
                        </td>
                        <td className="text-right tnum text-xs text-lattice-muted">{formatDate(s.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="px-5 py-14 text-center">
              <p className="text-sm text-lattice-muted">
                No scans yet — your estate&apos;s quantum exposure starts with one.
              </p>
              <Link href="/scan" className="btn btn-primary mt-5">Run your first scan</Link>
            </div>
          )}
        </section>

        {/* The Lattice Layer */}
        <section className="fade-up">
          <div className="flex items-center justify-between mb-4">
            <div className="eyebrow">The Lattice Layer</div>
            <Link href="/layer" className="text-sm text-lattice-muted hover:text-lattice-text">All layers →</Link>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {layers.map((l, i) => (
              <Link key={l.name} href={l.href} className="panel panel-hover shadow-panel block p-5">
                <div className="flex items-center justify-between">
                  <span className="eyebrow">{String(i + 1).padStart(2, "0")}</span>
                  {l.value != null && (
                    <span className="tnum text-sm">
                      {l.value}
                      <span className="text-lattice-dim text-xs ml-1">{l.unit}</span>
                    </span>
                  )}
                </div>
                <div className="font-semibold mt-3">{l.name}</div>
                <div className="text-sm text-lattice-muted mt-1">{l.desc}</div>
              </Link>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
