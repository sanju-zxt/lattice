"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

const LAYER = {
  number: "01",
  name: "Lattice SDK",
  tagline: "Post-quantum primitives over the API — keygen, sign, verify, encapsulate, decrypt, JWT.",
  description:
    "Real ML-DSA-65 and ML-KEM-768 primitives exposed over a thin REST layer. One import makes the codebase quantum-safe — no crypto expertise required. This playground talks to the same library the Python SDK wraps.",
  status: "LIVE API",
  statusClass: "pill-accent",
  href: "/layer/sdk",
};

const ENDPOINTS = [
  { method: "POST", path: "/sdk/keygen", summary: "Generate a signing or KEM key pair", live: true },
  { method: "POST", path: "/sdk/sign", summary: "Sign a message with an ML-DSA-65 secret key", live: true },
  { method: "POST", path: "/sdk/verify", summary: "Verify an ML-DSA-65 signature", live: true },
  { method: "POST", path: "/sdk/encapsulate", summary: "Encapsulate a shared secret to an ML-KEM-768 public key", live: true },
  { method: "POST", path: "/sdk/decapsulate", summary: "Decapsulate a shared secret with an ML-KEM-768 secret key", live: true },
  { method: "POST", path: "/sdk/encrypt", summary: "Encrypt data with a shared secret (AES-GCM)", live: true },
  { method: "POST", path: "/sdk/decrypt", summary: "Decrypt data with a shared secret", live: true },
  { method: "POST", path: "/sdk/jwt/sign", summary: "Sign a JWT with an ML-DSA-65 secret key", live: true },
  { method: "POST", path: "/sdk/jwt/verify", summary: "Verify an ML-DSA-65 signed JWT", live: true },
];

const CONFIG_TEMPLATES = {
  yaml: `# lattice-sdk configuration
# Install: pip install lattice-sdk
# Docs: https://lattice.security/docs/sdk

sdk:
  # Default algorithm for keygen: "signing" (ML-DSA-65) or "kem" (ML-KEM-768)
  default_key_type: "signing"

  # Default audience for JWT claims
  jwt_audience: "lattice"

  # Network settings
  base_url: "https://lattice-api-kl55.onrender.com"
  timeout_seconds: 30

  # Key storage (optional) — if omitted, keys are returned to caller only
  key_store:
    type: "memory"  # or "file", "vault"
    path: "~/.lattice/keys"
`,
  json: `{
  "sdk": {
    "default_key_type": "signing",
    "jwt_audience": "lattice",
    "base_url": "https://lattice-api-kl55.onrender.com",
    "timeout_seconds": 30,
    "key_store": {
      "type": "memory",
      "path": "~/.lattice/keys"
    }
  }
}`,
};

const DEPLOY_GUIDE = [
  {
    step: 1,
    title: "Install the SDK",
    description: "Install the Python package from PyPI (or vendor the source).",
    code: `pip install lattice-sdk`,
    lang: "bash",
  },
  {
    step: 2,
    title: "Configure the client",
    description: "Set the API base URL and optional timeout. Keys are returned to you — Lattice never sees private material.",
    code: `from lattice_sdk import LatticeClient

client = LatticeClient(
    base_url="https://lattice-api-kl55.onrender.com",
    timeout=30,
)`,
    lang: "python",
  },
  {
    step: 3,
    title: "Generate a signing key",
    description: "Creates an ML-DSA-65 key pair. The secret key is returned once — store it securely.",
    code: `key_pair = client.keygen("signing")
print(key_pair.public_key)   # share this
print(key_pair.secret_key)   # KEEP SECRET`,
    lang: "python",
  },
  {
    step: 4,
    title: "Sign and verify",
    description: "Sign messages and verify signatures. All operations are post-quantum.",
    code: `message = b"deploy:v1.2.3"
sig = client.sign(key_pair.secret_key, message)
valid = client.verify(key_pair.public_key, message, sig)
assert valid == True`,
    lang: "python",
  },
  {
    step: 5,
    title: "Encrypt with KEM (hybrid)",
    description: "Use ML-KEM-768 for key encapsulation, then AES-GCM for data.",
    code: `kem = client.keygen("kem")
encap = client.encapsulate(kem.public_key)
# encap.shared_secret is 32 bytes — use with AES-GCM
ciphertext = client.encrypt(encap.shared_secret, b"sensitive data")`,
    lang: "python",
  },
];

function Stat({ label, value, tone = "text-lattice-text" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="panel p-4">
      <div className="eyebrow">{label}</div>
      <div className={`tnum mt-2 text-lg ${tone}`}>{value}</div>
    </div>
  );
}

