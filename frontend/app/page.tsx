import Link from "next/link";

export default function Home() {
  const stats = [
    { big: "2030", label: "NIST says all RSA/ECDSA must be gone" },
    { big: "$2.2B", label: "Quantum breaches projected in banking alone by 2030" },
    { big: "415M+", label: "Certificates currently issued with RSA/ECDSA" },
    { big: "0", label: "Line of code you need to change for Lattice Layer" },
  ];

  const products = [
    { name: "Lattice Proxy", tag: "Quantum-safe TLS in 10 minutes", desc: "Drop-in reverse proxy with ML-KEM-768 key exchange. Internet → proxy → your server. Zero code change.", color: "border-[#00D4FF]", href: "/layer/proxy" },
    { name: "Lattice SDK", tag: "One import, PQC everywhere", desc: "Keygen, sign, verify, KEM, encrypt, decrypt with ML-DSA-65 / ML-KEM-768. Drop it into any Python app.", color: "border-[#7C3AED]", href: "/layer/sdk" },
    { name: "Lattice CA", tag: "Quantum-safe certificates", desc: "Issue ML-DSA-65 signed certificates validated against a post-quantum trust store.", color: "border-[#00FF88]", href: "/layer/certs" },
    { name: "Lattice KMS", tag: "Keys that survive Shor", desc: "Central key service for ML-KEM-768 key encapsulation and ML-DSA-65 signing with rotation.", color: "border-[#FF8C00]", href: "/layer/keys" },
    { name: "Lattice Zero Trust", tag: "Every connection verified", desc: "Post-quantum mTLS identity so no endpoint trusts a classical signature.", color: "border-[#FFD700]", href: "/layer/zerotrust" },
    { name: "Lattice Agility", tag: "Flip crypto from one pane", desc: "Central algorithm policy. Flip any app to a new suite without a redeploy.", color: "border-[#FF4444]", href: "/layer/agility" },
  ];

  const layers = [
    { n: "01", title: "Analyze", desc: "Shield maps every TLS terminator, cert, code dependency and container to a quant-safe replacement." },
    { n: "02", title: "Prioritize", desc: "Risk score, CBOM (CycloneDX 1.6) and a 4-phase roadmap sorted by break-year." },
    { n: "03", title: "Deploy", desc: "Proxy, SDK, CA, KMS, Zero Trust and Agility flip crypto org-wide." },
    { n: "04", title: "Verify", desc: "Re-scan to watch the risk score fall to near zero. Compliance reports autogenerate." },
  ];

  return (
    <div className="min-h-screen bg-[#080C18] text-white">
      {/* Nav */}
      <nav className="flex items-center justify-between px-6 py-5 max-w-7xl mx-auto">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-[#00D4FF] to-[#7C3AED] grid place-items-center font-black">▲</div>
          <span className="text-xl font-bold">Lattice</span>
        </div>
        <div className="flex items-center gap-6 text-sm text-gray-300">
          <a href="#products" className="hover:text-[#00D4FF]">Products</a>
          <a href="#standards" className="hover:text-[#00D4FF]">Standards</a>
          <a href="#roadmap" className="hover:text-[#00D4FF]">Roadmap</a>
          <Link href="/login" className="hover:text-[#00D4FF]">Log in</Link>
          <Link href="/register" className="bg-[#00D4FF] text-[#080C18] px-4 py-2 rounded-lg font-semibold hover:bg-[#00B8D9]">
            Get Started Free
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <header className="relative px-6 pt-20 pb-24 max-w-7xl mx-auto text-center bg-grid">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[#00D4FF]/40 text-[#00D4FF] text-xs mb-8 animate-pulse-glow">
          <span className="h-1.5 w-1.5 rounded-full bg-[#00FF88] animate-pulse" />
          Post-Quantum Security — FIPS 203 / 204 / 205
        </div>
        <h1 className="text-5xl md:text-7xl font-black leading-tight max-w-4xl mx-auto">
          The quantum threat ends{" "}
          <span className="bg-gradient-to-r from-[#00D4FF] to-[#7C3AED] bg-clip-text text-transparent">today.</span>
        </h1>
        <p className="text-xl text-gray-400 max-w-2xl mx-auto mt-6">
          Lattice discovers the RSA and ECDSA inside your estate — then replaces it with
          NIST-approved post-quantum cryptography the day you flip a switch.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mt-10">
          <Link href="/register" className="bg-[#00D4FF] text-[#080C18] px-8 py-4 rounded-xl font-bold text-lg hover:bg-[#00B8D9] glow-cyan">
            Scan your estate — Free
          </Link>
          <a href="#known" className="border border-gray-600 px-8 py-4 rounded-xl font-semibold text-lg hover:border-[#00D4FF]">
            See what Lattice catches
          </a>
        </div>
        <p className="text-sm text-gray-500 mt-4">Free scan · No credit card · 10 minute setup</p>
      </header>

      {/* Stats */}
      <section className="px-6 py-16 max-w-7xl mx-auto grid grid-cols-2 md:grid-cols-4 gap-6">
        {stats.map((s) => (
          <div key={s.label} className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 text-center">
            <div className="text-4xl font-black text-[#00D4FF]">{s.big}</div>
            <div className="text-sm text-gray-400 mt-2">{s.label}</div>
          </div>
        ))}
      </section>

      {/* Products */}
      <section id="products" className="px-6 py-16 max-w-7xl mx-auto">
        <div className="flex items-end justify-between mb-10">
          <div>
            <div className="text-[#00D4FF] text-sm font-semibold tracking-widest uppercase">The Lattice Layer</div>
            <h2 className="text-4xl font-black mt-2">Six products. One switch.</h2>
          </div>
          <Link href="/register" className="text-[#00D4FF] hover:text-[#00B8D9] font-semibold">Enable the Layer →</Link>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {products.map((p) => (
            <div key={p.name} className={`bg-[#0A0F1E] border ${p.color} rounded-2xl p-6 hover:translate-y-[-4px] transition duration-300`}>
              <div className={`h-10 w-10 rounded-lg bg-gradient-to-br from-[#00D4FF]/20 to-[#7C3AED]/20 border ${p.color} grid place-items-center mb-4`}>▲</div>
              <div className="text-lg font-bold">{p.name}</div>
              <div className="text-xs font-medium text-[#00D4FF] mb-2">{p.tag}</div>
              <p className="text-sm text-gray-400 mb-6">{p.desc}</p>
              <Link href={p.href} className="text-sm font-semibold text-[#00D4FF] hover:text-[#00B8D9]">Open →</Link>
            </div>
          ))}
        </div>
      </section>

      {/* Known vulnerable */}
      <section id="known" className="px-6 py-16 max-w-7xl mx-auto">
        <div className="bg-[#0A0F1E] border border-gray-800 rounded-3xl p-8 md:p-12">
          <div className="text-[#FF4444] text-sm font-semibold tracking-widest uppercase mb-2">Every one of these breaks in a quantum world</div>
          <h2 className="text-3xl md:text-4xl font-black mb-8">Lattice finds them. Lattice replaces them.</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
            {[
              ["2029", "RSA-2048 keys broken in minutes by a 4,000-qubit machine"],
              ["2029", "ECDSA-P256 signatures forged — every TLS & JWT trust breaks"],
              ["2030", "All classical key exchange (X25519 P-256) harvested & decrypted retroactively"],
              ["Now", "411M certificates already issued with quantum-vulnerable signatures"],
              ["2031", "RSA-4096, generally considered safe, falls to Shor's algorithm"],
              ["Continuous", "Hybrid attacker: steal today's traffic, decrypt it after quantum arrives"],
            ].map(([year, text]) => (
              <div key={text} className="border border-gray-800 rounded-xl p-4">
                <div className="text-2xl font-black text-[#00D4FF]">{year}</div>
                <div className="text-gray-400 mt-1">{text}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Standards */}
      <section id="standards" className="px-6 py-16 max-w-7xl mx-auto">
        <h2 className="text-3xl md:text-4xl font-black mb-10">Built on the certified standards</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 text-center">
          {[
            ["FIPS 203", "ML-KEM-768", "Key Encapsulation"],
            ["FIPS 204", "ML-DSA-65", "Digital Signatures"],
            ["FIPS 205", "SLH-DSA", "Hash-based fallback"],
            ["CycloneDX 1.6", "CBOM", "Crypto Bill of Materials"],
          ].map(([std, alg, use]) => (
            <div key={std} className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6">
              <div className="text-sm font-semibold text-[#00D4FF]">{std}</div>
              <div className="text-xl font-bold mt-2">{alg}</div>
              <div className="text-xs text-gray-500 mt-1">{use}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Roadmap */}
      <section id="roadmap" className="px-6 py-16 max-w-7xl mx-auto">
        <h2 className="text-3xl md:text-4xl font-black mb-10">From audit to quantum-safe in four steps</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
          {layers.map((l) => (
            <div key={l.n} className="border border-gray-800 rounded-2xl p-6 relative">
              <div className="text-5xl font-black text-transparent bg-clip-text bg-gradient-to-b from-[#00D4FF]/30 to-transparent">{l.n}</div>
              <div className="text-lg font-bold mt-2">{l.title}</div>
              <p className="text-sm text-gray-400 mt-2">{l.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Pricing */}
      <section className="px-6 py-16 max-w-5xl mx-auto text-center">
        <h2 className="text-3xl md:text-4xl font-black mb-4">Founding offer</h2>
        <p className="text-lg text-gray-400 mb-8">First 20 organizations get the full Layer for your first quarter free.</p>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            ["Shield", "$0", "Unlimited domain scans, CBOM, PDF reports"],
            ["Shield + Layer", "$0 first quarter", "Scanner + all 6 quantum-safe products"],
            ["Enterprise", "Custom", "HSM integration, compliance SLA, on-prem"],
          ].map(([name, price, desc]) => (
            <div key={name} className={`rounded-2xl p-6 ${name === "Shield + Layer" ? "border border-[#00D4FF] glow-cyan bg-[#0A0F1E]" : "bg-[#0A0F1E] border border-gray-800"}`}>
              <div className="text-lg font-bold">{name}</div>
              <div className="text-2xl font-black text-[#00D4FF] mt-2">{price}</div>
              <div className="text-sm text-gray-400 mt-2">{desc}</div>
            </div>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="px-6 py-20 max-w-4xl mx-auto text-center">
        <div className="rounded-3xl border border-gray-800 p-12 bg-[#0A0F1E]">
          <h2 className="text-3xl md:text-5xl font-black">Your crypto expires in 2029.</h2>
          <p className="text-lg text-gray-400 mt-4 max-w-xl mx-auto">Lattice replaces it now, while replacement is cheap. Find your exposure in minutes.</p>
          <Link href="/register" className="inline-block mt-8 bg-[#00D4FF] text-[#080C18] px-10 py-4 rounded-xl font-bold text-lg hover:bg-[#00B8D9] glow-cyan">
            Start the free scan
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-gray-800 px-6 py-10 text-center text-sm text-gray-500">
        <div className="mb-2 flex items-center justify-center gap-2">
          <div className="h-5 w-5 rounded bg-gradient-to-br from-[#00D4FF] to-[#7C3AED] grid place-items-center text-xs">▲</div>
          <span className="font-semibold text-gray-300">Lattice</span>
        </div>
        <p>Post-Quantum Cryptography Layer · FIPS 203 · FIPS 204 · FIPS 205</p>
        <div className="flex justify-center gap-6 mt-4">
          <a href="mailto:sales@lattice.security" className="hover:text-[#00D4FF]">Contact</a>
          <a href="#products" className="hover:text-[#00D4FF]">Products</a>
          <Link href="/login" className="hover:text-[#00D4FF]">Log in</Link>
        </div>
        <p className="mt-4 text-xs">© 2026 Lattice Security. Not affiliated with Cloudflare or NIST.</p>
      </footer>
    </div>
  );
}