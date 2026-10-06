import Link from "next/link";

const LAYERS = [
  {
    n: "01",
    name: "Lattice SDK",
    desc: "ML-DSA-65 signing, ML-KEM-768 encapsulation and PQC-bound JWTs — one import makes the codebase quantum-safe.",
    href: "/layer/sdk",
    status: "LIVE API",
    statusClass: "pill-accent",
  },
  {
    n: "02",
    name: "Lattice KMS",
    desc: "Key creation, signing, rotation and revocation. Private material sealed at rest and addressed by ID, never exported.",
    href: "/layer/keys",
    status: "SEALED",
    statusClass: "pill-ok",
  },
  {
    n: "03",
    name: "Lattice Proxy",
    desc: "Registry for domains configured for hybrid X25519MLKEM768 TLS. Register once, point DNS, no code change.",
    href: "/layer/proxy",
    status: "REGISTRY",
    statusClass: "",
  },
  {
    n: "04",
    name: "Lattice CA",
    desc: "Real X.509 issuance with a separate ML-DSA-65 attestation minted beside every certificate.",
    href: "/layer/certs",
    status: "ISSUING",
    statusClass: "pill-ok",
  },
  {
    n: "05",
    name: "Lattice Zero Trust",
    desc: "ML-DSA-65 workload identity, signed policy decisions and ML-KEM-768 session derivation. Denies on error.",
    href: "/layer/zerotrust",
    status: "FAIL CLOSED",
    statusClass: "pill-ok",
  },
  {
    n: "06",
    name: "Lattice Agility",
    desc: "Migration sequencing from classical to post-quantum — one control plane flips an approved suite.",
    href: "/layer/agility",
    status: "POLICY PLANE",
    statusClass: "",
  },
];

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="panel p-4">
      <div className="eyebrow">{label}</div>
      <div className="tnum mt-2 text-lg text-lattice-text">{value}</div>
    </div>
  );
}

export default function LayerPage() {
  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/dashboard" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← Dashboard
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Product surface</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">The Lattice Layer</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Six products that move an existing stack to NIST-approved post-quantum cryptography — most with zero code change.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Layers" value="06" />
          <Stat label="Backend tests" value="235" />
          <Stat label="API routes" value="61" />
          <Stat label="FIPS" value="203 / 204" />
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {LAYERS.map((l, i) => (
            <Link
              key={l.href}
              href={l.href}
              className="panel panel-hover group flex flex-col p-5 fade-up"
              style={{ animationDelay: `${i * 60}ms` }}
            >
              <div className="flex items-center justify-between gap-3">
                <span className="eyebrow tnum">Layer {l.n}</span>
                <span className={`pill ${l.statusClass}`}>{l.status}</span>
              </div>
              <h2 className="mt-4 text-base font-semibold">{l.name}</h2>
              <p className="mt-2 text-sm leading-6 text-lattice-muted">{l.desc}</p>
              <div className="mt-5 flex items-center justify-between border-t border-lattice-line pt-4">
                <span className="tnum text-xs text-lattice-dim">{l.href}</span>
                <span className="text-xs text-lattice-dim transition-colors group-hover:text-lattice-text">
                  Open →
                </span>
              </div>
            </Link>
          ))}
        </div>

        <p className="mt-10 text-xs leading-5 text-lattice-dim">
          Every layer reports what it proves and what it does not. Lattice never claims protection it has not demonstrated.
        </p>
      </div>
    </div>
  );
}
