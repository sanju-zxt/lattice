import Link from "next/link";

export default function LayerPage() {
  const layers = [
    { name: "Lattice Proxy", icon: "🛡️", desc: "Quantum-safe TLS termination. Drop-in reverse proxy with ML-KEM-768 key exchange — zero code change, quantum-safe in 10 minutes.", href: "/layer/proxy", color: "#00D4FF" },
    { name: "Lattice SDK", icon: "🧩", desc: "ML-DSA-65 signing, ML-KEM-768 KEM, authenticated encryption, PQC-bound JWTs. One import makes your whole codebase quantum-safe.", href: "/layer/sdk", color: "#7C3AED" },
    { name: "Lattice CA", icon: "📜", desc: "Issue and verify ML-DSA-65 signed certificates against a post-quantum trust store.", href: "/layer/certs", color: "#00FF88" },
    { name: "Lattice KMS", icon: "🔑", desc: "Central key service: creation, rotation, revocation, signing, and key encapsulation for ML-KEM-768.", href: "/layer/keys", color: "#FF8C00" },
    { name: "Lattice Zero Trust", icon: "🚪", desc: "Post-quantum mTLS identity. Every internal connection mutually authenticated with ML-DSA-65, no classical signatures trusted.", href: "/layer/zerotrust", color: "#FFD700" },
    { name: "Lattice Agility", icon: "🎛️", desc: "One control plane flips any app to a new approved suite instantly. Futureproof forever.", href: "/layer/agility", color: "#FF4444" },
  ];

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-6xl mx-auto">
        <Link href="/dashboard" className="text-[#00D4FF] text-sm mb-6 inline-block">← Back to Dashboard</Link>
        <h1 className="text-3xl font-bold mb-2">The Lattice Layer</h1>
        <p className="text-gray-400 mb-10">Six products that move your entire stack to NIST-approved post-quantum cryptography — most with zero code change.</p>

        <div className="grid md:grid-cols-2 gap-6">
          {layers.map((l) => (
            <Link key={l.name} href={l.href} className="group bg-[#0A0F1E] border border-gray-800 rounded-2xl p-6 hover:border-gray-600 hover:translate-y-[-2px] transition">
              <div className="flex items-center justify-between mb-4">
                <div className="text-3xl">{l.icon}</div>
                <span className="text-[#00D4FF] opacity-0 group-hover:opacity-100 transition text-sm font-semibold">Open →</span>
              </div>
              <div className="text-xl font-bold" style={{ color: l.color }}>{l.name}</div>
              <p className="text-sm text-gray-400 mt-2">{l.desc}</p>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}