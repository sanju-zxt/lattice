"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function KeysPage() {
  const [keyType, setKeyType] = useState("signing");
  const [keys, setKeys] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const [signMsg, setSignMsg] = useState("");
  const [signResult, setSignResult] = useState<any>(null);
  const [selected, setSelected] = useState("");

  const fetchList = async () => {
    const { data } = await api.get("/keys/list");
    setKeys(data?.key_details || []);
  };

  const create = async () => {
    const { data } = await api.post("/keys/create", { key_type: keyType, purpose: "application" });
    setMsg(`✅ Created ${data.key_type} key ${data.key_id} (${data.algorithm})`);
    fetchList();
  };

  const act = async (keyId: string, action: string) => {
    try {
      if (action === "sign") {
        const { data } = await api.post(`/keys/${keyId}/sign`, { message: signMsg });
        setSignResult({ ...data, action: "sign" });
      } else if (action === "rotate") {
        const { data } = await api.post(`/keys/${keyId}/rotate`);
        setMsg(`🔄 ${data.status}: ${data.old_key} → ${data.new_key}`);
        fetchList();
      } else if (action === "revoke") {
        const { data } = await api.post(`/keys/${keyId}/revoke`);
        setMsg(`⛔ ${data.status}`);
        fetchList();
      }
    } catch (err: any) {
      setMsg("❌ " + (err.response?.data?.detail || "Operation failed"));
    }
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🔑 Lattice KMS</h1>
        <p className="text-gray-400 mb-8">Central quantum-safe key service — creation, signing, key encapsulation, rotation, revocation. Secrets stay memory-only; you call them by ID.</p>

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-6">
          <h2 className="text-lg font-bold mb-4">Create a key</h2>
          <div className="flex items-end gap-4 flex-wrap">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Key type</label>
              <div className="flex gap-2">
                {["signing", "kem"].map((t) => (
                  <button key={t} onClick={() => setKeyType(t)}
                    className={`px-4 py-2 rounded-lg border text-sm font-medium capitalize ${
                      keyType === t ? "border-[#00D4FF] bg-[#00D4FF]/10 text-[#00D4FF]" : "border-gray-700 text-gray-400"
                    }`}>
                    {t} {t === "signing" ? "(ML-DSA-65)" : "(ML-KEM-768)"}
                  </button>
                ))}
              </div>
            </div>
            <button onClick={create} className="bg-[#00D4FF] text-[#080C18] font-bold px-6 py-3 rounded-lg hover:bg-[#00B8D9]">
              + Create key
            </button>
          </div>
          {msg && <p className="text-sm mt-4">{msg}</p>}
        </div>

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold">Key inventory</h2>
            <button onClick={fetchList} className="text-sm text-[#00D4FF]">Load keys</button>
          </div>
          {keys.length ? (
            <div className="space-y-3">
              {keys.map((k) => (
                <div key={k.key_id} className={`border rounded-xl p-4 ${k.status === "active" ? "border-gray-800" : "border-gray-800 opacity-50"}`}>
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <div>
                      <span className="font-mono text-sm font-bold">{k.key_id}</span>
                      <span className="ml-3 text-xs text-gray-500">{k.algorithm} · {k.key_type} · {k.purpose}</span>
                    </div>
                    <span className={`text-xs px-2 py-1 rounded-full ${
                      k.status === "active" ? "bg-green-500/20 text-[#00FF88]" : "bg-gray-500/20 text-gray-400"
                    }`}>{k.status}</span>
                  </div>
                  <div className="flex items-center gap-2 mt-3 flex-wrap">
                    {k.key_type === "signing" && (
                      <>
                        <button onClick={() => { setSelected(k.key_id); act(k.key_id, "sign"); }}
                          className="text-xs bg-[#080C18] border border-[#7C3AED] text-[#7C3AED] px-3 py-1.5 rounded-lg hover:bg-[#7C3AED]/10">Sign test message</button>
                        <button onClick={() => window.prompt("Message to verify signature against", signMsg)}
                          className="text-xs bg-[#080C18] border border-gray-700 text-gray-300 px-3 py-1.5 rounded-lg hover:border-gray-500">Verify</button>
                      </>
                    )}
                    <button onClick={() => act(k.key_id, "rotate")} className="text-xs bg-[#080C18] border border-[#FFD700] text-[#FFD700] px-3 py-1.5 rounded-lg hover:bg-[#FFD700]/10">↻ Rotate</button>
                    <button onClick={() => act(k.key_id, "revoke")} className="text-xs bg-[#080C18] border border-[#FF4444] text-[#FF4444] px-3 py-1.5 rounded-lg hover:bg-[#FF4444]/10">Revoke</button>
                  </div>
                  {selected === k.key_id && (
                    <div className="mt-3 flex gap-2">
                      <input value={signMsg} onChange={(e) => setSignMsg(e.target.value)} placeholder="Message to sign"
                        className="flex-1 bg-[#080C18] border border-gray-700 rounded-lg px-3 py-2 text-xs focus:border-[#7C3AED] focus:outline-none" />
                      <button onClick={() => act(k.key_id, "sign")} className="text-xs bg-[#7C3AED] text-white px-4 rounded-lg">Sign</button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : <p className="text-gray-500 text-sm">No keys yet. Create your first ML-DSA-65 signing key.</p>}

          {signResult && (
            <div className="mt-4 bg-[#080C18] border border-gray-800 rounded-lg p-4">
              <div className="text-xs text-gray-500 mb-1">Signed with {signResult.key_id} · {signResult.algorithm}</div>
              <div className="font-mono text-xs break-all">{signResult.signature}</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}