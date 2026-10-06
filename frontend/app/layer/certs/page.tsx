"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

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
    setMsg(`Certificate issued for ${domain}`);
    load();
  };

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 04 · CA</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice CA</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Real X.509 issuance, each certificate paired with a separate ML-DSA-65 attestation. The certificate stays classical; the attestation carries the post-quantum signature.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Issued" value={String(issued.length)} />
          <Stat label="Validity" value={`${days} D`} />
          <Stat label="Attestation" value="ML-DSA-65" />
          <Stat label="Root signature" value="ECDSA P-256" />
        </div>

        <div className="mt-6 space-y-4">
          {msg && <div className="panel-2 px-4 py-3 text-sm leading-6 text-lattice-muted">{msg}</div>}

          <div className="grid gap-4 lg:grid-cols-3">
            <section className="panel p-6 lg:col-span-2">
              <div className="eyebrow">Issuance</div>
              <h2 className="mt-1.5 text-base font-semibold">Issue a certificate</h2>
              <form onSubmit={issue} className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end">
                <div className="flex-1">
                  <label className="eyebrow mb-2 block">Common name</label>
                  <input
                    type="text"
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    required
                    placeholder="api.yourcompany.com"
                    className="field"
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">Days valid</label>
                  <input
                    type="number"
                    value={days}
                    onChange={(e) => setDays(Number(e.target.value))}
                    min={1}
                    max={365}
                    title="Days valid"
                    className="field w-24 text-center"
                  />
                </div>
                <button type="submit" className="btn btn-primary">Issue</button>
              </form>

              {cert && (
                <div className="panel-2 mt-5 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <span className="tnum text-sm">Serial {cert.certificate_id}</span>
                    <span className="pill pill-ok">ACTIVE</span>
                  </div>
                  <div className="mt-2">
                    <KV label="Subject" value={`CN=${cert.domain}`} />
                    <KV label="Signature algorithm" value={cert.algorithm} />
                    <KV label="Valid until" value={new Date(cert.not_after).toLocaleDateString()} />
                    <KV label="Key usage" value="digitalSignature, keyEncipherment" />
                  </div>
                </div>
              )}
            </section>

            <section className="panel p-6">
              <div className="eyebrow">Root of trust</div>
              <h2 className="mt-1.5 text-base font-semibold">Root CA</h2>
              {caInfo ? (
                <div className="mt-4">
                  <KV label="Subject" value={caInfo.subject} />
                  <KV label="Signature" value={caInfo.algorithm} tone="text-lattice-cyan" />
                  <div className="panel-2 mt-4 p-3">
                    <div className="eyebrow">Public key · root</div>
                    <div className="tnum mt-2 break-all text-[11px] leading-4 text-lattice-cyan">{caInfo.public_key}</div>
                  </div>
                </div>
              ) : (
                <div className="mt-4">
                  <p className="text-sm text-lattice-dim">Root details are fetched on demand.</p>
                  <button onClick={load} className="btn btn-ghost mt-4 text-xs px-3.5 py-2">Load CA info</button>
                </div>
              )}
            </section>
          </div>

          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Inventory</div>
                <h2 className="mt-1.5 text-base font-semibold">Issued certificates</h2>
              </div>
              <button onClick={load} className="btn btn-ghost text-xs px-3.5 py-2">Refresh</button>
            </div>

            {issued.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Domain</th>
                      <th className="first:pl-0 last:pr-0">Serial</th>
                      <th className="first:pl-0 last:pr-0">Signature</th>
                      <th className="first:pl-0 last:pr-0 text-right">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {issued.map((c) => (
                      <tr key={c.certificate_id}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{c.domain}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">#{c.certificate_id}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{c.algorithm}</td>
                        <td className="first:pl-0 last:pr-0 text-right">
                          <span className="pill pill-ok">{c.expiry ? "VALID" : "ACTIVE"}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-5 text-sm text-lattice-dim">No certificates issued yet.</p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
