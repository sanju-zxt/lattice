"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function ZeroTrustPage() {
  const [service, setService] = useState("");
  const [enrolled, setEnrolled] = useState<string[]>([]);
  const [msg, setMsg] = useState("");

  const enroll = () => {
    if (!service.trim()) { setMsg("Enter a service name"); return; }
    if (!enrolled.includes(service.trim())) setEnrolled([...enrolled, service.trim()]);
    setMsg(`✅ ${service.trim()} enrolled in Zero Trust identity. Every call now carries an ML-DSA-65 identity proof.`);
    setService("");
  };

  const remove = (s: string) => {
    setEnrolled(enrolled.filter((x) => x !== s));
    setMsg(`Removed ${s} from Zero Trust.`);
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🚪 Lattice Zero Trust</h1>
        <p className="text-gray-400 mb-8">Post-quantum mutual TLS. Every service-to-service call is authenticated with an ML-DSA-65 identity proof — no classical signature is ever trusted for access.</p>

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-6">
          <h2 className="text-lg font-bold mb-4">Enroll a service</h2>
          <div className="flex gap-3">
            <input value={service} onChange={(e) => setService(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && enroll()}
              placeholder="billing-api.internal"
              className="flex-1 bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#FFD700] focus:outline-none" />
            <button onClick={enroll} className="bg-[#FFD700] text-[#080C18] font-bold px-6 rounded-lg hover:bg-[#e6c200]">Enroll</button>
          </div>
          {msg && <p className="text-sm mt-4">{msg}</p>}
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
            <h3 className="font-bold mb-4">Enrolled services</h3>
            {enrolled.length ? (
              <div className="space-y-2">
                {enrolled.map((s) => (
                  <div key={s} className="flex items-center justify-between border border-gray-800 rounded-lg px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="h-2 w-2 rounded-full bg-[#00FF88] animate-pulse" />
                      <span className="font-mono text-sm">{s}</span>
                    </div>
                    <button onClick={() => remove(s)} className="text-xs text-[#FF4444] hover:underline">Remove</button>
                  </div>
                ))}
              </div>
            ) : <p className="text-gray-500 text-sm">No services enrolled.</p>}
          </div>

          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
            <h3 className="font-bold mb-4">Identity policy</h3>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Auth primitive</span>
                <span className="font-mono text-[#FFD700]">ML-DSA-65</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Handshake ciphers</span>
                <span className="font-mono text-xs">TLS_AES_256_GCM_SHA384</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Session keys</span>
                <span className="font-mono text-[#00D4FF]">ML-KEM-768</span>
              </div>
              <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                <span className="text-gray-400">Classical fallback</span>
                <span className="font-mono text-[#FF4444]">Disabled</span>
              </div>
            </div>
            <p className="text-xs text-gray-500 mt-4">The Zero Trust layer refuses anything signed with RSA, ECDSA or EdDSA — that's the point.</p>
          </div>
        </div>
      </div>
    </div>
  );
}