"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

type Service = {
  service_name: string;
  status: string;
  identity_algorithm: string;
  session_algorithm: string;
  post_quantum_effective_bits: number | null;
  attestation_count: number;
  enrolled_at: string | null;
  last_attested_at: string | null;
  in_process: boolean;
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

type AuditEvent = {
  id: string;
  service_name: string | null;
  event: string;
  outcome: string;
  actor: string | null;
  resource: string | null;
  detail: string | null;
  created_at: string | null;
};

type Proof = {
  service_name: string;
  audience: string;
  algorithm: string;
  payload: string;
  signature: string;
  expires_at: string;
};

type AccessResult = {
  resource: string;
  access: string;
  allowed: boolean;
  verdict: string;
  reasons: string[];
  signature_valid?: boolean | null;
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

// The backend stamps naive UTC; append Z so the browser converts to local time.
function fmtWhen(iso: string | null | undefined): string {
  if (!iso) return "never";
  const normalised = /[zZ]$|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`;
  const d = new Date(normalised);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString();
}

function outcomeTone(outcome: string): string {
  if (outcome === "denied") return "pill-crit";
  if (outcome === "revoked") return "pill-warn";
  if (outcome === "allowed" || outcome === "granted") return "pill-ok";
  return "pill-accent";
}

export default function ZeroTrustPage() {
  const [service, setService] = useState("");
  const [services, setServices] = useState<Service[]>([]);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [probe, setProbe] = useState("RSA");

  const [proof, setProof] = useState<Proof | null>(null);
  const [resource, setResource] = useState("ledger.write");
  const [tamper, setTamper] = useState(false);
  const [access, setAccess] = useState<AccessResult | null>(null);
  const [gateBusy, setGateBusy] = useState(false);

  const load = async () => {
    try {
      const [s, p, a] = await Promise.all([
        api.get("/zerotrust/services"),
        api.get("/zerotrust/policy"),
        api.get("/zerotrust/audit", { params: { limit: 25 } }),
      ]);
      setServices(s.data.service_details ?? []);
      setPolicy(p.data);
      setAudit(a.data.events ?? []);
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
      if (proof?.service_name === name) { setProof(null); setAccess(null); }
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
      setProof(tok);
      setAccess(null);
      setTamper(false);
      setMsg(
        `Proof for ${name}: ${tok.algorithm}, ${tok.signature_bytes} bytes, valid until ` +
        `${fmtWhen(tok.expires_at)}. Verification: ${verdict.verdict.toUpperCase()} ` +
        `(signature_valid=${verdict.signature_valid}).`
      );
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  const revoke = async (name: string) => {
    try {
      const { data } = await api.post(`/zerotrust/services/${encodeURIComponent(name)}/revoke`);
      setAccess(null);
      setMsg(`${name} revoked. ${data.effect}.`);
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  const reinstate = async (name: string) => {
    try {
      await api.post(`/zerotrust/services/${encodeURIComponent(name)}/reinstate`);
      setAccess(null);
      setMsg(`${name} reinstated with its original keys.`);
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    }
  };

  const requestAccess = async () => {
    if (!proof) {
      setMsg("Attest a service first — the gate only accepts a real ML-DSA-65 proof.");
      return;
    }
    setGateBusy(true);
    setAccess(null);
    try {
      let signature = proof.signature;
      if (tamper) {
        // Genuinely corrupt one byte before sending, so the denial that comes
        // back is the verifier rejecting this request, not a mocked response.
        const raw = Uint8Array.from(atob(signature), (c) => c.charCodeAt(0));
        raw[0] ^= 0xff;
        let corrupted = "";
        raw.forEach((b) => { corrupted += String.fromCharCode(b); });
        signature = btoa(corrupted);
      }
      const { data } = await api.post("/zerotrust/access", {
        service_name: proof.service_name,
        resource: resource.trim() || "ledger.write",
        payload: proof.payload,
        signature,
        algorithm: proof.algorithm,
        audience: proof.audience,
      });
      setAccess(data);
      setMsg(
        data.access === "granted"
          ? `Access to ${data.resource} granted for ${proof.service_name}. Decision recorded in the audit trail.`
          : `Access to ${data.resource} denied for ${proof.service_name}: ${data.reasons?.[0] ?? "policy decision"}`
      );
      await load();
    } catch (e: any) {
      setMsg(e?.response?.data?.detail ?? e.message);
    } finally {
      setGateBusy(false);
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
  const revokedCount = services.filter((s) => s.status === "revoked").length;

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
            Post-quantum workload identity. Enrolling generates a real ML-DSA-65 identity key and an ML-KEM-768 session key; policy denies any credential signed by an algorithm Shor breaks. Revocations persist across restarts, and every attestation, revocation and access decision is written to an audit trail.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Enrolled" value={String(services.length)} />
          <Stat label="Revoked" value={String(revokedCount)} tone={revokedCount ? "text-lattice-warn" : "text-lattice-text"} />
          <Stat label="Proofs issued" value={String(proofCount)} />
          <Stat label="Identity" value={policy?.identity_algorithm ?? "—"} tone={policy ? "text-lattice-text" : "text-lattice-dim"} />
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
            <p className="mt-1 text-xs leading-5 text-lattice-dim">
              Status and attestation metadata are read from the database, so they survive a restart.
            </p>

            {services.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Service</th>
                      <th className="first:pl-0 last:pr-0">Status</th>
                      <th className="first:pl-0 last:pr-0">Identity</th>
                      <th className="first:pl-0 last:pr-0">Proofs</th>
                      <th className="first:pl-0 last:pr-0">Last attested</th>
                      <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {services.map((s) => (
                      <tr key={s.service_name}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{s.service_name}</td>
                        <td className="first:pl-0 last:pr-0">
                          <span className={`pill ${s.status === "active" ? "pill-ok" : "pill-crit"}`}>{s.status}</span>
                        </td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{s.identity_algorithm}</td>
                        <td className="first:pl-0 last:pr-0 tnum">{s.attestation_count}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{fmtWhen(s.last_attested_at)}</td>
                        <td className="first:pl-0 last:pr-0 text-right whitespace-nowrap">
                          <div className="inline-flex gap-3 text-xs">
                            {s.status === "active" ? (
                              <button
                                onClick={() => attest(s.service_name)}
                                className="text-lattice-muted transition-colors hover:text-lattice-cyan hover:underline underline-offset-4"
                              >
                                Attest
                              </button>
                            ) : (
                              <button
                                onClick={() => reinstate(s.service_name)}
                                className="text-lattice-muted transition-colors hover:text-lattice-ok hover:underline underline-offset-4"
                              >
                                Restore
                              </button>
                            )}
                            {s.status === "active" ? (
                              <button
                                onClick={() => revoke(s.service_name)}
                                className="text-lattice-muted transition-colors hover:text-lattice-warn hover:underline underline-offset-4"
                              >
                                Revoke
                              </button>
                            ) : null}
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

          <section className="panel p-6">
            <div className="eyebrow">Enforcement</div>
            <h2 className="mt-1.5 text-base font-semibold">Gated resource access</h2>
            <p className="mt-1 text-xs leading-5 text-lattice-dim">
              The gate accepts only a currently valid proof: right audience, unexpired, verified against the enrolled public key, identity neither revoked nor unenrolled. Every allow and deny is written to the audit trail below.
            </p>

            {!proof ? (
              <p className="mt-5 text-sm text-lattice-dim">
                No proof in hand. Use <span className="text-lattice-muted">Attest</span> in the inventory to mint one.
              </p>
            ) : (
              <div className="mt-5 grid gap-4 lg:grid-cols-2">
                <div className="panel-2 p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div className="eyebrow">Proof in hand</div>
                    <span className="pill pill-ok">ML-DSA-65</span>
                  </div>
                  <div className="mt-3">
                    <KV label="Service" value={proof.service_name} />
                    <KV label="Audience" value={proof.audience} />
                    <KV label="Valid until" value={fmtWhen(proof.expires_at)} />
                    <KV label="Payload" value={<span className="text-xs text-lattice-muted">{proof.payload}</span>} />
                  </div>
                  <p className="mt-3 break-all text-[11px] leading-4 text-lattice-dim">
                    signature: {proof.signature.slice(0, 48)}… ({proof.signature.length} b64 chars)
                  </p>
                </div>

                <div className="flex flex-col">
                  <label className="eyebrow mb-2 block">Protected resource</label>
                  <input
                    value={resource}
                    onChange={(e) => setResource(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && requestAccess()}
                    placeholder="ledger.write"
                    className="field font-mono"
                  />
                  <div className="mt-4 flex flex-wrap gap-3">
                    <button onClick={requestAccess} disabled={gateBusy} className="btn btn-primary">
                      {gateBusy ? "Requesting…" : "Request access"}
                    </button>
                    <button
                      onClick={() => { setTamper(!tamper); setAccess(null); }}
                      className={`btn btn-ghost ${tamper ? "text-lattice-crit" : ""}`}
                    >
                      {tamper ? "Signature will be tampered" : "Flip a signature byte"}
                    </button>
                  </div>

                  {access && (
                    <div className="panel-2 mt-4 p-4">
                      <div className="flex items-center gap-3">
                        <span className={`pill ${access.allowed ? "pill-ok" : "pill-crit"}`}>
                          {access.access === "granted" ? "GRANTED" : "DENIED"}
                        </span>
                        <span className="tnum text-xs text-lattice-muted">
                          {access.resource}
                          {access.signature_valid === false ? " · signature rejected" : ""}
                        </span>
                      </div>
                      {access.reasons?.length ? (
                        <ul className="mt-3 space-y-1.5">
                          {access.reasons.map((r) => (
                            <li key={r} className="text-xs leading-5 text-lattice-muted">— {r}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="mt-3 text-xs leading-5 text-lattice-muted">
                          Proof verified against the enrolled public key.
                        </p>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>

          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Audit trail</div>
                <h2 className="mt-1.5 text-base font-semibold">Who attested, revoked, or was denied what</h2>
              </div>
              <button onClick={load} className="btn btn-ghost text-xs px-3.5 py-2">Refresh</button>
            </div>

            {audit.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">When</th>
                      <th className="first:pl-0 last:pr-0">Event</th>
                      <th className="first:pl-0 last:pr-0">Service</th>
                      <th className="first:pl-0 last:pr-0">Resource</th>
                      <th className="first:pl-0 last:pr-0">Outcome</th>
                      <th className="first:pl-0 last:pr-0">Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {audit.map((e) => (
                      <tr key={e.id}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted whitespace-nowrap">
                          {fmtWhen(e.created_at)}
                        </td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{e.event}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">
                          {e.service_name ?? "—"}
                        </td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">
                          {e.resource ?? "—"}
                        </td>
                        <td className="first:pl-0 last:pr-0">
                          <span className={`pill ${outcomeTone(e.outcome)}`}>{e.outcome}</span>
                        </td>
                        <td className="first:pl-0 last:pr-0 max-w-xs text-xs text-lattice-dim">
                          <span className="block truncate" title={e.detail ?? ""}>{e.detail ?? "—"}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-5 text-sm text-lattice-dim">
                No audit events yet. Enrolling, attesting, revoking and requesting access all start the trail.
              </p>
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
