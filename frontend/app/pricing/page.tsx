"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchPlans, Plan, PlansResponse, errorDetail } from "@/lib/billing";

const DOCS_URL = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/docs`;

function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
        <path d="M9 1.8 16.2 9 9 16.2 1.8 9Z" stroke="currentColor" strokeWidth="1.25" strokeLinejoin="round" />
        <circle cx="9" cy="9" r="1.7" fill="currentColor" />
      </svg>
      <span className="text-[15px] font-semibold tracking-[-0.01em]">Lattice</span>
    </span>
  );
}

export default function PricingPage() {
  const [data, setData] = useState<PlansResponse | null>(null);
  const [error, setError] = useState("");
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(Boolean(localStorage.getItem("lattice_token")));
    fetchPlans().then(setData).catch((e) => setError(errorDetail(e)));
  }, []);

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <header className="sticky top-0 z-40 border-b border-lattice-line bg-lattice-bg">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="text-lattice-text">
            <Wordmark />
          </Link>
          <nav className="flex items-center gap-6 text-sm sm:gap-7">
            <a href={DOCS_URL} className="text-lattice-muted transition-colors hover:text-lattice-cyan">
              Docs
            </a>
            <Link href="/login" className="text-lattice-text transition-colors hover:text-lattice-cyan">
              Sign in
            </Link>
          </nav>
        </div>
      </header>

      <section className="bg-grid">
        <div className="mx-auto max-w-6xl px-6 pb-16 pt-16 text-center md:pb-20 md:pt-20">
          <p className="eyebrow fade-up">Pricing</p>
          <h1 className="mx-auto mt-5 max-w-3xl text-3xl font-semibold leading-[1.08] tracking-[-0.03em] fade-up md:text-5xl [animation-delay:60ms]">
            Three plans. Same scanner, more estate.
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-lattice-muted fade-up [animation-delay:120ms]">
            Every plan scans certificates, networks, containers and code and ships the
            risk score, the CBOM and the PDF. Paid plans add volume and billing history.
          </p>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-24">
        {error && (
          <p className="mx-auto mb-8 max-w-xl border-l border-lattice-crit/60 pl-3 text-sm text-lattice-crit">
            {error}
          </p>
        )}

        {!data && !error && (
          <div className="eyebrow fade-up text-center">Loading plans…</div>
        )}

        {data && (
          <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
            {data.plans.map((plan, i) => (
              <PlanCard
                key={plan.id}
                plan={plan}
                index={i}
                signedIn={signedIn}
                checkoutEnabled={data.checkout_enabled}
              />
            ))}
          </div>
        )}

        {data && !data.checkout_enabled && (
          <p className="mx-auto mt-8 max-w-2xl text-center text-sm leading-relaxed text-lattice-dim">
            Card checkout isn&apos;t configured yet — accounts can still be created on the
            free Starter plan, and paid tiers activate when Stripe keys are set.
          </p>
        )}
      </section>
    </div>
  );
}

function PlanCard({
  plan,
  index,
  signedIn,
  checkoutEnabled,
}: {
  plan: Plan;
  index: number;
  signedIn: boolean;
  checkoutEnabled: boolean;
}) {
  const featured = plan.id === "professional";
  return (
    <div
      className={`panel shadow-panel flex flex-col p-6 fade-up ${
        featured ? "border-lattice-cyan/50" : ""
      }`}
      style={{ animationDelay: `${180 + index * 60}ms` }}
    >
      <div className="flex items-center justify-between">
        <span className="eyebrow">{plan.name}</span>
        {featured && <span className="pill pill-accent">Most popular</span>}
      </div>

      <div className="mt-4 flex items-baseline gap-1.5">
        <span className="tnum text-4xl font-semibold tracking-tight">
          ${plan.price_monthly_usd}
        </span>
        <span className="text-sm text-lattice-dim">/month</span>
      </div>
      <p className="mt-2 text-sm text-lattice-muted">{plan.tagline}</p>

      <ul className="mt-5 space-y-2.5 border-t border-lattice-line pt-5 text-sm">
        {plan.features.map((f) => (
          <li key={f} className="flex gap-2.5 text-lattice-muted">
            <span className="text-lattice-cyan" aria-hidden="true">✓</span>
            <span>{f}</span>
          </li>
        ))}
      </ul>

      <div className="mt-6 pt-1">
        {!signedIn ? (
          <Link href="/register" className="btn btn-primary w-full justify-center">
            Start free
          </Link>
        ) : plan.paid ? (
          <Link
            href="/billing"
            className={`btn w-full justify-center ${featured ? "btn-primary" : "btn-ghost"}`}
          >
            {checkoutEnabled ? "Upgrade to " + plan.name : "View plans"}
          </Link>
        ) : (
          <Link href="/dashboard" className="btn btn-ghost w-full justify-center">
            Go to dashboard
          </Link>
        )}
      </div>
    </div>
  );
}
