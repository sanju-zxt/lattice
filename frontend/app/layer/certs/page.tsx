"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function CertsPage() {
  const [domain, setDomain] = useState("");
  const [days, setDays] = useState(90);
  const [cert, setCert] = useState<any>(null);
  const [issued, setIssued] = useState<any[]>([]);
  const [caInfo, setCaInfo] = useState<any>(null);
  const [msg, setMsg] = useState("");

  const load = async () => {
    const { data } = await api.get("/certs/list");
    setIssued(data?.issued_details || []);
    const ca = await api.get("/certs/ca");
    setCaInfo(ca.data);
  };

  const issue = async (e: any) => {
    e.preventDefault();
    const { data } = await api.post("/certs/issue", { domain, days });
    setCert(data);
    setMsg(`✅ ML-DSA-65 certificate issued for ${domain}`);
    load();
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">📜 Lattice CA</h1>
        <p className="text-gray-400 mb-8">Issue X.509 certificates signed with ML-DSA-65 — the signature survives a quantum computer.</p>

        <div className="grid md:grid-cols-3 gap-6 mb-8">
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 md:col-span-2">
            <h2 className="text-lg font-bold mb-4">Issue a certificate</h2>
            <form onSubmit={issue} className="flex flex-col sm:flex-row gap-3">
              <input type="text" value={domain} onChange={(e) => setDomain(e.target.value)} required placeholder="api.yourcompany.com"
                className="flex-1 bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
              <input type="number" value={days} onChange={(e) => setDays(Number(e.target.value))} min={1} max={365}
                className="w-24 bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 text-center focus:border-[#00D4FF] focus:outline-none" title="Days valid" />
              <button type="submit" className="bg-[#00FF88] text-[#080C18] font-bold px-6 rounded-lg hover:bg-[#00d973]">Issue</button>
            </form>
            {msg && <p className="text-sm mt-4">{msg}</p>}

            {cert && (
              <div className="mt-6 bg-[#080C18] border border-[#00FF88]/40 rounded-xl p-5">
                <div className="flex items-center justify-between mb-3">
                  <span className="font-mono text-sm font-bold">Serial {cert.certificate_id}</span>
                  <span className="text-xs bg-green-500/20 text-[#00FF88] px-2 py-1 rounded-full">ACTIVE</span>
                </div>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div><span className="text-gray-500 text-xs block">Subject</span><span className="font-mono">CN={cert.domain}</span></div>
                  <div><span className="text-gray-500 text-xs block">Signature algorithm</span><span className="font-mono text-[#00FF88]">{cert.algorithm}</span></div>
                  <div><span className="text-gray-500 text-xs block">Valid until</span><span>{new Date(cert.not_after).toLocaleDateString()}</span></div>
                  <div><span className="text-gray-500 text-xs block">Key usage</span><span>digitalSignature, keyEncipherment</span></div>
                </div>
              </div>
            )}
          </div>

          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
            <h2 className="text-lg font-bold mb-4">Root CA</h2>
            {caInfo ? (
              <div>
                <div className="text-sm">{caInfo.subject}</div>
                <div className="text-xs text-gray-500 mt-1">Signature: <span className="text-[#00FF88]">{caInfo.algorithm}</span></div>
                <div className="bg-[#080C18] border border-gray-800 rounded-lg p-3 mt-3">
                  <div className="text-xs text-gray-500 mb-1">Public key (root)</div>
                  <div className="font-mono text-[10px] text-[#00D4FF] break-all">{caInfo.public_key}</div>
                </div>
              </div>
            ) : <button onClick={load} className="text-sm text-[#00D4FF]">Load CA info</button>}
          </div>
        </div>

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Issued certificates</h2>
            <button onClick={load} className="text-sm text-[#00D4FF]">Refresh</button>
          </div>
          {issued.length ? (
            <div className="space-y-2">
              {issued.map((c) => (
                <div key={c.certificate_id} className="flex items-center justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <div>
                    <div className="font-semibold">{c.domain}</div>
                    <div className="text-xs text-gray-500 font-mono">#{c.certificate_id} · {c.algorithm}</div>
                  </div>
                  <span className="text-xs text-[#00FF88]">{c.expiry ? "Valid" : "Active"}</span>
                </div>
              ))}
            </div>
          ) : <p className="text-gray-500 text-sm">No certificates issued yet.</p>}
        </div>
      </div>
    </div>
  );
}