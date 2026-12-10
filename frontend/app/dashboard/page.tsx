"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer,
} from "recharts";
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

const formatShortDate = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString(undefined, {
        month: "short", day: "numeric", year: "2-digit",
      })
    : "—";

export default function DashboardPage() {
  const router = useRouter();
  const [stats, setStats] = useState<any>(null);
  const [me, setMe] = useState<any>(null);
  const [riskTrend, setRiskTrend] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"recent" | "all">("recent");

  useEffect(() => {
    api.get("/dashboard/stats").then((r) => { setStats(r.data); return api.get("/auth/me"); })
      .then((r) => { setMe(r.data); setLoading(false); })
      .catch(() => { /* 401 interceptor redirects */ });
  }, []);

  useEffect(() => {
    api.get("/dashboard/risk-trend?days=30").then((r) => setRiskTrend(r.data.trend || [])).catch(() => {});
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
  const quantumVulnCount = stats?.quantum_vulnerable_findings ?? 0;
  const certsFound = stats?.certs_found ?? 0;

  if (loading) return (
    <div className="min-h-screen bg-lattice-bg grid place-items-center">
      <div className="eyebrow fade-up">Loading dashboard…</div>
    </div>
  );

  // Derive scans list based on active tab
  const scans = activeTab === "recent" ? (stats?.recent_scans || []) : (stats?.all_scans || []);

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
            <Link href="/settings" className="text-sm text-lattice-muted hover:text-lattice-text">Settings</Link>
            <Link href="/scan/wizard" className="btn btn-primary">New Scan</Link>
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
            <div className="eyebrow">Certificates found</div>
            <div className="tnum text-3xl mt-2.5">{certsFound}</div>
            <div className="text-xs text-lattice-dim mt-2">
              <span className="tnum">{stats?.valid_certs ?? 0}</span> valid, <span className="tnum">{stats?.expiring_certs ?? 0}</span> expiring ≤ 30d
            </div>
          </div>

          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Quantum-vulnerable</div>
            <div className="tnum text-3xl mt-2.5 text-lattice-warn">{quantumVulnCount}</div>
            <div className="text-xs text-lattice-dim mt-2">
              <span className="tnum">{stats?.critical_quantum_findings ?? 0}</span> critical, <span className="tnum">{stats?.high_quantum_findings ?? 0}</span> high
            </div>
          </div>
        </div>

        {/* Risk Trend Chart + Quick Actions */}
        <div className="grid lg:grid-cols-3 gap-6 mb-8 fade-up">
          {/* Risk Trend - 2/3 width */}
          <section className="lg:col-span-2 panel shadow-panel">
            <div className="flex items-center justify-between px-5 py-4 border-b border-lattice-line">
              <div className="eyebrow">Risk trend (30 days)</div>
              <span className="text-xs text-lattice-dim">
                Avg: <span className="tnum">{stats?.avg_risk_score ?? 0}</span>
              </span>
            </div>
            <div className="p-5 h-[320px]">
              {riskTrend.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={riskTrend} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
                    <defs>
                      <linearGradient id="riskGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#00D4FF" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#00D4FF" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid horizontal={true} vertical={false} stroke="rgba(255,255,255,0.05)" />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#5C6680", fontSize: 10, fontFamily: "monospace" }}
                      axisLine={{ stroke: "rgba(255,255,255,0.07)" }}
                      tickLine={false}
                      tickFormatter={(v) => new Date(v).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                    />
                    <YAxis
                      type="number"
                      domain={[0, "dataMax + 10"]}
                      allowDecimals={false}
                      tick={{ fill: "#5C6680", fontSize: 10, fontFamily: "monospace" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      cursor={{ fill: "rgba(255,255,255,0.03)" }}
                      contentStyle={{
                        background: "#0E1428",
                        border: "1px solid rgba(255,255,255,0.12)",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      labelStyle={{ color: "#8B96AD" }}
                      itemStyle={{ color: "#E7ECF5" }}
                      formatter={(value: number) => [`${value}`, "Risk Score"]}
                    />
                    <Area
                      type="monotone"
                      dataKey="avg_risk"
                      fill="url(#riskGradient)"
                      stroke="#00D4FF"
                      strokeWidth={1.5}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-lattice-muted">
                  <p className="text-sm">No trend data yet — run a scan to start tracking</p>
                </div>
              )}
            </div>
          </section>

          {/* Quick Actions */}
          <section className="panel shadow-panel">
            <div className="px-5 py-4 border-b border-lattice-line">
              <div className="eyebrow">Quick actions</div>
            </div>
            <div className="p-5 space-y-3">
              <Link href="/scan/wizard" className="btn btn-primary w-full justify-start gap-3">
                <span className="panel h-6 w-6 grid place-items-center text-lattice-cyan text-xs">+</span>
                <span>New Scan</span>
              </Link>
              <Link href="/scan/wizard?mode=schedule" className="btn btn-ghost w-full justify-start gap-3">
                <span className="panel h-6 w-6 grid place-items-center text-lattice-muted text-xs">⟳</span>
                <span>Schedule Scan</span>
              </Link>
              <Link href="/scans" className="btn btn-ghost w-full justify-start gap-3">
                <span className="panel h-6 w-6 grid place-items-center text-lattice-muted text-xs">📋</span>
                <span>View All Scans</span>
              </Link>
              <Link href="/layer/proxy" className="btn btn-ghost w-full justify-start gap-3">
                <span className="panel h-6 w-6 grid place-items-center text-lattice-muted text-xs">🔐</span>
                <span>Configure Proxy</span>
              </Link>
              <Link href="/layer/certs" className="btn btn-ghost w-full justify-start gap-3">
                <span className="panel h-6 w-6 grid place-items-center text-lattice-muted text-xs">📜</span>
                <span>Manage Certificates</span>
              </Link>
            </div>
          </section>
        </div>

        {/* Recent scans */}
        <section className="panel shadow-panel mb-10 fade-up">
          <div className="flex items-center justify-between px-5 py-4 border-b border-lattice-line">
            <div className="flex items-center gap-4">
              <div className="eyebrow">Recent scans</div>
              <div className="flex gap-2" role="tablist">
                <button
                  role="tab"
                  aria-selected={activeTab === "recent"}
                  onClick={() => setActiveTab("recent")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                    activeTab === "recent"
                      ? "bg-lattice-cyan/15 text-lattice-cyan border border-lattice-cyan/30"
                      : "text-lattice-muted hover:text-lattice-text"
                  }`}
                >
                  Recent
                </button>
                <button
                  role="tab"
                  aria-selected={activeTab === "all"}
                  onClick={() => setActiveTab("all")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                    activeTab === "all"
                      ? "bg-lattice-cyan/15 text-lattice-cyan border border-lattice-cyan/30"
                      : "text-lattice-muted hover:text-lattice-text"
                  }`}
                >
                  All scans
                </button>
              </div>
            </div>
            <Link href="/scans" className="text-sm text-lattice-cyan hover:text-lattice-cyan/80">View all →</Link>
          </div>

          {scans?.length ? (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Domain</th>
                    <th>Risk</th>
                    <th>Status</th>
                    <th>Findings</th>
                    <th className="text-right">Date</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {scans.map((s: any) => {
                    const band = riskBand(s.risk_score);
                    const isQuantumVuln = s.quantum_vulnerable_findings > 0;
                    return (
                      <tr
                        key={s.id}
                        className="cursor-pointer"
                        onClick={(e) => {
                          if (!(e.target as HTMLElement).closest("a") && !(e.target as HTMLElement).closest("button")) {
                            router.push(`/results/${s.id}`);
                          }
                        }}
                      >
                        <td>
                          <Link href={`/results/${s.id}`} className="font-medium hover:text-lattice-cyan">
                            {s.domain}
                          </Link>
                        </td>
                        <td>
                          {s.risk_score != null ? (
                            <span className="inline-flex items-center gap-2.5">
                              <span className="tnum">{s.risk_score}</span>
                              <span className={`pill ${band.cls}`}>{band.label}</span>
                              {isQuantumVuln && (
                                <span className="pill pill-warn text-xs">
                                  <span className="tnum">{s.quantum_vulnerable_findings}</span> quantum
                                </span>
                              )}
                            </span>
                          ) : (
                            <span className="text-lattice-dim">—</span>
                          )}
                        </td>
                        <td><span className={`pill ${statusClass(s.status)}`}>{s.status}</span></td>
                        <td className="tnum">{s.findings_count ?? 0}</td>
                        <td className="text-right tnum text-xs text-lattice-muted">{formatShortDate(s.created_at)}</td>
                        <td className="text-right">
                          <div className="flex items-center justify-end gap-2">
                            <Link
                              href={`/results/${s.id}`}
                              className="text-sm text-lattice-muted hover:text-lattice-cyan"
                              onClick={(e) => e.stopPropagation()}
                            >
                              View
                            </Link>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                if (!confirm(`Delete scan for ${s.domain}?`)) return;
                                const sid = s.scan_id || s.id;
                                api.delete(`/scan/${sid}`).then(() => {
                                  setStats((prev: any) => ({
                                    ...prev,
                                    recent_scans: (prev?.recent_scans || []).filter((x: any) => (x.scan_id || x.id) !== sid),
                                    all_scans: (prev?.all_scans || []).filter((x: any) => (x.scan_id || x.id) !== sid),
                                  }));
                                }).catch(() => alert("Delete failed."));
                              }}
                              className="text-sm text-lattice-crit hover:text-lattice-crit/80"
                            >
                              Delete
                            </button>
                          </div>
                        </td>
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
              <Link href="/scan/wizard" className="btn btn-primary mt-5">Run your first scan</Link>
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