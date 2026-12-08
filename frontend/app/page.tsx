import Link from "next/link";

const DOCS_URL = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/docs`;
const GITHUB_URL = "https://github.com/sanju-zxt";

function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
        <path
          d="M9 1.8 16.2 9 9 16.2 1.8 9Z"
          stroke="currentColor"
          strokeWidth="1.25"
          strokeLinejoin="round"
        />
        <circle cx="9" cy="9" r="1.7" fill="currentColor" />
      </svg>
      <span className="text-[15px] font-semibold tracking-[-0.01em]">Lattice</span>
    </span>
  );
}

const steps = [
  {
    n: "01",
    title: "Enumerate",
    desc: "Certificates, negotiated suites, dependency manifests and image layers — the cryptography actually present, not what a name suggests.",
  },
  {
    n: "02",
    title: "Assess",
    desc: "Each primitive is classified by family and resolved to a strength, then measured against two specific quantum attacks: Shor and Grover.",
  },
  {
    n: "03",
    title: "Report",
    desc: "A 0–100 score where 0 is safe, a CycloneDX CBOM, a PDF, and per-finding provenance naming the detector behind every claim.",
  },
];

const layers = [
  {
    n: "01",
    name: "Lattice SDK",
    tag: "FIPS 203 · FIPS 204",
    desc: "ML-KEM-768 and ML-DSA-65 behind one import — keygen, sign, verify, encapsulate, decapsulate for any Python app.",
    href: "/layer/sdk",
  },
  {
    n: "02",
    name: "Lattice KMS",
    tag: "ML-KEM-768 · ML-DSA-65",
    desc: "Real signing and encapsulation with a lifecycle around it, sealed at rest under AES-256-GCM.",
    href: "/layer/keys",
  },
  {
    n: "03",
    name: "Lattice Proxy",
    tag: "X25519MLKEM768",
    desc: "Registry for domains configured for hybrid TLS. Termination is nginx — the build fails rather than silently serving classical TLS.",
    href: "/layer/proxy",
  },
  {
    n: "04",
    name: "Lattice CA",
    tag: "X.509 · ML-DSA-65",
    desc: "Real X.509 issuance with a separate ML-DSA-65 attestation alongside it. The certificate itself is never called post-quantum.",
    href: "/layer/certs",
  },
  {
    n: "05",
    name: "Lattice Zero Trust",
    tag: "ML-DSA-65 · ML-KEM-768",
    desc: "Workload identity, signed policy decisions and session derivation. Policy denies on an internal error.",
    href: "/layer/zerotrust",
  },
  {
    n: "06",
    name: "Lattice Agility",
    tag: "Migration sequencing",
    desc: "Sequence the move from classical to post-quantum cryptography across the estate, one algorithm at a time.",
    href: "/layer/agility",
  },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      {/* Top bar */}
      <header className="sticky top-0 z-40 border-b border-lattice-line bg-lattice-bg">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="text-lattice-text">
            <Wordmark />
          </Link>
          <nav className="flex items-center gap-6 text-sm sm:gap-7">
            <a
              href={DOCS_URL}
              className="text-lattice-muted transition-colors hover:text-lattice-cyan"
            >
              Docs
            </a>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="text-lattice-muted transition-colors hover:text-lattice-cyan"
            >
              GitHub
            </a>
            <Link
              href="/book"
              className="btn btn-primary text-sm"
            >
              Book an Audit
            </Link>
            <Link
              href="/login"
              className="text-lattice-text transition-colors hover:text-lattice-cyan"
            >
              Sign in
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="bg-grid">
        <div className="mx-auto max-w-6xl px-6 pb-24 pt-24 text-center md:pb-32 md:pt-32">
          <p className="eyebrow fade-up">Post-Quantum Risk Intelligence</p>
          <h1 className="mx-auto mt-6 max-w-4xl text-4xl font-semibold leading-[1.05] tracking-[-0.03em] fade-up md:text-6xl [animation-delay:60ms]">
            Quantum doesn’t weaken your cryptography.{" "}
            <br className="hidden md:block" />
            It ends it.
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-lattice-muted fade-up [animation-delay:120ms] md:text-[17px]">
            Lattice scans certificates, networks, containers and source code — then tells
            you what a quantum adversary could actually do, with the reasoning attached.
          </p>
          <div className="mt-9 flex flex-col items-center justify-center gap-3 fade-up [animation-delay:180ms] sm:flex-row">
            <Link href="/register" className="btn btn-primary">
              Start scanning
            </Link>
            <a href={DOCS_URL} className="btn btn-ghost">
              View docs
            </a>
            <Link href="/book" className="btn btn-ghost">
              Book an Audit
            </Link>
          </div>
          <p className="eyebrow tnum mt-10 text-lattice-muted fade-up [animation-delay:240ms]">
            <span className="text-lattice-cyan">235</span> tests · FIPS 203/204 · 61 API
            routes
          </p>
        </div>
      </section>

      {/* What it does */}
      <section className="border-t border-lattice-line">
        <div className="mx-auto max-w-6xl px-6 py-24 md:py-28">
          <div className="max-w-3xl">
            <p className="eyebrow">What it does</p>
            <h2 className="mt-4 text-3xl font-semibold leading-[1.1] tracking-[-0.025em] md:text-4xl">
              It does not stop at “this uses RSA.”
            </h2>
            <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-lattice-muted">
              Lattice tells you whether that matters, how much, and what to do about it.
            </p>
          </div>

          <div className="mt-12 grid gap-5 md:grid-cols-3">
            {steps.map((s) => (
              <div key={s.n} className="panel p-6 md:p-7">
                <span className="tnum text-xs text-lattice-dim">{s.n}</span>
                <h3 className="mt-5 text-base font-semibold tracking-[-0.01em]">
                  {s.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-lattice-muted">
                  {s.desc}
                </p>
              </div>
            ))}
          </div>

          <p className="mt-8 text-sm leading-relaxed text-lattice-dim">
            Every number carries its reasoning: severity never moves without an
            explanation, an evidence block, and a provenance marker.
          </p>
        </div>
      </section>

      {/* How the quantum assessment works */}
      <section className="border-t border-lattice-line">
        <div className="mx-auto max-w-6xl px-6 py-24 md:py-28">
          <div className="max-w-3xl">
            <p className="eyebrow">How the quantum assessment works</p>
            <h2 className="mt-4 text-3xl font-semibold leading-[1.1] tracking-[-0.025em] md:text-4xl">
              Severity follows evidence, not names.
            </h2>
            <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-lattice-muted">
              Traffic captured today can be decrypted once a quantum computer arrives —
              harvest now, decrypt later. So Lattice measures, it does not guess.
            </p>
          </div>

          <div className="mt-12 grid gap-5 lg:grid-cols-2">
            {/* Shor */}
            <div className="panel p-6 md:p-7">
              <div className="flex items-baseline justify-between gap-4">
                <h3 className="text-lg font-semibold tracking-[-0.01em]">
                  Shor is binary
                </h3>
                <span className="eyebrow shrink-0">Rule 01</span>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-lattice-muted">
                A primitive in an asymmetric family is either Shor-broken or it is not. No
                partial credit. RSA, DH, ECDSA and EdDSA do not get weaker under Shor —
                they stop existing.
              </p>
              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-lattice-line pt-5">
                <span className="pill pill-crit">SHOR-BROKEN</span>
                <span className="tnum text-[13px] text-lattice-muted">
                  effective_bits = <span className="text-lattice-text">0</span>
                </span>
              </div>
              <div className="mt-5 border-t border-lattice-line pt-5">
                <p className="eyebrow">Circuit-verified factorisations</p>
                <p className="tnum mt-3 text-[13px] leading-relaxed text-lattice-muted">
                  15 → 3×5 · 21 → 3×7 · 33 → 3×11 · 35 → 5×7 · 39 → 3×13 · 55 → 5×11
                </p>
                <p className="mt-3 text-xs leading-relaxed text-lattice-dim">
                  Periods verified classically before any factor is returned.
                </p>
              </div>
            </div>

            {/* Grover */}
            <div className="panel p-6 md:p-7">
              <div className="flex items-baseline justify-between gap-4">
                <h3 className="text-lg font-semibold tracking-[-0.01em]">
                  Grover is arithmetic
                </h3>
                <span className="eyebrow shrink-0">Rule 02</span>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-lattice-muted">
                Quadratic search costs √(2^n) ≈ 2^(n/2) evaluations, so a symmetric
                primitive of strength n is worth n/2. A 256-bit key is worth about 128
                bits.
              </p>
              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-lattice-line pt-5">
                <span className="pill">GROVER-DEGRADED</span>
                <span className="tnum text-[13px] text-lattice-muted">
                  effective_bits = n / 2
                </span>
              </div>
              <table className="tbl mt-5">
                <thead>
                  <tr>
                    <th>Primitive</th>
                    <th>Classical</th>
                    <th>Effective</th>
                    <th>Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="font-mono text-[13px]">AES-128</td>
                    <td className="tnum text-lattice-muted">128 bits</td>
                    <td className="tnum">64 bits</td>
                    <td className="font-mono text-[12px] text-lattice-warn">HIGH</td>
                  </tr>
                  <tr>
                    <td className="font-mono text-[13px]">AES-256</td>
                    <td className="tnum text-lattice-muted">256 bits</td>
                    <td className="tnum">128 bits</td>
                    <td className="font-mono text-[12px] text-lattice-ok">
                      acceptable floor
                    </td>
                  </tr>
                  <tr>
                    <td className="font-mono text-[13px]">SHA-256</td>
                    <td className="tnum text-lattice-muted">256 bits</td>
                    <td className="tnum">128 bits</td>
                    <td className="font-mono text-[12px] text-lattice-muted">low</td>
                  </tr>
                </tbody>
              </table>
              <p className="mt-4 text-[13px] leading-relaxed text-lattice-muted">
                Only post-quantum algorithms clear the 128-bit effective floor. Anything
                below it is reported as Grover-degraded rather than safe.
              </p>
              <p className="mt-3 text-xs leading-relaxed text-lattice-dim">
                Measured on Qiskit-Aer at 4096 shots: the π/4 coefficient fits at 0.7328
                against 0.7854 theory — a 6.7% gap from shot noise and finite-depth
                discretisation.
              </p>
            </div>
          </div>

          {/* Rule 03 */}
          <div className="panel mt-5 p-6 md:p-7">
            <div className="flex items-baseline justify-between gap-4">
              <h3 className="text-lg font-semibold tracking-[-0.01em]">
                Unknown is not zero
              </h3>
              <span className="eyebrow shrink-0">Rule 03</span>
            </div>
            <p className="mt-3 max-w-4xl text-sm leading-relaxed text-lattice-muted">
              An algorithm Lattice cannot classify is reported as unassessed — never
              rounded up to broken, never rounded down to safe.{" "}
              <span className="font-mono text-[13px] text-lattice-text">None</span> is
              not <span className="font-mono text-[13px] text-lattice-text">0</span>:
              zero is the sentinel meaning Shor-broken, and treating unknown as zero
              would turn every unclassified primitive into an existential finding.
            </p>
          </div>

          <p className="mt-6 max-w-4xl text-xs leading-relaxed text-lattice-dim">
            Shor is executed against small composites (15–55) to demonstrate the method —
            no laptop simulator factors a 2048-bit modulus. Classical strength numbers
            come from published tables, and the code labels them as such.
          </p>
        </div>
      </section>

      {/* The six layers */}
      <section className="border-t border-lattice-line">
        <div className="mx-auto max-w-6xl px-6 py-24 md:py-28">
          <div className="max-w-3xl">
            <p className="eyebrow">The six layers</p>
            <h2 className="mt-4 text-3xl font-semibold leading-[1.1] tracking-[-0.025em] md:text-4xl">
              Six products. One switch.
            </h2>
            <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-lattice-muted">
              Six deployable surfaces over the same primitives — ML-KEM-768 key exchange
              and ML-DSA-65 signatures, from FIPS 203 and FIPS 204.
            </p>
          </div>

          <div className="mt-12 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {layers.map((l) => (
              <Link
                key={l.n}
                href={l.href}
                className="group panel panel-hover flex flex-col p-6"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="tnum text-xs text-lattice-dim">{l.n}</span>
                  <span className="tnum text-[11px] text-lattice-dim">{l.tag}</span>
                </div>
                <h3 className="mt-5 text-base font-semibold tracking-[-0.01em] transition-colors group-hover:text-lattice-cyan">
                  {l.name}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-lattice-muted">
                  {l.desc}
                </p>
                <span className="mt-6 text-[13px] font-semibold text-lattice-dim transition-colors group-hover:text-lattice-text">
                  Open →
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-lattice-line">
        <div className="mx-auto max-w-6xl px-6 py-14">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
            <Link href="/" className="text-lattice-text">
              <Wordmark />
            </Link>
            <nav className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-lattice-muted">
              <a
                href={DOCS_URL}
                className="transition-colors hover:text-lattice-cyan"
              >
                Docs
              </a>
              <a
                href={GITHUB_URL}
                target="_blank"
                rel="noreferrer"
                className="transition-colors hover:text-lattice-cyan"
              >
                GitHub
              </a>
              <Link href="/login" className="transition-colors hover:text-lattice-cyan">
                Sign in
              </Link>
              <a
                href="mailto:sales@lattice.security"
                className="transition-colors hover:text-lattice-cyan"
              >
                Contact
              </a>
            </nav>
          </div>

          <div className="mt-10 max-w-3xl border-t border-lattice-line pt-8">
            <p className="eyebrow">Honest limits</p>
            <p className="mt-3 text-[13px] leading-relaxed text-lattice-dim">
              Lattice uses pure-Python FIPS 203/204 reference implementations — genuine
              keys and handshakes, but slow and not constant-time. Shor runs against small
              composites to demonstrate the method, not 2048-bit moduli. The hybrid-TLS
              proxy is a registry; it does not terminate TLS. An algorithm Lattice cannot
              classify is reported as unassessed — never rounded up to broken or down to
              safe.
            </p>
          </div>

          <p className="mt-8 text-xs text-lattice-dim">
            © 2026 Lattice Security. Not affiliated with Cloudflare or NIST.
          </p>
        </div>
      </footer>
    </div>
  );
}
