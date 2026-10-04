"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

type Service = {
  service_name: string;
  identity_algorithm: string;
  session_algorithm: string;
  post_quantum_effective_bits: number;
  status: string;
  attestation_count: number;
};

type Policy = {
  identity_algorithm: string;
  session_key_algorithm: string;
  handshake_suites: string[];
  classical_fallback: string;
  refused_algorithms: string[];
  token_lifetime_seconds: number;
  notes: string[];
};

export default function ZeroTrustPage() {
  const [service, setService] = useState("");
  const [services, setServices] = useState<Service[]>([]);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [probe, setProbe] = useState("RSA");

  const load = async () => {
    try {
      const [s, p] = await Promise.all([
        api.get("/zerotrust/services"),
        api.get("/zerotrust/policy"),
      ]);
      setServices(s.data.service_details ?? []);
      setPolicy(p.data);
    } catch (e: any) {
      setMsg(`Could not reach the Zero Trust authority: ${e?.response?.data?.detail ?? e.message}`);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const enroll = async () => {
    const name = service.trim();
    if (!name) { setMsg("Enter a service name"); return; }
    setBusy(true);
    try {
      const { data } = await api.post("/zerotrust/enroll", { service_name: name });
      setMsg(
        `Enrolled ${data.service_name}. Generated a real ${data.identity_algorithm} identity key and a ` +
        `${data.session_algorithm} session key: ${data.post_quantum_effective_bits} effective post-quantum bits.`
      );
      setService("");
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (name: string) => {
    try {
      await api.delete(`/zerotrust/services/${encodeURIComponent(name)}`);
      setMsg(`Removed ${name} from Zero Trust.`);
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  const attest = async (name: string) => {
    try {
      const { data: tok } = await api.post("/zerotrust/attest", { service_name: name });
      const { data: verdict } = await api.post("/zerotrust/verify", {
        service_name: tok.service_name,
        payload: tok.payload,
        signature: tok.signature,
        algorithm: tok.algorithm,
      });
      setMsg(
        `Proof for ${name}: ${tok.algorithm}, ${tok.signature_bytes} bytes. ` +
        `Verification: ${verdict.verdict.toUpperCase()} (signature_valid=${verdict.signature_valid}).`
      );
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  const checkPolicy = async () => {
    try {
      const { data } = await api.post("/zerotrust/policy/check", { algorithm: probe });
      setMsg(`${data.algorithm}: ${data.verdict.toUpperCase()}${data.reasons.length ? " - " + data.reasons[0] : ""}`);
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-4xl mx-auto">
        <Link href="/layer" className="text-[#00D4FF] text-sm mb-6 inline-block">← All Layers</Link>
        <h1 className="text-3xl font-bold mb-2">🚪 Lattice Zero Trust</h1>
        <p className="text-gray-400 mb-8">
          Post-quantum workload identity. Enrolling a service generates a real ML-DSA-65 signing key and an
          ML-KEM-768 encapsulation key; access proofs are real ML-DSA-65 signatures, and the policy engine
          denies any credential signed by an algorithm Shor&apos;s algorithm breaks.
        </p>

        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 mb-6">
          <h2 className="text-lg font-bold mb-4">Enroll a service</h2>
          <div className="flex gap-3">
            <input value={service} onChange={(e) => setService(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && enroll()}
              placeholder="billing-api.internal"
              className="flex-1 bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#FFD700] focus:outline-none" />
            <button onClick={enroll} disabled={busy}
              className="bg-[#FFD700] text-[#080C18] font-bold px-6 rounded-lg hover:bg-[#e6c200] disabled:opacity-50">
              {busy ? "Enrolling..." : "Enroll"}
            </button>
          </div>
          {msg && <p className="text-sm mt-4 text-gray-300">{msg}</p>}
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
            <h3 className="font-bold mb-4">Enrolled services</h3>
            {services.length ? (
              <div className="space-y-2">
                {services.map((s) => (
                  <div key={s.service_name} className="border border-gray-800 rounded-lg px-4 py-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="h-2 w-2 rounded-full bg-[#00FF88]" />
                        <span className="font-mono text-sm">{s.service_name}</span>
                      </div>
                      <div className="flex gap-3">
                        <button onClick={() => attest(s.service_name)} className="text-xs text-[#00D4FF] hover:underline">
                          Attest
                        </button>
                        <button onClick={() => remove(s.service_name)} className="text-xs text-[#FF4444] hover:underline">
                          Remove
                        </button>
                      </div>
                    </div>
                    <div className="text-xs text-gray-500 mt-2 font-mono">
                      {s.identity_algorithm} identity &middot; {s.session_algorithm} session &middot;{" "}
                      {s.post_quantum_effective_bits} effective bits &middot; {s.attestation_count} proofs
                    </div>
                  </div>
                ))}
              </div>
            ) : <p className="text-gray-500 text-sm">No services enrolled.</p>}
          </div>

          <div className="space-y-6">
            <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
              <h3 className="font-bold mb-4">Identity policy</h3>
              <div className="space-y-3 text-sm">
                <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <span className="text-gray-400">Auth primitive</span>
                  <span className="font-mono text-[#FFD700]">{policy?.identity_algorithm ?? "..."}</span>
                </div>
                <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <span className="text-gray-400">Handshake ciphers</span>
                  <span className="font-mono text-xs">{(policy?.handshake_suites ?? []).join(", ")}</span>
                </div>
                <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <span className="text-gray-400">Session keys</span>
                  <span className="font-mono text-[#00D4FF]">{policy?.session_key_algorithm ?? "..."}</span>
                </div>
                <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <span className="text-gray-400">Classical fallback</span>
                  <span className="font-mono text-[#FF4444]">{policy?.classical_fallback ?? "..."}</span>
                </div>
                <div className="flex justify-between border border-gray-800 rounded-lg px-4 py-3">
                  <span className="text-gray-400">Proof lifetime</span>
                  <span className="font-mono text-xs">{policy ? `${policy.token_lifetime_seconds}s` : "..."}</span>
                </div>
              </div>
              <p className="text-xs text-gray-500 mt-4">
                Refused: {(policy?.refused_algorithms ?? []).join(", ")}.
              </p>
            </div>

            <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
              <h3 className="font-bold mb-3">Try the policy engine</h3>
              <p className="text-xs text-gray-500 mb-3">
                Ask the authority what it would do with a given signature algorithm.
              </p>
              <div className="flex gap-3">
                <input value={probe} onChange={(e) => setProbe(e.target.value)}
                  className="flex-1 bg-[#080C18] border border-gray-700 rounded-lg px-4 py-2 font-mono text-sm focus:border-[#FFD700] focus:outline-none" />
                <button onClick={checkPolicy} className="bg-[#00D4FF] text-[#080C18] font-bold px-4 rounded-lg">
                  Check
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}