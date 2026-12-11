"use client";
import { Fragment, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer,
} from "recharts";

function elapsedSince(iso?: string | null) {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "";
  const sec = Math.max(0, Math.floor((Date.now() - t) / 1000));
  if (sec < 60) return `${sec}s elapsed`;
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  if (m < 60) return `${m}m ${s}s elapsed`;
  const h = Math.floor(m / 60);
  return `${h}h ${m % 60}m elapsed`;
}

const riskBand = (score: number) => {
  if (score >= 80) return { label: "critical", cls: "pill-crit" };
  if (score >= 50) return { label: "high", cls: "pill-warn" };
  if (score >= 25) return { label: "medium", cls: "pill-warn" };
  if (score > 0) return { label: "low", cls: "pill" };
  return { label: "safe", cls: "pill-ok" };
};

const severityClass = (level: string) =>
  level === "critical" ? "pill-crit"
  : level === "high" ? "pill-warn"
  : level === "medium" ? "pill-warn"
  : level === "safe" ? "pill-ok"
  : "pill";

const statusClass = (status: string) =>
  status === "completed" ? "pill-ok"
  : status === "failed" ? "pill-crit"
  : "pill-accent";

export default function ResultsPage() {
  const params = useParams();
  const scanId = params?.scanId;
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [nowTick, setNowTick] = useState(0);

  useEffect(() => {
    if (scanId) {
      api.get(`/results/${scanId}`).then((r) => { setData(r.data); setLoading(false); }).catch(() => setLoading(false));
    }
  }, [scanId]);

  const downloadCBOM = async () => {
    const { data: cbom } = await api.get(`/results/${scanId}/cbom`);
    const blob = new Blob([JSON.stringify(cbom, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `cbom-${scanId}.json`; a.click();
  };

  const downloadPDF = async () => {
    try {
      const res = await api.get(`/reports/${scanId}/pdf`, { responseType: "blob" });
      const ct = String(res.headers?.["content-type"] || "");
      if (ct.includes("application/json")) {
        const text = await (res.data as Blob).text();
        let msg = "PDF download failed.";
        try { msg = JSON.parse(text).detail || msg; } catch {}
        alert(msg);
        return;
      }
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `lattice-report-${scanId}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      const b = e?.response?.data;
      if (b instanceof Blob) {
        try {
          const text = await b.text();
          const j = JSON.parse(text);
          alert(j.detail || "PDF download failed.");
        } catch {
          alert("PDF download failed.");
        }
      } else {
        alert(e?.response?.data?.detail || e?.message || "PDF download failed.");
      }
    }
  };

  if (loading) return (
    <div className="min-h-screen bg-lattice-bg grid place-items-center">
      <div className="eyebrow fade-up">Loading results…</div>
    </div>
  );
  if (!data) return (
    <div className="min-h-screen bg-lattice-bg grid place-items-center px-6">
      <div className="text-center fade-up">
        <span className="pill pill-crit">failed to load</span>
        <p className="text-sm text-lattice-muted mt-4 mb-6">
          This scan could not be loaded. It may belong to another account.
        </p>
        <Link href="/dashboard" className="btn btn-ghost">Back to dashboard</Link>
      </div>
    </div>
  );

  const band = riskBand(data.risk_score || 0);
  const findings: any[] = data.findings || [];
  const flagged = findings.filter((f) => f.quantum_vulnerable);

  const severityRows = [
    { label: "critical", count: data.critical_count || 0, cls: "pill-crit" },
    { label: "high", count: data.high_count || 0, cls: "pill-warn" },
    { label: "medium", count: data.medium_count || 0, cls: "pill-warn" },
    { label: "low", count: data.low_count || 0, cls: "pill" },
    { label: "safe", count: data.safe_count || 0, cls: "pill-ok" },
  ];
  const totalFindings = findings.length;
  const knownTotal = severityRows.reduce((n, r) => n + r.count, 0);
  const unassessed = Math.max(0, totalFindings - knownTotal);
  const pct = (n: number) => (totalFindings ? Math.round((n / totalFindings) * 100) : 0);

  const findingsByType = findings.reduce((acc: any, f: any) => {
    acc[f.algorithm] = (acc[f.algorithm] || 0) + 1; return acc;
  }, {});
  const barData = Object.entries(findingsByType || {}).map(([name, count]) => ({ name, count })).slice(0, 8);

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="max-w-6xl mx-auto px-6 pb-16">
        <Link href="/dashboard" className="inline-block pt-8 text-sm text-lattice-muted hover:text-lattice-text">
          ← Back to dashboard
        </Link>

        {/* Header */}
        <div className="mt-6 mb-2 flex flex-wrap items-end justify-between gap-4 fade-up">
          <div className="min-w-0">
            <div className="eyebrow mb-2.5">Scan results</div>
            <h1 className="text-2xl md:text-3xl font-semibold tracking-tight break-all">{data.domain}</h1>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-3 text-xs text-lattice-muted">
              <span>
                {data.status === "completed" ? "Completed " : data.status === "running" || data.status === "pending" ? "Started " : "Updated "}
                <span className="tnum">
                  {data.completed_at ? new Date(data.completed_at).toLocaleString() : data.created_at ? new Date(data.created_at).toLocaleString() : "—"}
                </span>
              </span>
              {(data.status === "running" || data.status === "pending") && (
                <span className="text-lattice-cyan font-mono">⏱ Elapsed {elapsedSince(data.started_at || data.created_at)} — scanning in progress</span>
              )}
              <span className="text-lattice-dim">·</span>
              <span className="tnum text-lattice-dim">{data.scan_id}</span>
            </div>
            {(data.status === "running" || data.status === "pending") && (
              <div className="mt-4 grid gap-2 sm:grid-cols-2 max-w-xl">
                {[["Network/TLS", data.network_progress], ["Certificates", data.cert_progress], ["Code", data.code_progress], ["Containers", data.container_progress]].map(([label, v]) => (
                  <div key={String(label)} className="text-xs">
                    <div className="flex justify-between text-lattice-muted mb-1"><span>{label}</span><span className="tnum">{Number(v||0)}%</span></div>
                    <div className="h-1.5 rounded bg-lattice-line overflow-hidden"><div className="h-full bg-lattice-cyan transition-all" style={{width: `${Math.min(100, Number(v||0))}%`}} /></div>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={downloadCBOM} className="btn btn-ghost">Download CBOM</button>
            <button onClick={downloadPDF} className="btn btn-ghost">Download PDF</button>
          </div>
        </div>

        {/* Sticky summary bar */}
        <div className="sticky top-0 z-30 bg-lattice-bg py-3">
          <div className="panel shadow-lift flex flex-wrap items-center gap-x-5 gap-y-3 px-5 py-3.5">
            <div className="flex items-baseline gap-3">
              <span className="eyebrow">Risk</span>
              <span className="tnum text-3xl leading-none">{data.risk_score}</span>
              <span className={`pill ${band.cls}`}>{band.label}</span>
            </div>
            <span className="hidden sm:block h-6 w-px bg-lattice-line" />
            <span className={`pill ${statusClass(data.status)}`}>{data.status}</span>
            <span className={`pill ${flagged.length ? "pill-warn" : "pill-ok"}`}>
              <span className="tnum">{flagged.length}</span> quantum-vulnerable
            </span>
          </div>
        </div>

        {/* Severity + distribution */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-1 mb-4">
          <section className="panel shadow-panel p-5 fade-up">
            <div className="eyebrow mb-4">Findings by severity</div>
            <ul className="space-y-3.5">
              {severityRows.map((row) => (
                <li key={row.label} className="flex items-center justify-between gap-3">
                  <span className={`pill ${row.cls}`}>{row.label}</span>
                  <span className="flex items-baseline gap-3">
                    <span className="tnum text-lg leading-none">{row.count}</span>
                    <span className="tnum text-xs text-lattice-dim w-9 text-right">{pct(row.count)}%</span>
                  </span>
                </li>
              ))}
              {unassessed > 0 && (
                <li className="flex items-center justify-between gap-3">
                  <span className="pill">unassessed</span>
                  <span className="flex items-baseline gap-3">
                    <span className="tnum text-lg leading-none">{unassessed}</span>
                    <span className="tnum text-xs text-lattice-dim w-9 text-right">{pct(unassessed)}%</span>
                  </span>
                </li>
              )}
            </ul>
          </section>

          <section className="panel shadow-panel p-5 fade-up">
            <div className="eyebrow mb-4">Findings by algorithm</div>
            {barData.length ? (
              <div className="h-[236px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barData} layout="vertical" margin={{ top: 0, right: 12, bottom: 0, left: 0 }}>
                    <CartesianGrid horizontal={false} stroke="rgba(255,255,255,0.05)" />
                    <XAxis
                      type="number"
                      allowDecimals={false}
                      tick={{ fill: "#5C6680", fontSize: 10, fontFamily: "monospace" }}
                      axisLine={{ stroke: "rgba(255,255,255,0.07)" }}
                      tickLine={false}
                    />
                    <YAxis
                      type="category"
                      dataKey="name"
                      tick={{ fill: "#8B96AD", fontSize: 10, fontFamily: "monospace" }}
                      width={132}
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
                    />
                    <Bar dataKey="count" fill="#00D4FF" radius={[0, 3, 3, 0]} barSize={14} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-sm text-lattice-muted py-10 text-center">No findings to chart.</p>
            )}
          </section>
        </div>

        {/* Quantum assessment */}
        <section className="panel shadow-panel p-5 mb-4 fade-up">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="eyebrow">Quantum assessment</div>
            <div className="flex flex-wrap gap-2">
              <span className={`pill ${flagged.length ? "pill-warn" : "pill-ok"}`}>
                <span className="tnum">{flagged.length}</span> flagged
              </span>
              <span className="pill">
                <span className="tnum">{data.safe_count || 0}</span> verified clean
              </span>
              <span className="pill">
                <span className="tnum">{totalFindings}</span> assessed
              </span>
            </div>
          </div>

          <p className="text-sm text-lattice-muted leading-relaxed max-w-3xl">
            Shor&apos;s algorithm removes RSA, DH, ECDSA and EdDSA outright — no key size
            survives it. Grover&apos;s algorithm halves the effective strength of symmetric
            primitives and hashes. The flags below come from the assessment engine&apos;s
            verdict on each primitive, not from a keyword match; a primitive the engine could
            not classify is reported as unassessed, never as safe.
          </p>

          {flagged.length > 0 ? (
            <ul className="mt-5 border-t border-lattice-line">
              {flagged.map((f) => (
                <li
                  key={f.id}
                  className="py-3.5 border-b border-lattice-line last:border-b-0 flex flex-wrap items-center gap-x-4 gap-y-2"
                >
                  <span className={`pill ${severityClass(f.risk_level)} shrink-0`}>{f.risk_level}</span>
                  <span className="font-mono text-xs break-all min-w-0 flex-1">{f.algorithm}</span>
                  <span className="text-xs text-lattice-dim break-all">{f.location}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-lattice-muted">
              No finding in this scan was flagged as quantum-vulnerable.
            </p>
          )}
        </section>

        {/* Findings ledger */}
        <section className="panel shadow-panel fade-up">
          <div className="flex items-center justify-between gap-4 px-5 py-4 border-b border-lattice-line">
            <div className="eyebrow">All findings</div>
            <span className="text-xs text-lattice-dim">
              <span className="tnum">{totalFindings}</span> recorded ·{" "}
              <span className="tnum">{data.total_assets || 0}</span> assets assessed
            </span>
          </div>

          {totalFindings ? (
            <div className="overflow-x-auto">
              <table className="tbl min-w-[900px]">
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>Algorithm</th>
                    <th>Location</th>
                    <th>Asset</th>
                    <th>Break year</th>
                    <th>Effort</th>
                    <th>Recommended fix</th>
                  </tr>
                </thead>
                <tbody>
                  {findings.map((f) => (
                    <Fragment key={f.id}>
                      <tr>
                        <td className="border-b-0">
                          <span className={`pill ${severityClass(f.risk_level)}`}>{f.risk_level}</span>
                        </td>
                        <td className="border-b-0 font-mono text-xs">{f.algorithm}</td>
                        <td className="border-b-0 text-lattice-muted break-words">{f.location}</td>
                        <td className="border-b-0 text-lattice-dim text-xs">{f.asset_type}</td>
                        <td className="border-b-0 tnum">{f.break_year_estimate || "—"}</td>
                        <td className="border-b-0 tnum">
                          {f.effort_days != null ? `${f.effort_days} d` : "—"}
                        </td>
                        <td className="border-b-0 text-lattice-muted">{f.recommended_fix || "—"}</td>
                      </tr>
                      <tr>
                        <td colSpan={7} className="bg-lattice-panel2/40 pl-14">
                          <p className="text-sm text-lattice-muted leading-relaxed whitespace-pre-wrap">
                            {f.details || "No reasoning recorded for this finding."}
                          </p>
                          <div className="flex flex-wrap gap-x-5 gap-y-1 mt-2 text-xs text-lattice-dim">
                            {f.fix_standard && (
                              <span>
                                Standard: <span className="text-lattice-muted">{f.fix_standard}</span>
                              </span>
                            )}
                            {f.regulatory_impact && f.regulatory_impact !== "None" && (
                              <span>
                                Regulatory: <span className="text-lattice-muted">{f.regulatory_impact}</span>
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="px-5 py-12 text-center text-sm text-lattice-muted max-w-2xl mx-auto">
              <p className="font-medium text-lattice-text">No findings recorded for this scan.</p>
              <p className="mt-2 text-xs text-lattice-dim">
                Domain: <span className="font-mono">{data.domain || "—"}</span> · Status: {data.status || "—"} · Assets assessed: {data.total_assets || 0}
              </p>
              <p className="mt-3 text-xs text-lattice-dim">
                Scanners ran but returned no reportable TLS/cert/code/container findings for this target from the current backend. Try a specific test host like <span className="font-mono">expired.badssl.com</span> with Network/TLS and Certificates enabled, then run a new scan.
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
