"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";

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
    { name: "Lattice Proxy", icon: "🛡️", desc: "Quantum-safe TLS termination", href: "/layer/proxy", value: stats?.layers?.proxies, color: "#00D4FF" },
    { name: "Lattice SDK", icon: "🧩", desc: "ML-DSA/ML-KEM primitives", href: "/layer/sdk", value: stats?.layers?.sdk_keys, color: "#7C3AED" },
    { name: "Lattice KMS", icon: "🔑", desc: "Quantum-safe key management", href: "/layer/keys", value: stats?.layers?.sdk_keys, color: "#FF8C00" },
    { name: "Lattice CA", icon: "📜", desc: "ML-DSA-65 certificates", href: "/layer/certs", value: stats?.layers?.certs_issued, color: "#00FF88" },
    { name: "Zero Trust", icon: "🚪", desc: "Post-quantum mTLS identity", href: "/layer/zerotrust", value: "On", color: "#FFD700" },
    { name: "Agility", icon: "🎛️", desc: "Central algorithm policy", href: "/layer/agility", value: stats?.layers?.agility_apps, color: "#FF4444" },
  ];

  const riskColor = (score: number) => score >= 80 ? "#FF4444" : score >= 50 ? "#FF8C00" : score >= 25 ? "#FFD700" : "#00FF88";

  if (loading) return <div className="min-h-screen bg-[#080C18] grid place-items-center"><div className="text-[#00D4FF] animate-pulse text-lg">Loading dashboard…</div></div>;

  return (
    <div className="min-h-screen bg-[#080C18] text-white">
      <nav className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-[#00D4FF] to-[#7C3AED] grid place-items-center font-black">▲</div>
          <span className="text-lg font-bold">Lattice</span>
        </div>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/scan" className="bg-[#00D4FF] text-[#080C18] font-semibold px-4 py-2 rounded-lg hover:bg-[#00B8D9]">+ Start Scan</Link>
          <button onClick={logout} className="text-gray-400 hover:text-gray-200">Log out</button>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto p-6">
        <div className="mb-8">
          <h1 className="text-2xl font-bold">Welcome back, {me?.full_name?.split(" ")[0] || me?.company_name || "founder"}</h1>
          <p className="text-gray-400 text-sm">Your quantum risk at a glance.</p>
        </div>

        {/* Stat cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-5">
            <div className="text-sm text-gray-400">Total scans</div>
            <div className="text-3xl font-black mt-1">{stats?.total_scans || 0}</div>
            <div className="text-xs text-gray-500 mt-1">{stats?.scans_last_7_days || 0} in last 7 days</div>
          </div>
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-5">
            <div className="text-sm text-gray-400">Avg risk score</div>
            <div className="text-3xl font-black mt-1" style={{ color: riskColor(stats?.avg_risk_score || 0) }}>{stats?.avg_risk_score || "—"}</div>
            <div className="text-xs text-gray-500 mt-1">across completed scans</div>
          </div>
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-5">
            <div className="text-sm text-gray-400">Vulnerable findings</div>
            <div className="text-3xl font-black mt-1 text-[#FF4444]">{stats?.total_findings || 0}</div>
            <div className="flex gap-3 text-xs mt-1 text-gray-500">
              <span>🔴 {stats?.critical_findings || 0}</span><span>🟠 {stats?.high_findings || 0}</span>
            </div>
          </div>
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-5">
            <div className="text-sm text-gray-400">Layer active</div>
            <div className="text-3xl font-black mt-1 text-[#00FF88]">{stats?.completed_scans || 0}</div>
            <div className="text-xs text-gray-500 mt-1">completed scans</div>
          </div>
        </div>

        {/* Recent scans */}
        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-8">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Recent scans</h2>
            <Link href="/scan" className="text-sm text-[#00D4FF] hover:text-[#00B8D9]">New scan →</Link>
          </div>
          {stats?.recent_scans?.length ? (
            <div className="space-y-2">
              {stats.recent_scans.map((s: any) => (
                <Link key={s.id} href={`/results/${s.id}`} className="flex items-center justify-between border border-gray-800 rounded-lg px-4 py-3 hover:border-[#00D4FF] transition">
                  <div>
                    <div className="font-semibold">{s.domain}</div>
                    <div className="text-xs text-gray-500">{new Date(s.created_at).toLocaleString()}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-1 rounded-full ${s.status === "completed" ? "bg-green-500/20 text-[#00FF88]" : "bg-gray-500/20 text-gray-400"}`}>{s.status}</span>
                    {s.risk_score != null && <span className="font-bold" style={{ color: riskColor(s.risk_score) }}>{s.risk_score}</span>}
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <div className="text-center py-10">
              <div className="text-4xl mb-3">🛰️</div>
              <p className="text-gray-400 mb-4">No scans yet. Your estate's quantum exposure starts with one scan.</p>
              <Link href="/scan" className="inline-block text-sm bg-[#00D4FF] text-[#080C18] font-semibold px-6 py-3 rounded-lg hover:bg-[#00B8D9]">
                Launch your first scan
              </Link>
            </div>
          )}
        </div>

        {/* Layer products */}
        <h2 className="text-lg font-bold mb-4">The Lattice Layer</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-10">
          {layers.map((l) => (
            <Link key={l.name} href={l.href} className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-5 hover:translate-y-[-2px] transition hover:border-gray-600">
              <div className="flex items-start justify-between">
                <div className="text-2xl">{l.icon}</div>
                <span className="text-xs font-bold" style={{ color: l.color }}>{l.value ?? 0} active</span>
              </div>
              <div className="font-bold mt-3">{l.name}</div>
              <div className="text-sm text-gray-400">{l.desc}</div>
            </Link>
          ))}
        </div>
      </main>
    </div>
  );
}