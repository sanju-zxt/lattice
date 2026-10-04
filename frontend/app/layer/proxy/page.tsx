"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function ProxyPage() {
  const [domain, setDomain] = useState("");
  const [origin, setOrigin] = useState("");
  const [proxy, setProxy] = useState<any>(null);
  const [list, setList] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  const fetchList = async () => {
    const { data } = await api.get("/proxy/list");
    setList(data?.proxy_configs || []);
  };

  const add = async (e: any) => {
    e.preventDefault();
    setLoading(true); setMsg("");
    try {
      const { data } = await api.post("/proxy/add", { domain, origin_server: origin });
      setProxy(data);
      fetchList();
      setMsg("✅ Proxy configured — quantum-safe TLS active");
    } catch (err: any) {
      setMsg("❌ " + (err.response?.data?.detail || "Failed to add proxy"));
    } finally { setLoading(false); }
  };

  const remove = async (d: string) => {
    await api.delete(`/proxy/${d}`);
    fetchList(); setMsg(`Proxy for ${d} removed`);
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🛡️ Lattice Proxy</h1>
        <p className="text-gray-400 mb-8">Quantum-safe TLS termination. Traffic reaches your server with a ML-KEM-768 key exchange — no code change on your side.</p>

        <form onSubmit={add} className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-8">
          <h2 className="text-lg font-bold mb-4">Protect a domain</h2>
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Domain</label>
              <input type="text" value={domain} onChange={(e) => setDomain(e.target.value)} required placeholder="app.yourcompany.com"
                className="w-full bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Origin server IP</label>
              <input type="text" value={origin} onChange={(e) => setOrigin(e.target.value)} required placeholder="192.168.1.10"
                className="w-full bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
          </div>
          {msg && <p className="text-sm mt-4">{msg}</p>}
          <button type="submit" disabled={loading}
            className="mt-4 bg-[#00D4FF] text-[#080C18] font-bold px-6 py-3 rounded-lg hover:bg-[#00B8D9] disabled:opacity-50">
            {loading ? "Configuring…" : "Enable quantum-safe proxy"}
          </button>
        </form>

        {proxy && (
          <div className="bg-[#0A0F1E] border border-[#00FF88]/40 rounded-2xl p-6 mb-8">
            <h3 className="font-bold text-[#00FF88] mb-3">DNS Setup Required</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Type</span><span className="font-mono">{proxy.dns_instructions?.type || "A"}</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Target</span><span className="font-mono">{proxy.dns_instructions?.target || "127.0.0.1"}</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Key exchange</span><span className="font-mono text-[#00D4FF]">{proxy.algorithm}</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Cipher</span><span className="font-mono text-xs">{proxy.ciphers}</span>
              </div>
            </div>
            <p className="text-xs text-gray-500 mt-4">{proxy.dns_instructions?.note}</p>
          </div>
        )}

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Protected domains</h2>
            <button onClick={fetchList} className="text-sm text-[#00D4FF]">Refresh</button>
          </div>
          {list.length ? (
            <div className="space-y-2">
              {list.map((p) => (
                <div key={p.proxy_id} className="flex items-center justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <div>
                    <div className="font-semibold">{p.domain}</div>
                    <div className="text-xs text-gray-500">→ {p.origin_server} · {p.algorithm}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-1 rounded-full ${p.status === "active" ? "bg-green-500/20 text-[#00FF88]" : "bg-gray-500/20"}`}>{p.status}</span>
                    <button onClick={() => remove(p.domain)} className="text-xs text-[#FF4444] hover:underline">Remove</button>
                  </div>
                </div>
              ))}
            </div>
          ) : <p className="text-gray-500 text-sm">No domains protected yet.</p>}
        </div>
      </div>
    </div>
  );
}