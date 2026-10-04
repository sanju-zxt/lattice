"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import api from "@/lib/api";
import { PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from "recharts";

export default function ResultsPage() {
  const params = useParams();
  const scanId = params?.scanId;
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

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
    const { data } = await api.get(`/reports/${scanId}/pdf`, { responseType: "blob" });
    const url = URL.createObjectURL(data);
    const a = document.createElement("a"); a.href = url; a.download = `lattice-report-${scanId}.pdf`; a.click();
  };

  if (loading) return <div className="min-h-screen bg-[#080C18] flex items-center justify-center"><div className="text-[#00D4FF] text-xl">Loading results...</div></div>;
  if (!data) return <div className="min-h-screen bg-[#080C18] flex items-center justify-center"><div className="text-[#FF4444] text-xl">Failed to load results</div></div>;

  const riskColor = data.risk_score >= 80 ? "#FF4444" : data.risk_score >= 50 ? "#FFAA00" : data.risk_score >= 25 ? "#FFD700" : "#00FF88";
  const pieData = [
    { name: "Critical", value: data.critical_count, color: "#FF4444" },
    { name: "High", value: data.high_count, color: "#FF8C00" },
    { name: "Medium", value: data.medium_count, color: "#FFD700" },
    { name: "Low", value: data.low_count, color: "#00D4FF" },
    { name: "Safe", value: data.safe_count, color: "#00FF88" },
  ].filter((d) => d.value > 0);

  const findingsByType = data.findings?.reduce((acc: any, f: any) => {
    acc[f.algorithm] = (acc[f.algorithm] || 0) + 1; return acc;
  }, {});
  const barData = Object.entries(findingsByType || {}).map(([name, count]) => ({ name, count })).slice(0, 8);

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-6xl mx-auto">
        <Link href="/dashboard" className="text-[#00D4FF] text-sm mb-6 inline-block">← Back to Dashboard</Link>
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold">Scan Results: {data.domain}</h1>
            <p className="text-gray-400">Completed {data.completed_at ? new Date(data.completed_at).toLocaleString() : "N/A"}</p>
          </div>
          <div className="flex gap-3">
            <button onClick={downloadCBOM} className="border border-[#7C3AED] text-[#7C3AED] px-4 py-2 rounded-lg hover:bg-[#7C3AED]/10 transition text-sm">📥 Download CBOM</button>
            <button onClick={downloadPDF} className="bg-[#00D4FF] text-[#080C18] px-4 py-2 rounded-lg hover:bg-[#00B8D9] transition text-sm font-bold">📄 Download PDF</button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <div className="bg-[#0A0F1E] border border-gray-700 rounded-xl p-6 text-center">
            <div className="text-sm text-gray-400 mb-2">Risk Score</div>
            <div className="text-5xl font-black" style={{ color: riskColor }}>{data.risk_score}</div>
            <div className="text-sm mt-1" style={{ color: riskColor }}>{data.risk_score >= 80 ? "CRITICAL" : data.risk_score >= 50 ? "HIGH" : data.risk_score >= 25 ? "MEDIUM" : "LOW"}</div>
          </div>
          <div className="bg-[#0A0F1E] border border-gray-700 rounded-xl p-6">
            <div className="text-sm text-gray-400 mb-3">Findings by Severity</div>
            <ResponsiveContainer width="100%" height={160}>
              <PieChart>
                <Pie data={pieData} cx="50%" cy="50%" innerRadius={40} outerRadius={60} paddingAngle={3} dataKey="value">
                  {pieData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div className="flex flex-wrap justify-center gap-3 mt-2">
              {pieData.map((d) => (
                <div key={d.name} className="flex items-center gap-1 text-xs">
                  <div className="w-2 h-2 rounded-full" style={{ background: d.color }} />
                  <span className="text-gray-400">{d.name}: {d.value}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="bg-[#0A0F1E] border border-gray-700 rounded-xl p-6">
            <div className="text-sm text-gray-400 mb-2">Findings by Algorithm</div>
            <div className="h-[160px]">
              {barData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={barData} layout="vertical">
                    <XAxis type="number" tick={{ fill: "#6b7280", fontSize: 10 }} />
                    <YAxis type="category" dataKey="name" tick={{ fill: "#9ca3af", fontSize: 9 }} width={80} />
                    <Tooltip contentStyle={{ background: "#1a1f2e", border: "1px solid #374151" }} />
                    <Bar dataKey="count" fill="#00D4FF" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : <p className="text-gray-500 text-sm">No findings</p>}
            </div>
          </div>
        </div>

        <div className="bg-[#0A0F1E] border border-gray-700 rounded-xl p-6">
          <h2 className="text-xl font-bold mb-4">All Findings ({data.findings?.length || 0})</h2>
          {data.findings?.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead><tr className="text-gray-400 border-b border-gray-700">
                  <th className="text-left py-3 px-2">Severity</th>
                  <th className="text-left py-3 px-2">Algorithm</th>
                  <th className="text-left py-3 px-2">Location</th>
                  <th className="text-left py-3 px-2">Type</th>
                  <th className="text-left py-3 px-2">Break Year</th>
                  <th className="text-left py-3 px-2">Fix</th>
                  <th className="text-left py-3 px-2">Effort</th>
                </tr></thead>
                <tbody>
                  {data.findings.map((f: any) => (
                    <tr key={f.id} className="border-b border-gray-800 hover:bg-white/[0.02]">
                      <td className="py-3 px-2">
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                          f.risk_level === "critical" ? "bg-red-500/20 text-[#FF4444]" :
                          f.risk_level === "high" ? "bg-orange-500/20 text-orange-400" :
                          f.risk_level === "medium" ? "bg-yellow-500/20 text-yellow-400" :
                          "bg-blue-500/20 text-[#00D4FF]"
                        }`}>{f.risk_level}</span>
                      </td>
                      <td className="py-3 px-2 font-mono text-xs">{f.algorithm}</td>
                      <td className="py-3 px-2 text-gray-300 max-w-[200px] truncate">{f.location}</td>
                      <td className="py-3 px-2 text-gray-400">{f.asset_type}</td>
                      <td className="py-3 px-2 text-gray-300">{f.break_year_estimate || "N/A"}</td>
                      <td className="py-3 px-2 text-gray-300 max-w-[200px] truncate">{f.recommended_fix || "N/A"}</td>
                      <td className="py-3 px-2 text-gray-400">{f.effort_days ? `${f.effort_days}d` : "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <p className="text-gray-500">No findings detected</p>}
        </div>
      </div>
    </div>
  );
}