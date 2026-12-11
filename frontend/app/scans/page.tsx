"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";

function elapsedSince(iso: string | null | undefined): string {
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

const statusClass = (status: string) => {
  switch (status) {
    case "completed":
      return "bg-lattice-ok/20 text-lattice-ok border-lattice-ok/30";
    case "running":
      return "bg-lattice-cyan/20 text-lattice-cyan border-lattice-cyan/30";
    case "pending":
      return "bg-lattice-dim/20 text-lattice-dim border-lattice-dim/30";
    case "failed":
      return "bg-lattice-crit/20 text-lattice-crit border-lattice-crit/30";
    default:
      return "bg-lattice-dim/20 text-lattice-dim border-lattice-dim/30";
  }
};

const formatShortDate = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "2-digit" })
    : "-";

export default function ScansPage() {
  const router = useRouter();
  const [scans, setScans] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [nowTick, setNowTick] = useState(0);
  const [filters, setFilters] = useState({
    status: "",
    domain: "",
    dateFrom: "",
    dateTo: "",
    riskMin: "",
    riskMax: "",
    page: 1,
    pageSize: 20,
  });
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const fetchScans = async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== "") params.append(k, String(v));
      });
      const { data } = await api.get(`/scan/history?${params.toString()}`);
      setScans(data.scans || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load scans");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchScans();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters]);

  useEffect(() => {
    const hasActive = scans.some((s: any) => s.status === "running" || s.status === "pending");
    if (!hasActive) return;
    const id = setInterval(() => setNowTick((t) => t + 1), 1000);
    return () => clearInterval(id);
  }, [scans]);

  const handleFilterChange = (key: string, value: string) => {
    setFilters((prev) => ({ ...prev, [key]: value, page: 1 }));
  };

  const handlePageChange = (page: number) => {
    setFilters((prev) => ({ ...prev, page }));
  };

  const clearFilters = () => {
    setFilters({
      status: "",
      domain: "",
      dateFrom: "",
      dateTo: "",
      riskMin: "",
      riskMax: "",
      page: 1,
      pageSize: 20,
    });
  };

  const riskBand = (score: number | null | undefined) => {
    if (score == null) return { label: "-", cls: "bg-lattice-dim" };
    if (score >= 80) return { label: "Critical", cls: "bg-lattice-crit" };
    if (score >= 60) return { label: "High", cls: "bg-lattice-warn" };
    if (score >= 40) return { label: "Medium", cls: "bg-lattice-dim" };
    if (score >= 20) return { label: "Low", cls: "bg-lattice-cyan" };
    return { label: "Minimal", cls: "bg-lattice-ok" };
  };

  if (loading && !scans.length) {
    return (
      <div className="min-h-screen bg-lattice-bg grid place-items-center">
        <div className="eyebrow">Loading scans...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-6">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">A</span>
            <span className="font-semibold tracking-tight">Lattice</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link href="/scan/wizard" className="btn btn-primary">New Scan</Link>
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-7xl px-6 py-8">
        <header className="mb-8">
          <div className="eyebrow">Scan History</div>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight">All Scans</h1>
          <p className="mt-2 text-sm text-lattice-muted">
            View and manage all your quantum risk scans.
          </p>
        </header>

        {error && (
          <div className="mb-6 p-4 bg-lattice-crit/10 border border-lattice-crit/30 rounded-lg text-lattice-crit text-sm">
            {error}
          </div>
        )}

        <section className="panel shadow-panel mb-8">
          <div className="px-5 py-4 border-b border-lattice-line flex items-center justify-between">
            <div className="eyebrow">Filters</div>
            {(filters.status || filters.domain || filters.dateFrom || filters.dateTo || filters.riskMin || filters.riskMax) && (
              <button onClick={clearFilters} className="text-sm text-lattice-cyan hover:text-lattice-cyan/80">
                Clear all
              </button>
            )}
          </div>
          <div className="p-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
            <div>
              <label className="block text-sm font-medium mb-1">Status</label>
              <select value={filters.status} onChange={(e) => handleFilterChange("status", e.target.value)} className="field w-full">
                <option value="">All</option>
                <option value="completed">Completed</option>
                <option value="running">Running</option>
                <option value="pending">Pending</option>
                <option value="failed">Failed</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Domain</label>
              <input type="text" value={filters.domain} onChange={(e) => handleFilterChange("domain", e.target.value)} placeholder="example.com" className="field w-full" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Date From</label>
              <input type="date" value={filters.dateFrom} onChange={(e) => handleFilterChange("dateFrom", e.target.value)} className="field w-full" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Date To</label>
              <input type="date" value={filters.dateTo} onChange={(e) => handleFilterChange("dateTo", e.target.value)} className="field w-full" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Min Risk</label>
              <input type="number" min="0" max="100" value={filters.riskMin} onChange={(e) => handleFilterChange("riskMin", e.target.value)} className="field w-full" placeholder="0" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Max Risk</label>
              <input type="number" min="0" max="100" value={filters.riskMax} onChange={(e) => handleFilterChange("riskMax", e.target.value)} className="field w-full" placeholder="100" />
            </div>
          </div>
        </section>

        <section className="panel shadow-panel">
          {scans.length ? (
            <>
              <div className="overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>Domain</th>
                      <th>Risk</th>
                      <th>Status</th>
                      <th>Findings</th>
                      <th>Quantum</th>
                      <th className="text-right">Date</th>
                      <th className="text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scans.map((s: any) => {
                      const sid = s.scan_id || s.id;
                      const band = riskBand(s.risk_score);
                      const isQuantumVuln = (s.quantum_vulnerable_findings ?? 0) > 0;
                      return (
                        <tr key={sid}>
                          <td>
                            <Link href={`/results/${sid}`} className="font-medium text-lattice-text hover:text-lattice-cyan">
                              {s.domain || "-"}
                            </Link>
                          </td>
                          <td>
                            {s.risk_score != null ? (
                              <span className="inline-flex items-center gap-2.5">
                                <span className="tnum">{s.risk_score}</span>
                                <span className={`pill ${band.cls}`}>{band.label}</span>
                              </span>
                            ) : (
                              <span className="text-lattice-dim">-</span>
                            )}
                          </td>
                          <td>
                            <span className={`pill ${statusClass(s.status)}`}>{s.status}</span>
                            {(s.status === "running" || s.status === "pending") && (
                              <div className="text-[11px] text-lattice-cyan/90 mt-1 font-mono" title="Time since scan started/created">
                                ⏱ {elapsedSince(s.started_at || s.created_at)}
                              </div>
                            )}
                          </td>
                          <td className="tnum">{s.findings_count ?? s.total_assets ?? 0}</td>
                          <td>
                            {isQuantumVuln ? (
                              <span className="pill pill-warn text-xs">{s.quantum_vulnerable_findings} vuln</span>
                            ) : (
                              <span className="pill pill-ok text-xs">Safe</span>
                            )}
                          </td>
                          <td className="text-right tnum text-xs text-lattice-muted">{formatShortDate(s.started_at || s.created_at || null)}</td>
                          <td className="text-right">
                            <div className="flex items-center justify-end gap-2">
                              <Link href={`/results/${sid}`} className="text-sm text-lattice-muted hover:text-lattice-cyan">View</Link>
                              <button
                                onClick={async () => {
                                  if (!confirm(`Delete scan for ${s.domain}?`)) return;
                                  try {
                                    await api.delete(`/scan/${sid}`);
                                    setScans((prev) => prev.filter((x: any) => (x.scan_id || x.id) !== sid));
                                    setTotal((t) => Math.max(0, t - 1));
                                  } catch (err: any) {
                                    alert(err?.response?.data?.detail || "Delete failed. Backend may not support DELETE /scan/{id} yet.");
                                  }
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

              {totalPages > 1 && (
                <div className="px-5 py-4 border-t border-lattice-line flex items-center justify-between">
                  <div className="text-sm text-lattice-muted">
                    Page <span className="tnum">{filters.page}</span> of <span className="tnum">{totalPages}</span> ({total} total)
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => handlePageChange(filters.page - 1)} disabled={filters.page === 1 || loading} className="btn btn-ghost text-sm">Prev</button>
                    <button onClick={() => handlePageChange(filters.page + 1)} disabled={filters.page === totalPages || loading} className="btn btn-ghost text-sm">Next</button>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="px-5 py-14 text-center">
              <p className="text-sm text-lattice-muted">No scans found. Start your first quantum risk scan.</p>
              <Link href="/scan/wizard" className="btn btn-primary mt-5 inline-block">Run your first scan</Link>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
