"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchPlans, Plan, PlansResponse, errorDetail } from "@/lib/billing";

const DOCS_URL = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/docs`;

/**
 * Stripe Payment Links (zero code) — set any of these in frontend/.env.local (or Vercel env).
 * If unset, the UI falls back to a “contact to book” CTA (no broken buttons).
 *
 * Suggested env names:
 *   NEXT_PUBLIC_AUDIT_LINK        (single link for all audit packages)
 *   NEXT_PUBLIC_AUDIT_LINK_STARTER
 *   NEXT_PUBLIC_AUDIT_LINK_GROWTH
 *   NEXT_PUBLIC_AUDIT_LINK_TEAM
 *
 * After creating links in Stripe Dashboard → Payment Links, paste the https://buy.stripe.com/... URLs.
 */
const AUDIT_LINK_DEFAULT = process.env.NEXT_PUBLIC_AUDIT_LINK || "";
const AUDIT_LINK_STARTER = process.env.NEXT_PUBLIC_AUDIT_LINK_STARTER || AUDIT_LINK_DEFAULT;
const AUDIT_LINK_GROWTH = process.env.NEXT_PUBLIC_AUDIT_LINK_GROWTH || AUDIT_LINK_DEFAULT;
const AUDIT_LINK_TEAM = process.env.NEXT_PUBLIC_AUDIT_LINK_TEAM || AUDIT_LINK_DEFAULT;

const AUDIT_CONTACT_EMAIL = process.env.NEXT_PUBLIC_AUDIT_CONTACT_EMAIL || "ssanju200610@gmail.com";
const AUDIT_CONTACT_WHATSAPP = process.env.NEXT_PUBLIC_AUDIT_CONTACT_WHATSAPP || ""; // e.g. https://wa.me/91XXXXXXXXXX

function mailtoHref(subject: string) {
  return `mailto:${AUDIT_CONTACT_EMAIL}?subject=${encodeURIComponent(subject)}`;
}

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
            <Link href="/book" className="btn btn-primary text-sm">
              Book an Audit
            </Link>
            <Link href="/login" className="text-lattice-text transition-colors hover:text-lattice-cyan">
              Sign in
            </Link>
          </nav>
        </div>
      </header>

      <section className="bg-grid">
        <div className="mx-auto max-w-6xl px-6 pb-10 pt-16 text-center md:pb-14 md:pt-20">
          <p className="eyebrow fade-up">Pricing</p>
          <h1 className="mx-auto mt-5 max-w-3xl text-3xl font-semibold leading-[1.08] tracking-[-0.03em] fade-up md:text-5xl [animation-delay:60ms]">
            Get clarity on quantum risk — now.
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-lattice-muted fade-up [animation-delay:120ms]">
            Start with a done-for-you <span className="text-lattice-text">Quantum Readiness Audit</span> (report + CBOM + PDF + roadmap),
            or use the self-serve platform to scan and track over time.
          </p>
        </div>
      </section>

      {/* Done-for-you audit (services-first, revenue now) */}
      <section className="mx-auto max-w-6xl px-6 pb-16">
        <div className="panel shadow-panel fade-up p-6 md:p-8 [animation-delay:180ms]">
          <div className="flex flex-col gap-6 md:flex-row md:items-start md:justify-between">
            <div className="max-w-2xl">
              <p className="eyebrow">Done-for-you audit</p>
              <h2 className="mt-3 text-2xl font-semibold tracking-tight md:text-3xl">
                Quantum Readiness Audit
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-lattice-muted md:text-base">
                Evidence-based assessment of your crypto exposure (TLS/certs + visible signals), delivered as an
                actionable pack your team can execute. Built for teams that want answers fast — not another dashboard
                to learn first.
              </p>
              <ul className="mt-5 grid gap-2.5 text-sm text-lattice-muted sm:grid-cols-2">
                {[
                  "Quantum risk report (PDF) with clear priorities",
                  "CBOM-style inventory of observed crypto signals",
                  "Remediation plan + crypto-agility next steps",
                  "Executive summary for leadership",
                ].map((t) => (
                  <li key={t} className="flex gap-2.5">
                    <span className="text-lattice-cyan" aria-hidden="true">✓</span>
                    <span>{t}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-5 text-xs leading-relaxed text-lattice-dim">
                Honest scope: we identify and prioritize risk from what we can observe and what you share. This is not a
                guarantee of absolute security and not legal advice. Liability is limited to the fee paid for the
                engagement.
              </p>
            </div>

            <div className="w-full md:max-w-sm">
              <div className="rounded-lg border border-lattice-line bg-lattice-bg/40 p-5">
                <div className="eyebrow">Packages (INR)</div>
                <div className="mt-4 space-y-4">
                  <AuditTier
                    name="Starter"
                    price="₹25,000"
                    desc="1 domain + up to 3 subdomains. Best for a quick clarity pass."
                    href={AUDIT_LINK_STARTER}
                    cta="Book Starter"
                    subject="Lattice Audit — Starter"
                  />
                  <div className="border-t border-lattice-line pt-4">
                    <AuditTier
                      name="Growth"
                      price="₹40,000"
                      desc="Up to 3 domains/assets + prioritized 90-day roadmap. Recommended."
                      href={AUDIT_LINK_GROWTH}
                      cta="Book Growth"
                      subject="Lattice Audit — Growth"
                      featured
                    />
                  </div>
                  <div className="border-t border-lattice-line pt-4">
                    <AuditTier
                      name="Team"
                      price="₹50,000"
                      desc="Up to 6 assets + two working sessions + ownership mapping."
                      href={AUDIT_LINK_TEAM}
                      cta="Book Team"
                      subject="Lattice Audit — Team"
                    />
                  </div>
                </div>

                {!AUDIT_LINK_STARTER && !AUDIT_LINK_GROWTH && !AUDIT_LINK_TEAM && (
                  <div className="mt-5 rounded-md border border-lattice-line bg-lattice-bg p-4">
                    <p className="text-sm text-lattice-muted">
                      Payment links aren&apos;t set on this site yet. Book by email{AUDIT_CONTACT_WHATSAPP ? " or WhatsApp" : ""} and we&apos;ll
                      send a confirmation + payment link.
                    </p>
                    <div className="mt-3 flex flex-col gap-2">
                      <a className="btn btn-primary w-full justify-center" href={mailtoHref("Lattice Audit — Inquiry")}>
                        Email to book
                      </a>
                      {AUDIT_CONTACT_WHATSAPP ? (
                        <a className="btn btn-ghost w-full justify-center" href={AUDIT_CONTACT_WHATSAPP} target="_blank" rel="noreferrer">
                          WhatsApp
                        </a>
                      ) : null}
                    </div>
                    <p className="mt-3 text-xs text-lattice-dim">
                      Tip: create Stripe Payment Links, then set <span className="font-mono">NEXT_PUBLIC_AUDIT_LINK_*</span> (see{" "}
                      <span className="font-mono">frontend/app/pricing/page.tsx</span> header comments).
                    </p>
                  </div>
                )}

                {(AUDIT_LINK_STARTER || AUDIT_LINK_GROWTH || AUDIT_LINK_TEAM) && (
                  <p className="mt-4 text-xs text-lattice-dim">
                    Payments are processed securely by Stripe. You’ll receive confirmation by email after checkout.
                  </p>
                )}
              </div>

              <div className="mt-4 text-xs text-lattice-dim">
                Full details: <span className="text-lattice-muted">docs/AUDIT-OFFER-30K.md</span> in the repo (shareable one-pager).
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Self-serve SaaS */}
      <section className="mx-auto max-w-6xl px-6 pb-10">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Self-serve platform</p>
            <h2 className="mt-3 text-xl font-semibold tracking-tight md:text-2xl">Scan anytime, track over time</h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-lattice-muted">
              Use the Lattice web app to run scans, view results, export CBOM/PDF, and (on paid tiers) keep history and
              higher limits.
            </p>
          </div>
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
            In-app card checkout for SaaS plans isn&apos;t configured yet — accounts can still be created on the free
            Starter plan. For the done-for-you audit above, use the Stripe Payment Link buttons when available.
          </p>
        )}
      </section>
    </div>
  );
}

function AuditTier({
  name,
  price,
  desc,
  href,
  cta,
  subject,
  featured,
}: {
  name: string;
  price: string;
  desc: string;
  href: string;
  cta: string;
  subject: string;
  featured?: boolean;
}) {
  const hasHref = Boolean(href);
  return (
    <div className={featured ? "rounded-md border border-lattice-cyan/40 bg-lattice-bg p-4" : ""}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-lattice-text">{name}</span>
            {featured ? <span className="pill pill-accent">Recommended</span> : null}
          </div>
          <div className="mt-1 text-xs leading-relaxed text-lattice-muted">{desc}</div>
        </div>
        <div className="tnum text-sm font-semibold text-lattice-text">{price}</div>
      </div>
      <div className="mt-4">
        {hasHref ? (
          <a className={`btn w-full justify-center ${featured ? "btn-primary" : "btn-ghost"}`} href={href} target="_blank" rel="noreferrer">
            {cta}
          </a>
        ) : (
          <a className={`btn w-full justify-center ${featured ? "btn-primary" : "btn-ghost"}`} href={mailtoHref(`Lattice Audit — ${subject}`)}>
            Email to book
          </a>
        )}
      </div>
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