function EndpointRow({ ep }: { ep: typeof ENDPOINTS[0] }) {
  const swaggerUrl = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/docs#/sdk`;
  return (
    <tr className="border-b border-lattice-line last:border-b-0">
      <td className="first:pl-0 last:pr-0 py-3">
        <span className={`pill ${ep.method === "POST" ? "pill-accent" : ""} text-xs`}>{ep.method}</span>
      </td>
      <td className="first:pl-0 last:pr-0 py-3 font-mono text-sm text-lattice-text">{ep.path}</td>
      <td className="first:pl-0 last:pr-0 py-3 text-sm text-lattice-muted">{ep.summary}</td>
      <td className="first:pl-0 last:pr-0 py-3 text-right">
        <a
          href={swaggerUrl}
          target="_blank"
          rel="noreferrer"
          className="btn btn-ghost text-xs px-3 py-1.5"
        >
          Try it
        </a>
      </td>
    </tr>
  );
}

function DeployStep({ step }: typeof DEPLOY_GUIDE[0]) {
  return (
    <div className="panel p-5 relative">
      <div className="absolute -top-3 left-5 w-6 h-6 rounded-full bg-lattice-cyan text-lattice-bg grid place-items-center text-xs font-bold tnum">
        {step.step}
      </div>
      <div className="mt-4">
        <h3 className="font-semibold text-base">{step.title}</h3>
        <p className="mt-1 text-sm text-lattice-muted">{step.description}</p>
        <pre className="mt-3 panel-2 rounded p-3 overflow-x-auto text-xs"><code className={step.lang}>{step.code.trim()}</code></pre>
      </div>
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
  const [configFormat, setConfigFormat] = useState<"yaml" | "json">("yaml");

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

        {/* HERO */}
        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer {LAYER.number} · SDK</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-semibold tracking-tight">{LAYER.name}</h1>
            <span className={`pill ${LAYER.statusClass}`}>{LAYER.status}</span>
          </div>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-lattice-muted">{LAYER.description}</p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">{LAYER.tagline}</p>
        </header>

        {/* LIVE PLAYGROUND */}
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

        {/* API EXPLORER */}
        <section className="mt-10 fade-up">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="eyebrow">API Explorer</div>
              <h2 className="mt-1.5 text-base font-semibold">REST endpoints</h2>
            </div>
            <a
              href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/docs#/sdk`}
              target="_blank"
              rel="noreferrer"
              className="btn btn-ghost text-xs px-3.5 py-2"
            >
              Open full Swagger →
            </a>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="tbl">
              <thead>
                <tr>
                  <th className="first:pl-0 last:pr-0">Method</th>
                  <th className="first:pl-0 last:pr-0">Path</th>
                  <th className="first:pl-0 last:pr-0">Description</th>
                  <th className="first:pl-0 last:pr-0 text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {ENDPOINTS.map((ep, i) => (
                  <EndpointRow key={i} ep={ep} />
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* CONFIG GENERATOR */}
        <section className="mt-10 fade-up">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="eyebrow">Config Generator</div>
              <h2 className="mt-1.5 text-base font-semibold">Deployment configuration</h2>
            </div>
            <div className="flex gap-2">
              {(["yaml", "json"] as const).map((fmt) => (
                <button
                  key={fmt}
                  onClick={() => setConfigFormat(fmt)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    configFormat === fmt
                      ? "border-lattice-cyan/60 bg-lattice-cyan/10 text-lattice-cyan"
                      : "border-lattice-line text-lattice-muted hover:border-lattice-lineStrong hover:text-lattice-text"
                  }`}
                >
                  {fmt.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-4 panel-2 p-4 relative">
            <pre className="text-xs overflow-x-auto"><code>{CONFIG_TEMPLATES[configFormat].trim()}</code></pre>
            <button
              onClick={() => navigator.clipboard.writeText(CONFIG_TEMPLATES[configFormat])}
              className="absolute top-4 right-4 btn btn-ghost text-xs px-3 py-1"
            >
              Copy
            </button>
          </div>
        </section>

        {/* DEPLOY GUIDE */}
        <section className="mt-10 fade-up">
          <div className="eyebrow">Deploy Guide</div>
          <h2 className="mt-1.5 text-base font-semibold">From zero to quantum-safe in 5 steps</h2>
          <div className="mt-6 space-y-5">
            {DEPLOY_GUIDE.map((step) => (
              <DeployStep key={step.step} step={step} />
            ))}
          </div>
        </section>

        <p className="mt-10 text-xs leading-5 text-lattice-dim">
          In production the Lattice SDK ships as a Python package wrapping liboqs (FIPS 203/204). This playground talks to the same primitives over the API.
        </p>
      </div>
    </div>
  );
}