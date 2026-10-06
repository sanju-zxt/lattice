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

function Stat({ label, value, tone = "text-lattice-text" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="panel p-4">
      <div className="eyebrow">{label}</div>
      <div className={`tnum mt-2 text-lg ${tone}`}>{value}</div>
    </div>
  );
}

function KV({ label, value, tone = "text-lattice-text" }: { label: string; value: any; tone?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-lattice-line py-3 last:border-b-0">
      <span className="eyebrow">{label}</span>
      <span className={`tnum break-all text-right text-sm ${tone}`}>{value}</span>
    </div>
  );
}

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

  const proofCount = services.reduce((n, s) => n + (s.attestation_count || 0), 0);

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 05 · Zero Trust</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice Zero Trust</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Post-quantum workload identity. Enrolling generates a real ML-DSA-65 identity key and an ML-KEM-768 session key; policy denies any credential signed by an algorithm Shor breaks.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Enrolled" value={String(services.length)} />
          <Stat label="Proofs issued" value={String(proofCount)} />
          <Stat label="Identity" value={policy?.identity_algorithm ?? "—"} tone={policy ? "text-lattice-text" : "text-lattice-dim"} />
          <Stat label="Session keys" value={policy?.session_key_algorithm ?? "—"} tone={policy ? "text-lattice-text" : "text-lattice-dim"} />
        </div>

        <div className="mt-6 space-y-4">
          {msg && <div className="panel-2 px-4 py-3 text-sm leading-6 text-lattice-muted">{msg}</div>}

          <section className="panel p-6">
            <div className="eyebrow">Enrollment</div>
            <h2 className="mt-1.5 text-base font-semibold">Enroll a service</h2>
            <div className="mt-5 flex flex-col gap-3 sm:flex-row">
              <input
                value={service}
                onChange={(e) => setService(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && enroll()}
                placeholder="billing-api.internal"
                className="field flex-1"
              />
              <button onClick={enroll} disabled={busy} className="btn btn-primary">
                {busy ? "Enrolling…" : "Enroll"}
              </button>
            </div>
          </section>

          <section className="panel p-6">
            <div className="eyebrow">Inventory</div>
            <h2 className="mt-1.5 text-base font-semibold">Enrolled services</h2>

            {services.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Service</th>
                      <th className="first:pl-0 last:pr-0">Identity</th>
                      <th className="first:pl-0 last:pr-0">Session</th>
                      <th className="first:pl-0 last:pr-0">Bits</th>
                      <th className="first:pl-0 last:pr-0">Proofs</th>
                      <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {services.map((s) => (
                      <tr key={s.service_name}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{s.service_name}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{s.identity_algorithm}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{s.session_algorithm}</td>
                        <td className="first:pl-0 last:pr-0 tnum">{s.post_quantum_effective_bits}</td>
                        <td className="first:pl-0 last:pr-0 tnum">{s.attestation_count}</td>
                        <td className="first:pl-0 last:pr-0 text-right whitespace-nowrap">
                          <div className="inline-flex gap-3 text-xs">
                            <button
                              onClick={() => attest(s.service_name)}
                              className="text-lattice-muted transition-colors hover:text-lattice-cyan hover:underline underline-offset-4"
                            >
                              Attest
                            </button>
                            <button
                              onClick={() => remove(s.service_name)}
                              className="text-lattice-muted transition-colors hover:text-lattice-crit hover:underline underline-offset-4"
                            >
                              Remove
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-5 text-sm text-lattice-dim">No services enrolled.</p>
            )}
          </section>

          <div className="grid gap-4 lg:grid-cols-2">
            <section className="panel p-6">
              <div className="eyebrow">Authority</div>
              <h2 className="mt-1.5 text-base font-semibold">Identity policy</h2>
              <div className="mt-4">
                <KV label="Auth primitive" value={policy?.identity_algorithm ?? "…"} />
                <KV label="Handshake ciphers" value={(policy?.handshake_suites ?? []).join(", ") || "…"} />
                <KV label="Session keys" value={policy?.session_key_algorithm ?? "…"} />
                <KV label="Classical fallback" value={policy?.classical_fallback ?? "…"} />
                <KV label="Proof lifetime" value={policy ? `${policy.token_lifetime_seconds}s` : "…"} />
              </div>
              <p className="mt-4 text-xs leading-5 text-lattice-dim">
                Refused: {(policy?.refused_algorithms ?? []).join(", ") || "…"}
              </p>
            </section>

            <section className="panel p-6">
              <div className="eyebrow">Policy probe</div>
              <h2 className="mt-1.5 text-base font-semibold">Try the policy engine</h2>
              <p className="mt-2 text-xs leading-5 text-lattice-dim">
                Ask the authority what it would do with a given signature algorithm.
              </p>
              <div className="mt-4 flex flex-col gap-3 sm:flex-row">
                <input
                  value={probe}
                  onChange={(e) => setProbe(e.target.value)}
                  className="field flex-1 font-mono"
                />
                <button onClick={checkPolicy} className="btn btn-primary">Check</button>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
