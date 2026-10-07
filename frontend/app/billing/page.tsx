"use client";
import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BillingStatus,
  HistoryResponse,
  Plan,
  Usage,
  downloadHistoryCsv,
  errorDetail,
  fetchHistory,
  fetchPlans,
  fetchStatus,
  fetchUsage,
  openPortal,
  startCheckout,
} from "@/lib/billing";

const formatDate = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

const statusClass = (status: string | null) => {
  if (status === "active" || status === "trialing") return "pill-ok";
  if (status === "past_due" || status === "incomplete") return "pill-warn";
  if (status === "canceled" || status === "unpaid") return "pill-crit";
  return "pill";
};

// useSearchParams needs a Suspense boundary for the static prerender pass.
export default function BillingPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-lattice-bg grid place-items-center">
          <div className="eyebrow fade-up">Loading billing…</div>
        </div>
      }
    >
      <BillingInner />
    </Suspense>
  );
}

function BillingInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [status, setStatus] = useState<BillingStatus | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [historyLocked, setHistoryLocked] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const load = useCallback(async () => {
    try {
      const [s, u, p] = await Promise.all([
        fetchStatus(),
        fetchUsage(),
        fetchPlans(),
      ]);
      setStatus(s);
      setUsage(u);
      setPlans(p.plans);
      try {
        setHistory(await fetchHistory());
        setHistoryLocked(false);
      } catch (e: any) {
        // 403 = starter plan: the history gate itself is working as designed.
        setHistory(null);
        setHistoryLocked(e?.response?.status === 403);
      }
    } catch (e) {
      setNotice({ kind: "err", text: errorDetail(e) });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!localStorage.getItem("lattice_token")) {
      router.replace("/login");
      return;
    }
    load();
    const checkout = searchParams.get("checkout");
    if (checkout === "success") {
      setNotice({
        kind: "ok",
        text: "Checkout complete. Your plan updates as soon as Stripe confirms the subscription — refresh in a moment if it still looks unchanged.",
      });
    } else if (checkout === "cancelled") {
      setNotice({ kind: "err", text: "Checkout cancelled — no change to your plan." });
    }
  }, [load, router, searchParams]);

  const currentTier = status?.plan.tier ?? 0;
  const upgrades = plans.filter((p) => p.paid && p.tier > currentTier);
  const pct =
    usage && usage.scans_per_month > 0
      ? Math.min(100, Math.round((usage.scans_used / usage.scans_per_month) * 100))
      : 0;

  const buy = async (planId: string) => {
    setBusy(planId);
    setNotice(null);
    try {
      window.location.href = await startCheckout(planId);
      return;
    } catch (e) {
      setNotice({ kind: "err", text: errorDetail(e) });
    } finally {
      setBusy(null);
    }
  };

  const portal = async () => {
    setBusy("portal");
    setNotice(null);
    try {
      window.location.href = await openPortal();
      return;
    } catch (e) {
      setNotice({ kind: "err", text: errorDetail(e) });
    } finally {
      setBusy(null);
    }
  };

  const exportCsv = async () => {
    setBusy("csv");
    try {
      await downloadHistoryCsv();
    } catch (e) {
      setNotice({ kind: "err", text: errorDetail(e) });
    } finally {
      setBusy(null);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-lattice-bg grid place-items-center">
        <div className="eyebrow fade-up">Loading billing…</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">▲</span>
            <span className="font-semibold tracking-tight">Lattice</span>
            <span className="eyebrow hidden sm:block">Billing</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link href="/pricing" className="btn btn-ghost">Plans</Link>
            <Link href="/dashboard" className="btn btn-primary">Dashboard</Link>
          </div>
        </div>
      </nav>

      <main className="max-w-6xl mx-auto px-6 py-10">
        <header className="mb-8 fade-up">
          <div className="eyebrow mb-3">Billing</div>
          <h1 className="text-2xl md:text-3xl font-semibold tracking-tight">Plan &amp; usage</h1>
          <p className="text-lattice-muted text-sm mt-2">
            Your subscription, scan allowance and billing history.
          </p>
        </header>

        {notice && (
          <p
            className={`mb-6 border-l pl-3 text-sm fade-up ${
              notice.kind === "ok"
                ? "border-lattice-ok/60 text-lattice-ok"
                : "border-lattice-crit/60 text-lattice-crit"
            }`}
          >
            {notice.text}
          </p>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-8 fade-up">
          {/* Current plan */}
          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Current plan</div>
            <div className="flex items-baseline gap-2.5 mt-2.5">
              <span className="text-2xl font-semibold tracking-tight">
                {status?.plan.name ?? "—"}
              </span>
              <span className={`pill ${statusClass(status?.subscription_status ?? null)}`}>
                {status?.subscription_status ?? (status?.plan.paid ? "pending" : "free")}
              </span>
            </div>
            <div className="text-xs text-lattice-dim mt-2">
              {status?.plan.paid ? (
                <>
                  <span className="tnum">${status.plan.price_monthly_usd}</span> / month
                  {status.subscription_status === "active" && " · billed via Stripe"}
                </>
              ) : (
                <>No card on file — Starter is free</>
              )}
            </div>
          </div>

          {/* Scan usage */}
          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Scans this month</div>
            <div className="flex items-baseline gap-2.5 mt-2.5">
              <span className="tnum text-3xl leading-none">{usage?.scans_used ?? 0}</span>
              <span className="tnum text-sm text-lattice-dim">
                of {usage?.scans_per_month ?? status?.plan.scans_per_month ?? 0}
              </span>
            </div>
            <div className="mt-4 h-1.5 rounded-full bg-lattice-bg overflow-hidden">
              <div
                className={`h-full transition-all duration-500 ${
                  pct >= 90 ? "bg-lattice-warn" : "bg-lattice-cyan"
                }`}
                style={{ width: `${pct}%` }}
              />
            </div>
            <div className="text-xs text-lattice-dim mt-2">
              <span className="tnum">{usage?.remaining ?? 0}</span> remaining before the cap
            </div>
          </div>

          {/* Checkout state */}
          <div className="panel shadow-panel p-5">
            <div className="eyebrow">Checkout</div>
            <div className="mt-2.5 text-sm text-lattice-muted">
              {status?.checkout_enabled
                ? "Stripe is configured — upgrades and the customer portal are live."
                : "Stripe keys aren't set on this deployment, so upgrades are read-only."}
            </div>
            <div className="flex flex-wrap gap-2 mt-4">
              {status?.has_customer && status.checkout_enabled && (
                <button
                  onClick={portal}
                  disabled={busy !== null}
                  className="btn btn-ghost"
                >
                  {busy === "portal" ? "Opening…" : "Manage billing"}
                </button>
              )}
              <Link href="/pricing" className="btn btn-ghost">Compare plans</Link>
            </div>
          </div>
        </div>

        {/* Upgrades */}
        {upgrades.length > 0 && (
          <section className="panel shadow-panel mb-8 fade-up">
            <div className="flex items-center justify-between px-5 py-4 border-b border-lattice-line">
              <div className="eyebrow">Upgrade</div>
              <Link href="/pricing" className="text-sm text-lattice-cyan hover:text-lattice-cyan/80">
                All plan details →
              </Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-5">
              {upgrades.map((p) => (
                <div key={p.id} className="border border-lattice-line rounded-md p-4">
                  <div className="flex items-baseline justify-between">
                    <span className="font-semibold">{p.name}</span>
                    <span className="tnum text-sm">
                      ${p.price_monthly_usd}
                      <span className="text-lattice-dim text-xs">/mo</span>
                    </span>
                  </div>
                  <p className="text-xs text-lattice-muted mt-1.5">{p.tagline}</p>
                  <button
                    onClick={() => buy(p.id)}
                    disabled={busy !== null || !status?.checkout_enabled}
                    className="btn btn-primary mt-4"
                    title={
                      status?.checkout_enabled
                        ? `Upgrade to ${p.name}`
                        : "Checkout isn't configured on this deployment"
                    }
                  >
                    {busy === p.id ? "Redirecting…" : `Upgrade to ${p.name}`}
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Billing history */}
        <section className="panel shadow-panel fade-up">
          <div className="flex items-center justify-between px-5 py-4 border-b border-lattice-line">
            <div className="eyebrow">Billing history</div>
            {history && history.count > 0 && (
              <button
                onClick={exportCsv}
                disabled={busy !== null}
                className="text-sm text-lattice-cyan hover:text-lattice-cyan/80"
              >
                {busy === "csv" ? "Preparing…" : "Export CSV ↓"}
              </button>
            )}
          </div>

          {history && history.count > 0 ? (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Event</th>
                    <th>Plan</th>
                    <th className="text-right">When</th>
                  </tr>
                </thead>
                <tbody>
                  {history.events.map((e, i) => (
                    <tr key={`${e.event_type}-${e.created_at}-${i}`}>
                      <td className="font-medium">{e.event_type}</td>
                      <td>
                        {e.plan ? (
                          <span className="pill">{e.plan}</span>
                        ) : (
                          <span className="text-lattice-dim">—</span>
                        )}
                      </td>
                      <td className="text-right tnum text-xs text-lattice-muted">
                        {formatDate(e.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : historyLocked ? (
            <div className="px-5 py-10 text-center">
              <p className="text-sm text-lattice-muted">
                The billing audit trail is a Professional feature.
              </p>
              <Link href="/pricing" className="btn btn-primary mt-5">
                See plans
              </Link>
            </div>
          ) : (
            <div className="px-5 py-10 text-center text-sm text-lattice-muted">
              No billing events yet — plan changes and subscription updates will
              appear here with their timestamps.
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
