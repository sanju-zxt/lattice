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

  const kemMatch = encap && decap ? encap.shared_secret === decap.shared_secret : null;

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 01 · SDK</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice SDK</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Post-quantum primitives over the API — keygen, sign, verify, encapsulate, decapsulate. Real ML-DSA-65 and ML-KEM-768, live.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Signing key" value={keyPair ? "READY" : "—"} tone={keyPair ? "text-lattice-text" : "text-lattice-dim"} />
          <Stat label="KEM key" value={kemPair ? "READY" : "—"} tone={kemPair ? "text-lattice-text" : "text-lattice-dim"} />
          <Stat
            label="Signature"
            value={verifyResult ? (verifyResult.valid ? "VALID" : "INVALID") : "—"}
            tone={verifyResult ? (verifyResult.valid ? "text-lattice-ok" : "text-lattice-crit") : "text-lattice-dim"}
          />
          <Stat
            label="Shared secret"
            value={kemMatch === null ? "—" : kemMatch ? "MATCH" : "MISMATCH"}
            tone={kemMatch === null ? "text-lattice-dim" : kemMatch ? "text-lattice-ok" : "text-lattice-crit"}
          />
        </div>

        <div className="mt-6 space-y-4">
          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Section A · Signing</div>
                <h2 className="mt-1.5 text-base font-semibold">ML-DSA-65 key pair and signatures</h2>
              </div>
              <button onClick={() => keygen("signing")} disabled={!!busy} className="btn btn-ghost text-xs px-3.5 py-2">
                {busy === "signing" ? "Generating…" : keyPair ? "Generate new key pair" : "Generate key pair"}
              </button>
            </div>

            {keyPair ? (
              <div className="mt-5 space-y-4">
                <div className="panel-2 p-4">
                  <div className="eyebrow">Public key · {keyPair.algorithm}</div>
                  <div className="tnum mt-2 break-all text-xs text-lattice-cyan">{keyPair.public_key}</div>
                </div>
                <div className="panel-2 p-4">
                  <div className="eyebrow">Secret key</div>
                  <div className="tnum mt-2 break-all text-xs text-lattice-muted">{keyPair.secret_key}</div>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                  <input
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Message to sign"
                    className="field flex-1"
                  />
                  <button onClick={sign} className="btn btn-primary">Sign &amp; verify</button>
                </div>

                {signResult && (
                  <div className="panel-2 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="eyebrow">Signature · {signResult.algorithm}</div>
                      {verifyResult && (
                        <span className={`pill ${verifyResult.valid ? "pill-ok" : "pill-crit"}`}>
                          {verifyResult.valid ? "VALID" : "INVALID"}
                        </span>
                      )}
                    </div>
                    <div className="tnum mt-2 break-all text-xs text-lattice-muted">{signResult.signature}</div>
                  </div>
                )}
              </div>
            ) : (
              <p className="mt-4 text-sm text-lattice-dim">
                No signing key in this session. Generate one to sign a message.
              </p>
            )}
          </section>

          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Section B · Encapsulation</div>
                <h2 className="mt-1.5 text-base font-semibold">ML-KEM-768 key pair and shared secrets</h2>
              </div>
              <button onClick={() => keygen("kem")} disabled={!!busy} className="btn btn-ghost text-xs px-3.5 py-2">
                {busy === "kem" ? "Generating…" : kemPair ? "Generate new key pair" : "Generate key pair"}
              </button>
            </div>

            {kemPair ? (
              <div className="mt-5 space-y-4">
                <div className="panel-2 p-4">
                  <div className="eyebrow">Public key · {kemPair.algorithm}</div>
                  <div className="tnum mt-2 break-all text-xs text-lattice-cyan">{kemPair.public_key}</div>
                </div>

                <button onClick={encapsulate} className="btn btn-primary">Encapsulate shared secret</button>

                {encap && (
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Ciphertext</div>
                    <div className="tnum mt-2 break-all text-xs text-lattice-muted">{encap.ciphertext}</div>
                    <button onClick={decapsulate} className="btn btn-ghost mt-4">Decapsulate</button>
                  </div>
                )}

                {decap && (
                  <div className="panel-2 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="eyebrow">Shared secret · recipient</div>
                      <span className={`pill ${kemMatch ? "pill-ok" : "pill-crit"}`}>
                        {kemMatch ? "MATCH" : "MISMATCH"}
                      </span>
                    </div>
                    <div className="tnum mt-2 break-all text-xs text-lattice-ok">{decap.shared_secret}</div>
                  </div>
                )}
              </div>
            ) : (
              <p className="mt-4 text-sm text-lattice-dim">
                No KEM key in this session. Generate one to encapsulate a shared secret.
              </p>
            )}
          </section>
        </div>

        <p className="mt-8 text-xs leading-5 text-lattice-dim">
          In production the Lattice SDK ships as a Python package wrapping liboqs (FIPS 203/204). This playground talks to the same primitives over the API.
        </p>
      </div>
    </div>
  );
}
