"use client";
import { Fragment, useEffect, useState, useMemo } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";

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

const quantumVulnClass = (vuln: boolean) =>
  vuln ? "pill-warn" : "pill-ok";

const quantumVulnLabel = (vuln: boolean) => vuln ? "Yes" : "No";

const riskLevelClass = (level: string) =>
  level === "critical" ? "pill-crit"
  : level === "high" ? "pill-warn"
  : level === "medium" ? "pill-warn"
  : level === "low" ? "pill"
  : level === "safe" ? "pill-ok"
  : "pill";

type Finding = {
  id: string;
  asset_type: string;
  location: string;
  algorithm: string;
  risk_level: string;
  quantum_vulnerable: boolean;
  quantum_algorithm?: string;
  quantum_rationale?: string;
  primitive_family?: string;
  post_quantum_effective_bits?: number | null;
  classical_security_bits?: number | null;
  key_size_bits?: number | null;
  quantum_speedup?: string;
  components?: any[];
  break_year_estimate?: string | null;
  recommended_fix?: string;
  fix_standard?: string;
  effort_days?: number | null;
  details?: string;
  regulatory_impact?: string;
  scan_status?: string;
  inferred?: boolean;
};

export default function ResultsPage() {
  const params = useParams();
  const router = useRouter();
  const scanId = params?.scanId;
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [expandedRow, setExpandedRow] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    severity: [] as string[],
    assetType: "",
    quantumVulnerable: "",
    algorithmSearch: "",
  });
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" }>({ key: "risk_level", direction: "desc" });
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [exportLoading, setExportLoading] = useState<string | null>(null);

  useEffect(() => {
    if (scanId) {
      api.get(`/results/${scanId}`).then((r) => { setData(r.data); setLoading(false); }).catch(() => setLoading(false));
    }
  }, [scanId]);

  const downloadCBOM = async () => {
    setExportLoading("cbom");
    try {
      const { data: cbom } = await api.get(`/results/${scanId}/cbom`);
      const blob = new Blob([JSON.stringify(cbom, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = `cbom-${scanId}.json`; a.click();
    } finally {
      setExportLoading(null);
    }
  };

  const downloadPDF = async () => {
    setExportLoading("pdf");
    try {
      const { data } = await api.get(`/reports/${scanId}/pdf`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a"); a.href = url; a.download = `lattice-report-${scanId}.pdf`; a.click();
    } finally {
      setExportLoading(null);
    }
  };

  const exportCSV = () => {
    setExportLoading("csv");
    try {
      const rows = filteredAndSortedFindings;
      const headers = ["Severity", "Asset Type", "Algorithm", "Location", "Quantum Vulnerable", "Quantum Algorithm", "Risk Level", "Break Year", "Effort (days)", "Recommended Fix", "Fix Standard", "Regulatory Impact", "Details"];
      const csvContent = [
        headers.join(","),
        ...rows.map(f => [
          f.risk_level,
          f.asset_type,
          f.algorithm,
          f.location,
          f.quantum_vulnerable ? "Yes" : "No",
          f.quantum_algorithm || "—",
          f.risk_level,
          f.break_year_estimate || "—",
          f.effort_days != null ? String(f.effort_days) : "—",
          f.recommended_fix || "—",
          f.fix_standard || "—",
          f.regulatory_impact || "—",
          (f.details || "").replace(/"/g, '""').replace(/\n/g, " "),
        ].map(v => `"${v}"`).join(","))
      ].join("\n");
      const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = `lattice-findings-${scanId}.csv`; a.click();
    } finally {
      setExportLoading(null);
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

  const findings: Finding[] = data.findings || [];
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

  // Filter and sort findings
  const filteredAndSortedFindings = useMemo(() => {
    let result = [...findings];

    // Apply filters
    if (filters.severity.length > 0) {
      result = result.filter(f => filters.severity.includes(f.risk_level));
    }
    if (filters.assetType) {
      result = result.filter(f => f.asset_type.toLowerCase().includes(filters.assetType.toLowerCase()));
    }
    if (filters.quantumVulnerable) {
      result = result.filter(f => f.quantum_vulnerable === (filters.quantumVulnerable === "yes"));
    }
    if (filters.algorithmSearch) {
      const search = filters.algorithmSearch.toLowerCase();
      result = result.filter(f => f.algorithm.toLowerCase().includes(search));
    }

    // Apply sort
    result.sort((a, b) => {
      const aVal = a[sortConfig.key as keyof Finding];
      const bVal = b[sortConfig.key as keyof Finding];
      if (aVal === undefined || bVal === undefined) return 0;
      const aStr = String(aVal).toLowerCase();
      const bStr = String(bVal).toLowerCase();
      if (aStr < bStr) return sortConfig.direction === "asc" ? -1 : 1;
      if (aStr > bStr) return sortConfig.direction === "asc" ? 1 : -1;
      return 0;
    });

    return result;
  }, [findings, filters, sortConfig]);

  const totalPages = Math.ceil(filteredAndSortedFindings.length / pageSize);
  const paginatedFindings = filteredAndSortedFindings.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  const handleSort = (key: string) => {
    setSortConfig(prev => ({
      key,
      direction: prev.key === key && prev.direction === "asc" ? "desc" : "asc"
    }));
  };

  const severityOptions = ["critical", "high", "medium", "low", "safe", "unknown"];
  const assetTypes = [...new Set(findings.map(f => f.asset_type))].sort();

  const band = riskBand(data.risk_score || 0);

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="max-w-7xl mx-auto px-6 pb-16">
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
                Completed{" "}
                <span className="tnum">
                  {data.completed_at ? new Date(data.completed_at).toLocaleString() : "—"}
                </span>
              </span>
              <span className="text-lattice-dim">·</span>
              <span className="tnum text-lattice-dim">{data.scan_id}</span>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={downloadCBOM} className="btn btn-ghost" disabled={exportLoading === "cbom"}>
              {exportLoading === "cbom" ? "Preparing…" : "Download CBOM"}
            </button>
            <button onClick={downloadPDF} className="btn btn-ghost" disabled={exportLoading === "pdf"}>
              {exportLoading === "pdf" ? "Preparing…" : "Download PDF"}
            </button>
            <button onClick={exportCSV} className="btn btn-ghost" disabled={exportLoading === "csv"}>
              {exportLoading === "csv" ? "Preparing…" : "Export CSV"}
            </button>
            <button onClick={() => router.push(`/scan/${scanId}`)} className="btn btn-primary">
              Rescan
            </button>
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
            <div className="eyebrow mb-4">Quantum assessment summary</div>
            <div className="grid grid-cols-2 gap-3">
              <div className="panel-2 p-4">
                <div className="eyebrow">Shor-exposed</div>
                <div className="tnum text-2xl text-lattice-crit">{findings.filter(f => f.quantum_algorithm === "Shor").length}</div>
              </div>
              <div className="panel-2 p-4">
                <div className="eyebrow">Grover-degraded</div>
                <div className="tnum text-2xl text-lattice-warn">{findings.filter(f => f.quantum_algorithm === "Grover").length}</div>
              </div>
              <div className="panel-2 p-4">
                <div className="eyebrow">Post-quantum</div>
                <div className="tnum text-2xl text-lattice-ok">{findings.filter(f => f.quantum_algorithm === "none" && f.algorithm !== "none-detected").length}</div>
              </div>
              <div className="panel-2 p-4">
                <div className="eyebrow">Unassessed</div>
                <div className="tnum text-2xl text-lattice-dim">{findings.filter(f => f.quantum_algorithm === "unknown").length}</div>
              </div>
            </div>
          </section>
        </div>

        {/* Filters */}
        <section className="panel shadow-panel p-5 mb-4 fade-up">
          <div className="eyebrow mb-4">Filters</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="eyebrow block mb-2">Severity</label>
              <div className="flex flex-wrap gap-1.5">
                {severityOptions.map(s => (
                  <button
                    key={s}
                    onClick={() => setFilters(prev => ({
                      ...prev,
                      severity: prev.severity.includes(s)
                        ? prev.severity.filter(v => v !== s)
                        : [...prev.severity, s]
                    }))}
                    className={`pill ${filters.severity.includes(s) ? "pill-accent" : ""} transition-colors`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="eyebrow block mb-2">Asset type</label>
              <select
                value={filters.assetType}
                onChange={(e) => setFilters(prev => ({ ...prev, assetType: e.target.value }))}
                className="field w-full text-xs"
              >
                <option value="">All types</option>
                {assetTypes.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="eyebrow block mb-2">Quantum vulnerable</label>
              <select
                value={filters.quantumVulnerable}
                onChange={(e) => setFilters(prev => ({ ...prev, quantumVulnerable: e.target.value }))}
                className="field w-full text-xs"
              >
                <option value="">All</option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </div>
            <div>
              <label className="eyebrow block mb-2">Algorithm search</label>
              <input
                type="text"
                value={filters.algorithmSearch}
                onChange={(e) => setFilters(prev => ({ ...prev, algorithmSearch: e.target.value }))}
                placeholder="Search algorithm…"
                className="field w-full text-xs"
              />
            </div>
          </div>
          {(filters.severity.length > 0 || filters.assetType || filters.quantumVulnerable || filters.algorithmSearch) && (
            <button
              onClick={() => setFilters({ severity: [], assetType: "", quantumVulnerable: "", algorithmSearch: "" })}
              className="mt-3 btn btn-ghost text-xs"
            >
              Clear filters
            </button>
          )}
        </section>

        {/* Findings table */}
        <section className="panel shadow-panel fade-up">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 border-b border-lattice-line">
            <div className="eyebrow">All findings</div>
            <div className="flex items-center gap-4 text-xs text-lattice-dim">
              <span>
                <span className="tnum">{filteredAndSortedFindings.length}</span> of <span className="tnum">{totalFindings}</span> findings
              </span>
              <select
                value={pageSize}
                onChange={(e) => { setPageSize(Number(e.target.value)); setCurrentPage(1); }}
                className="field text-xs py-1.5 px-3 w-auto"
              >
                <option value={10}>10 per page</option>
                <option value={25}>25 per page</option>
                <option value={50}>50 per page</option>
                <option value={100}>100 per page</option>
              </select>
            </div>
          </div>

          {filteredAndSortedFindings.length ? (
            <div className="overflow-x-auto">
              <table className="tbl min-w-[1100px]">
                <thead>
                  <tr>
                    <th onClick={() => handleSort("risk_level")} className="cursor-pointer select-none">
                      Severity <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("asset_type")} className="cursor-pointer select-none">
                      Asset Type <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("algorithm")} className="cursor-pointer select-none">
                      Algorithm <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("location")} className="cursor-pointer select-none">
                      Location <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("quantum_vulnerable")} className="cursor-pointer select-none">
                      Quantum Vulnerable <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("quantum_algorithm")} className="cursor-pointer select-none">
                      Quantum Algorithm <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th onClick={() => handleSort("risk_level")} className="cursor-pointer select-none">
                      Risk Level <span className="ml-1 text-xs opacity-50">⇅</span>
                    </th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {paginatedFindings.map((f) => (
                    <Fragment key={f.id}>
                      <tr
                        onClick={() => setExpandedRow(prev => prev === f.id ? null : f.id)}
                        className={`cursor-pointer transition-colors ${expandedRow === f.id ? "bg-lattice-panel2/40" : ""}`}
                      >
                        <td className="border-b-0">
                          <span className={`pill ${severityClass(f.risk_level)}`}>{f.risk_level}</span>
                        </td>
                        <td className="border-b-0 text-lattice-muted text-xs">{f.asset_type}</td>
                        <td className="border-b-0 font-mono text-xs">{f.algorithm}</td>
                        <td className="border-b-0 text-lattice-dim text-xs break-words max-w-[200px]">{f.location}</td>
                        <td className="border-b-0 text-center">
                          <span className={`pill ${quantumVulnClass(f.quantum_vulnerable)}`}>
                            {quantumVulnLabel(f.quantum_vulnerable)}
                          </span>
                        </td>
                        <td className="border-b-0 text-lattice-muted text-xs">
                          {f.quantum_algorithm || "—"}
                        </td>
                        <td className="border-b-0">
                          <span className={`pill ${riskLevelClass(f.risk_level)}`}>{f.risk_level}</span>
                        </td>
                        <td className="border-b-0 text-right text-lattice-dim text-xs">
                          <button
                            onClick={(e) => { e.stopPropagation(); setExpandedRow(prev => prev === f.id ? null : f.id); }}
                            className="text-lattice-muted hover:text-lattice-cyan underline-offset-4"
                          >
                            {expandedRow === f.id ? "Collapse" : "Details"}
                          </button>
                        </td>
                      </tr>
                      {expandedRow === f.id && (
                        <tr>
                          <td colSpan={8} className="bg-lattice-panel2/40 p-0">
                            <div className="p-5 border-t border-lattice-line">
                              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-4">
                                <div className="panel-2 p-4">
                                  <div className="eyebrow mb-1">Quantum rationale</div>
                                  <p className="text-sm text-lattice-muted leading-relaxed whitespace-pre-wrap">
                                    {f.quantum_rationale || "No rationale recorded."}
                                  </p>
                                </div>
                                <div className="panel-2 p-4">
                                  <div className="eyebrow mb-1">Recommended fix</div>
                                  <p className="text-sm text-lattice-text leading-relaxed">
                                    {f.recommended_fix || "—"}
                                  </p>
                                  {f.fix_standard && (
                                    <p className="text-xs text-lattice-dim mt-2">
                                      Standard: <span className="text-lattice-muted">{f.fix_standard}</span>
                                    </p>
                                  )}
                                </div>
                                <div className="panel-2 p-4">
                                  <div className="eyebrow mb-1">Regulatory impact</div>
                                  <p className="text-sm text-lattice-text leading-relaxed">
                                    {f.regulatory_impact && f.regulatory_impact !== "None" ? f.regulatory_impact : "None"}
                                  </p>
                                  <div className="mt-3 flex flex-wrap gap-2 text-xs text-lattice-dim">
                                    {f.primitive_family && (
                                      <span className="pill">Family: {f.primitive_family}</span>
                                    )}
                                    {f.post_quantum_effective_bits != null && (
                                      <span className="pill">PQ bits: {f.post_quantum_effective_bits}</span>
                                    )}
                                    {f.classical_security_bits != null && (
                                      <span className="pill">Classical bits: {f.classical_security_bits}</span>
                                    )}
                                    {f.effort_days != null && (
                                      <span className="pill">Effort: {f.effort_days} day(s)</span>
                                    )}
                                  </div>
                                </div>
                              </div>

                              {f.details && (
                                <div className="panel-2 p-4">
                                  <div className="eyebrow mb-1">Full details</div>
                                  <p className="text-sm text-lattice-muted leading-relaxed whitespace-pre-wrap">
                                    {f.details}
                                  </p>
                                </div>
                              )}

                              {f.components && f.components.length > 0 && (
                                <div className="panel-2 p-4 mt-4">
                                  <div className="eyebrow mb-2">Cryptographic components</div>
                                  <ul className="space-y-1 text-xs text-lattice-muted">
                                    {f.components.map((c: any, i: number) => (
                                      <li key={i} className="flex flex-wrap gap-2">
                                        <span className="font-mono">{c.name || c.algorithm || "Component"}</span>
                                        <span className={`pill ${c.quantum_vulnerable ? "pill-warn" : "pill-ok"}`}>
                                          {c.quantum_vulnerable ? "Vulnerable" : "Safe"}
                                        </span>
                                        {c.rationale && <span>{c.rationale}</span>}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="px-5 py-12 text-center text-sm text-lattice-muted">
              No findings match the current filters.
            </p>
          )}

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between px-5 py-4 border-t border-lattice-line">
              <div className="text-xs text-lattice-dim">
                Page <span className="tnum">{currentPage}</span> of <span className="tnum">{totalPages}</span>
              </div>
              <div className="flex gap-1">
                <button
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  disabled={currentPage === 1}
                  className="btn btn-ghost text-xs px-3 py-1.5"
                >
                  Prev
                </button>
                <button
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  disabled={currentPage === totalPages}
                  className="btn btn-ghost text-xs px-3 py-1.5"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}