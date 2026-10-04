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
    setMsg(`✅ App "${data.name}" registered — default suite ${data.current_algorithm}`);
    load();
  };

  const switchTo = async (app: any, alg: string) => {
    await api.post("/agility/update", { app_name: app.name, new_algorithm: alg });
    setMsg(`🔄 ${app.name} moved to ${alg}`);
    load();
  };

  const showBenefit = async (app: any) => {
    const { data } = await api.post("/agility/benefit", { app_name: app.name, new_algorithm: app.current_algorithm });
    setBenefit({ ...data, app: app.name });
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-5xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🎛️ Lattice Agility</h1>
        <p className="text-gray-400 mb-8">One control plane for crypto policy. Flip any app to a new approved suite instantly — no redeploy, no SDK chase.</p>

        <div className="flex gap-3 mb-8">
          <input value={appName} onChange={(e) => setAppName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && register()}
            placeholder="mission-critical-app"
            className="flex-1 bg-[#0A0F1E] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#FF4444] focus:outline-none" />
          <button onClick={register} className="bg-[#FF4444] text-white font-bold px-6 rounded-lg hover:bg-[#e03a3a]">Register app</button>
          <button onClick={load} className="border border-gray-700 px-6 rounded-lg hover:border-[#FF4444]">Load apps</button>
        </div>
        {msg && <p className="text-sm mb-4">{msg}</p>}

        <div className="space-y-4">
          {apps.map((app) => (
            <div key={app.app_id} className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
              <div className="flex items-center justify-between flex-wrap gap-3 mb-4">
                <div>
                  <div className="font-bold text-lg">{app.name}</div>
                  <div className="text-xs text-gray-500 font-mono">{app.app_id} · stage: {app.migration_stage}</div>
                </div>
                <button onClick={() => showBenefit(app)} className="text-xs bg-[#080C18] border border-[#00FF88] text-[#00FF88] px-4 py-2 rounded-lg hover:bg-[#00FF88]/10">
                  Migration benefit
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm mb-4">
                <div className="bg-[#080C18] border border-gray-800 rounded-lg p-3">
                  <div className="text-xs text-gray-500">Current suite</div>
                  <div className="font-mono text-[#00D4FF]">{app.current_algorithm}</div>
                </div>
                <div className="bg-[#080C18] border border-gray-800 rounded-lg p-3">
                  <div className="text-xs text-gray-500">Level</div>
                  <div className="font-mono">{app.algorithm_family?.level}</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.keys(SUITES).filter((s) => s !== app.current_algorithm).map((alg) => (
                  <button key={alg} onClick={() => switchTo(app, alg)}
                    className="text-xs bg-[#080C18] border border-gray-700 text-gray-300 px-3 py-1.5 rounded-lg hover:border-[#00D4FF] hover:text-[#00D4FF]">
                    → {alg}
                  </button>
                ))}
              </div>
            </div>
          ))}
          {!apps.length && <p className="text-gray-500 text-sm">No apps registered. Register your first app to flip its crypto from one pane.</p>}
        </div>

        {benefit && (
          <div className="mt-6 bg-[#0A0F1E] border border-[#00FF88]/40 rounded-2xl p-6">
            <h3 className="font-bold text-[#00FF88] mb-3">Migration benefit — {benefit.app}</h3>
            <div className="grid grid-cols-2 gap-4">
              <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4 text-center">
                <div className="text-3xl font-black text-[#00FF88]">-{benefit.breach_risk_reduction_pct}%</div>
                <div className="text-xs text-gray-500">breach risk reduction</div>
              </div>
              <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4 text-center">
                <div className="text-3xl font-black text-[#00FF88]">{benefit.break_year}</div>
                <div className="text-xs text-gray-500">when this crypto gets broken</div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}