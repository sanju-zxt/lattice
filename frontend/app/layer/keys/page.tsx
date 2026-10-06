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

function statusPill(status: string) {
  if (status === "active") return "pill pill-ok";
  if (status === "revoked") return "pill pill-crit";
  return "pill";
}

export default function KeysPage() {
  const [keyType, setKeyType] = useState("signing");
  const [keys, setKeys] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const [signMsg, setSignMsg] = useState("");
  const [signResult, setSignResult] = useState<any>(null);
  const [selected, setSelected] = useState("");

  const fetchList = async () => {
    const { data } = await api.get("/keys/list");
    setKeys(data?.key_details || []);
  };

  const create = async () => {
    const { data } = await api.post("/keys/create", { key_type: keyType, purpose: "application" });
    setMsg(`Created ${data.key_type} key ${data.key_id} (${data.algorithm})`);
    fetchList();
  };

  const act = async (keyId: string, action: string) => {
    try {
      if (action === "sign") {
        const { data } = await api.post(`/keys/${keyId}/sign`, { message: signMsg });
        setSignResult({ ...data, action: "sign" });
      } else if (action === "rotate") {
        const { data } = await api.post(`/keys/${keyId}/rotate`);
        setMsg(`${data.status}: ${data.old_key} → ${data.new_key}`);
        fetchList();
      } else if (action === "revoke") {
        const { data } = await api.post(`/keys/${keyId}/revoke`);
        setMsg(`${data.status}`);
        fetchList();
      }
    } catch (err: any) {
      setMsg(err.response?.data?.detail || "Operation failed");
    }
  };

  const activeCount = keys.filter((k) => k.status === "active").length;
  const signingCount = keys.filter((k) => k.key_type === "signing").length;
  const kemCount = keys.filter((k) => k.key_type === "kem").length;

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <div className="mx-auto max-w-6xl px-6 lg:px-10 py-10">
        <Link href="/layer" className="inline-block eyebrow transition-colors hover:text-lattice-muted">
          ← All layers
        </Link>

        <header className="mt-6 fade-up">
          <div className="flex items-center gap-4">
            <span className="eyebrow">Layer 02 · KMS</span>
            <span className="h-px flex-1 bg-lattice-line" />
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight">Lattice KMS</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-lattice-muted">
            Central quantum-safe key service — creation, signing, rotation, revocation. Secrets stay sealed at rest; you call them by ID.
          </p>
        </header>

        <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Stat label="Total keys" value={String(keys.length)} />
          <Stat label="Active" value={String(activeCount)} />
          <Stat label="Signing" value={String(signingCount)} />
          <Stat label="KEM" value={String(kemCount)} />
        </div>

        <div className="mt-6 space-y-4">
          {msg && <div className="panel-2 px-4 py-3 text-sm leading-6 text-lattice-muted">{msg}</div>}

          <section className="panel p-6">
            <div className="eyebrow">Key generation</div>
            <h2 className="mt-1.5 text-base font-semibold">Create a key</h2>
            <div className="mt-5 flex flex-wrap items-end gap-4">
              <div>
                <div className="eyebrow mb-2">Key type</div>
                <div className="flex gap-2">
                  {["signing", "kem"].map((t) => (
                    <button
                      key={t}
                      onClick={() => setKeyType(t)}
                      className={`rounded-lg border px-4 py-2.5 text-xs font-medium transition-colors ${
                        keyType === t
                          ? "border-lattice-cyan/60 bg-lattice-cyan/10 text-lattice-cyan"
                          : "border-lattice-line text-lattice-muted hover:border-lattice-lineStrong hover:text-lattice-text"
                      }`}
                    >
                      {t} {t === "signing" ? "(ML-DSA-65)" : "(ML-KEM-768)"}
                    </button>
                  ))}
                </div>
              </div>
              <button onClick={create} className="btn btn-primary">Create key</button>
            </div>
          </section>

          <section className="panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="eyebrow">Inventory</div>
                <h2 className="mt-1.5 text-base font-semibold">Key inventory</h2>
              </div>
              <button onClick={fetchList} className="btn btn-ghost text-xs px-3.5 py-2">Load keys</button>
            </div>

            {keys.length ? (
              <div className="mt-5 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Key</th>
                      <th className="first:pl-0 last:pr-0">Algorithm</th>
                      <th className="first:pl-0 last:pr-0">Type</th>
                      <th className="first:pl-0 last:pr-0">Status</th>
                      <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {keys.map((k) => (
                      <tr key={k.key_id} className={k.status !== "active" ? "opacity-60" : ""}>
                        <td className="first:pl-0 last:pr-0 tnum text-xs">{k.key_id}</td>
                        <td className="first:pl-0 last:pr-0 text-lattice-muted">{k.algorithm}</td>
                        <td className="first:pl-0 last:pr-0 text-lattice-muted">{k.key_type} · {k.purpose}</td>
                        <td className="first:pl-0 last:pr-0">
                          <span className={statusPill(k.status)}>{k.status}</span>
                        </td>
                        <td className="first:pl-0 last:pr-0 text-right whitespace-nowrap">
                          <div className="inline-flex gap-3 text-xs">
                            {k.key_type === "signing" && (
                              <>
                                <button
                                  onClick={() => { setSelected(k.key_id); act(k.key_id, "sign"); }}
                                  className="text-lattice-muted transition-colors hover:text-lattice-cyan hover:underline underline-offset-4"
                                >
                                  Sign
                                </button>
                                <button
                                  onClick={() => window.prompt("Message to verify signature against", signMsg)}
                                  className="text-lattice-muted transition-colors hover:text-lattice-text hover:underline underline-offset-4"
                                >
                                  Verify
                                </button>
                              </>
                            )}
                            <button
                              onClick={() => act(k.key_id, "rotate")}
                              className="text-lattice-muted transition-colors hover:text-lattice-warn hover:underline underline-offset-4"
                            >
                              Rotate
                            </button>
                            <button
                              onClick={() => act(k.key_id, "revoke")}
                              className="text-lattice-muted transition-colors hover:text-lattice-crit hover:underline underline-offset-4"
                            >
                              Revoke
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                    {selected && keys.some((k) => k.key_id === selected) && (
                      <tr>
                        <td colSpan={5} className="first:pl-0 last:pr-0">
                          <div className="flex flex-col gap-2 sm:flex-row">
                            <input
                              value={signMsg}
                              onChange={(e) => setSignMsg(e.target.value)}
                              placeholder="Message to sign"
                              className="field flex-1 py-2 text-xs"
                            />
                            <button onClick={() => act(selected, "sign")} className="btn btn-primary text-xs px-3.5 py-2">
                              Sign
                            </button>
                          </div>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-5 text-sm text-lattice-dim">
                No keys loaded. Load your inventory, or create your first ML-DSA-65 signing key.
              </p>
            )}

            {signResult && (
              <div className="panel-2 mt-4 p-4">
                <div className="eyebrow">Signature · {signResult.key_id} · {signResult.algorithm}</div>
                <div className="tnum mt-2 break-all text-xs text-lattice-muted">{signResult.signature}</div>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
