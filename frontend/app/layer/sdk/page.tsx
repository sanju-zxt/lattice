"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function SdkPage() {
  const [keyPair, setKeyPair] = useState<any>(null);
  const [message, setMessage] = useState("Hello from the quantum world");
  const [signResult, setSignResult] = useState<any>(null);
  const [verifyResult, setVerifyResult] = useState<any>(null);
  const [kemPair, setKemPair] = useState<any>(null);
  const [encap, setEncap] = useState<any>(null);
  const [decap, setDecap] = useState<any>(null);
  const [busy, setBusy] = useState("");

  const keygen = async (type: string) => {
    setBusy(type); setSignResult(null); setVerifyResult(null);
    const { data } = await api.post("/sdk/keygen", { key_type: type });
    if (type === "kem") setKemPair(data); else setKeyPair(data);
    setBusy("");
  };

  const sign = async () => {
    const { data } = await api.post("/sdk/sign", { secret_key: keyPair.secret_key, message });
    setSignResult(data);
    const v = await api.post("/sdk/verify", { public_key: keyPair.public_key, message, signature: data.signature });
    setVerifyResult(v.data);
  };

  const encapsulate = async () => {
    const { data } = await api.post("/sdk/encapsulate", { public_key: kemPair.public_key });
    setEncap(data);
  };

  const decapsulate = async () => {
    const { data } = await api.post("/sdk/decapsulate", { secret_key: kemPair.secret_key, ciphertext: encap.ciphertext });
    setDecap(data);
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🧩 Lattice SDK</h1>
        <p className="text-gray-400 mb-8">Post-quantum primitives — keygen, sign, verify, KEM, encrypt. A live playground wired to the API (ML-DSA-65 / ML-KEM-768).</p>

        {/* Signing keygen */}
        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-6">
          <h2 className="text-lg font-bold mb-4">Section A — Signing (ML-DSA-65)</h2>
          <button onClick={() => keygen("signing")} disabled={!!busy}
            className="bg-[#7C3AED] text-white font-bold px-5 py-2.5 rounded-lg hover:bg-[#6D28D9] disabled:opacity-50 mb-4">
            {busy === "signing" ? "Generating…" : (keyPair ? "Generate new signing key" : "Generate signing key pair")}
          </button>
          {keyPair && (
            <div className="space-y-3">
              <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4">
                <div className="text-xs text-gray-500 mb-1">Public key · {keyPair.algorithm}</div>
                <div className="font-mono text-xs text-[#00D4FF] break-all">{keyPair.public_key}</div>
              </div>
              <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4">
                <div className="text-xs text-gray-500 mb-1">Secret key</div>
                <div className="font-mono text-xs text-purple-400 break-all">{keyPair.secret_key}</div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input value={message} onChange={(e) => setMessage(e.target.value)}
                  className="bg-[#080C18] border border-gray-700 rounded-lg px-4 py-2 text-sm focus:border-[#00D4FF] focus:outline-none" />
                <button onClick={sign} className="bg-[#00D4FF] text-[#080C18] font-bold rounded-lg px-4 py-2 text-sm hover:bg-[#00B8D9]">
                  Sign & verify
                </button>
              </div>
              {signResult && (
                <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4">
                  <div className="text-xs text-gray-500 mb-1">Signature ({signResult.algorithm})</div>
                  <div className="font-mono text-xs break-all">{signResult.signature}</div>
                  {verifyResult && (
                    <div className={`mt-3 text-sm font-bold ${verifyResult.valid ? "text-[#00FF88]" : "text-[#FF4444]"}`}>
                      {verifyResult.valid ? "✓ Signature VALID" : "✗ Signature INVALID"}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* KEM */}
        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
          <h2 className="text-lg font-bold mb-4">Section B — Key Encapsulation (ML-KEM-768)</h2>
          <button onClick={() => keygen("kem")} disabled={!!busy}
            className="bg-[#00D4FF] text-[#080C18] font-bold px-5 py-2.5 rounded-lg hover:bg-[#00B8D9] disabled:opacity-50 mb-4">
            {busy === "kem" ? "Generating…" : (kemPair ? "Generate new KEM key" : "Generate KEM key pair")}
          </button>
          {kemPair && (
            <div className="space-y-3">
              <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4">
                <div className="text-xs text-gray-500 mb-1">Public key · {kemPair.algorithm}</div>
                <div className="font-mono text-xs break-all">{kemPair.public_key}</div>
              </div>
              <button onClick={encapsulate} className="bg-[#080C18] border border-[#00D4FF] text-[#00D4FF] rounded-lg px-4 py-2 text-sm hover:bg-[#00D4FF]/10">
                Encapsulate shared secret
              </button>
              {encap && (
                <div className="bg-[#080C18] border border-gray-800 rounded-lg p-4">
                  <div className="text-xs text-gray-500 mb-1">Ciphertext</div>
                  <div className="font-mono text-xs break-all">{encap.ciphertext}</div>
                  <button onClick={decapsulate} className="mt-3 bg-[#080C18] border border-[#7C3AED] text-[#7C3AED] rounded-lg px-4 py-2 text-sm hover:bg-[#7C3AED]/10">
                    Decapsulate
                  </button>
                </div>
              )}
              {decap && (
                <div className="bg-[#080C18] border border-[#00FF88]/40 rounded-lg p-4">
                  <div className="text-xs text-gray-500 mb-1">Shared secret (recipient)</div>
                  <div className="font-mono text-xs text-[#00FF88] break-all">{decap.shared_secret}</div>
                  <div className={`text-xs mt-1 ${encap?.shared_secret === decap.shared_secret ? "text-[#00FF88]" : "text-[#FF4444]"}`}>
                    {encap?.shared_secret === decap.shared_secret ? "✓ Both parties hold the same secret" : "✗ Mismatch"}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <p className="text-xs text-gray-600 mt-6">
          In production the Lattice SDK ships as a Python package wrapping liboqs (FIPS 203/204). This playground talks to the same primitives over the API.
        </p>
      </div>
    </div>
  );
}