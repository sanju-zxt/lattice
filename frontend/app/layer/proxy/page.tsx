"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="panel p-4">
      <div className="eyebrow">{label}</div>
      <div className="tnum mt-2 text-lg text-lattice-text">{value}</div>
    </div>
  );
}

function KV({ label, value, mono = true }: { label: string; value: any; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-lattice-line py-3 last:border-b-0">
      <span className="eyebrow">{label}</span>
      <span className={`text-right text-sm text-lattice-text ${mono ? "tnum break-all" : ""}`}>{value}</span>
    </div>
  );
}

export default function ProxyPage() {
  const [domain, setDomain] = useState("");
  const [origin, setOrigin] = useState("");
  const [proxy, setProxy] = useState<any>(null);
  const [list, setList] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  const fetchList = async () => {
    const { data } = await api.get("/proxy/list");
    setList(data?.proxy_configs || []);
  };

  const add = async (e: any) => {
    e.preventDefault();
    setLoading(true); setMsg("");
    try {
      const { data } = await api.post("/proxy/add", { domain, origin_server: origin });
      setProxy(data);
      fetchList();
      setMsg("Proxy configured — quantum-safe TLS active");
    } catch (err: any) {
      setMsg(err.response?.data?.detail || "Failed to add proxy");
    } finally { setLoading(false); }
  };

  const remove = async (d: string) => {
    await api.delete(`/proxy/${d}`);
    fetchList(); setMsg(`Proxy for ${d} removed`);
  };

  const activeCount = list.filter((p) => p.status === "active").length;

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 03 · Proxy</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice Proxy</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Domain registry for hybrid X25519MLKEM768 TLS. Registration records the suite to negotiate; termination runs on the bundled nginx edge.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Registered" value={String(list.length)} />
          <Stat label="Active" value={String(activeCount)} />
          <Stat label="Key exchange" value="ML-KEM-768" />
          <Stat label="Mode" value="HYBRID" />
        </div>

        <div className="mt-6 space-y-4">
          {msg && <div className="panel-2 px-4 py-3 text-sm leading-6 text-lattice-muted">{msg}</div>}

          <section className="panel p-6">
            <div className="eyebrow">Domain registration</div>
            <h2 className="mt-1.5 text-base font-semibold">Protect a domain</h2>
            <form onSubmit={add} className="mt-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="eyebrow mb-2 block">Domain</label>
                  <input
                    type="text"
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    required
                    placeholder="app.yourcompany.com"
                    className="field"
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">Origin server IP</label>
                  <input
                    type="text"
                    value={origin}
                    onChange={(e) => setOrigin(e.target.value)}
                    required
                    placeholder="192.168.1.10"
                    className="field"
                  />
                </div>
              </div>
              <button type="submit" disabled={loading} className="btn btn-primary mt-5">
                {loading ? "Configuring…" : "Enable quantum-safe proxy"}
              </button>
            </form>
          </section>

          {proxy && (
            <section className="panel p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="eyebrow">DNS cutover</div>
                  <h2 className="mt-1.5 text-base font-semibold">Point the domain at the edge</h2>
                </div>
                <span className="pill pill-warn">ACTION REQUIRED</span>
              </div>
              <div className="mt-4">
                <KV label="Record type" value={proxy.dns_instructions?.type || "A"} />
                <KV label="Target" value={proxy.dns_instructions?.target || "127.0.0.1"} />
                <KV label="Key exchange" value={proxy.algorithm} />
                <KV label="Cipher" value={proxy.ciphers} />
              </div>
              <p className="mt-4 text-xs leading-5 text-lattice-dim">{proxy.dns_instructions?.note}</p>
            </section>
          )}

          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Registry</div>
                <h2 className="mt-1.5 text-base font-semibold">Protected domains</h2>
              </div>
              <button onClick={fetchList} className="btn btn-ghost text-xs px-3.5 py-2">Refresh</button>
            </div>

            {list.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Domain</th>
                      <th className="first:pl-0 last:pr-0">Origin</th>
                      <th className="first:pl-0 last:pr-0">Suite</th>
                      <th className="first:pl-0 last:pr-0">Status</th>
                      <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.map((p) => (
                      <tr key={p.proxy_id}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{p.domain}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{p.origin_server}</td>
                        <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{p.algorithm}</td>
                        <td className="first:pl-0 last:pr-0">
                          <span className={`pill ${p.status === "active" ? "pill-ok" : ""}`}>{p.status}</span>
                        </td>
                        <td className="first:pl-0 last:pr-0 text-right">
                          <button
                            onClick={() => remove(p.domain)}
                            className="text-xs text-lattice-muted transition-colors hover:text-lattice-crit hover:underline underline-offset-4"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-5 text-sm text-lattice-dim">No domains registered yet.</p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
