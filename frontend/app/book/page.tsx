"use client";
import { useState, FormEvent, ChangeEvent } from "react";
import Link from "next/link";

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

type PackageId = "starter" | "growth" | "team";

const PACKAGE_LABEL: Record<PackageId, string> = {
  starter: "Starter — ₹25,000 (1 domain + up to 3 subdomains)",
  growth: "Growth — ₹40,000 (up to 3 domains/assets + 90-day roadmap)",
  team: "Team — ₹50,000 (up to 6 assets + 2 working sessions)",
};

const PACKAGE_SCOPE_HINT: Record<PackageId, string> = {
  starter: "Single product/domain. Quick clarity pass.",
  growth: "Multiple assets, serious migration planning.",
  team: "Multiple teams, need facilitation + ownership mapping.",
};

export default function BookPage() {
  const [selectedPackage, setSelectedPackage] = useState<PackageId>("growth");
  const [company, setCompany] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [domains, setDomains] = useState("");
  const [notes, setNotes] = useState("");
  const [authorized, setAuthorized] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!authorized) return;

    const body = buildEmailBody();
    const subject = `Lattice Audit Request — ${PACKAGE_LABEL[selectedPackage].split(" — ")[0]} — ${company || "Unspecified Company"}`;
    const mailto = `mailto:${process.env.NEXT_PUBLIC_AUDIT_CONTACT_EMAIL || "ssanju200610@gmail.com"}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

    // Try to copy to clipboard as backup
    try {
      await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
      setCopyStatus("copied");
      setTimeout(() => setCopyStatus("idle"), 3000);
    } catch {
      setCopyStatus("error");
    }

    // Open default mail client
    window.location.href = mailto;

    setSubmitted(true);
  };

  const buildEmailBody = () => {
    const lines = [
      "Lattice Quantum Readiness Audit — Booking Request",
      "=================================================",
      "",
      `Package: ${PACKAGE_LABEL[selectedPackage]}`,
      `Scope hint: ${PACKAGE_SCOPE_HINT[selectedPackage]}`,
      "",
      "--- Contact ---",
      `Company: ${company || "(not provided)"}`,
      `Name: ${contactName || "(not provided)"}`,
      `Email: ${contactEmail || "(not provided)"}`,
      `Phone/WhatsApp: ${contactPhone || "(not provided)"}`,
      "",
      "--- Scope ---",
      `Domains/Subdomains (one per line):`,
      domains.trim() || "(not provided)",
      "",
      "--- Additional Notes ---",
      notes.trim() || "(none)",
      "",
      "--- Authorization ---",
      "I confirm I am authorized to request assessment of the listed assets and will provide access/info as needed for the agreed scope.",
      "",
      "--- Next Steps ---",
      "Lattice will reply within 1 business day to confirm scope, timeline, and send the payment link (50% to start, 50% on delivery).",
      "",
      "--- Reference ---",
      "Offer details: https://github.com/sanju-zxt/lattice/blob/master/docs/AUDIT-OFFER-30K.md",
      "Pricing page: https://lattice-black.vercel.app/pricing",
    ];
    return lines.join("\n");
  };

  const copyToClipboard = async () => {
    const body = buildEmailBody();
    const subject = `Lattice Audit Request — ${PACKAGE_LABEL[selectedPackage].split(" — ")[0]} — ${company || "Unspecified Company"}`;
    const full = `Subject: ${subject}\n\n${body}`;
    try {
      await navigator.clipboard.writeText(full);
      setCopyStatus("copied");
      setTimeout(() => setCopyStatus("idle"), 3000);
    } catch {
      setCopyStatus("error");
    }
  };

  if (submitted) {
    return (
      <div className="min-h-screen bg-lattice-bg text-lattice-text">
        <header className="sticky top-0 z-40 border-b border-lattice-line bg-lattice-bg">
          <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
            <Link href="/" className="text-lattice-text"><Wordmark /></Link>
            <nav className="flex items-center gap-6 text-sm">
              <a href={DOCS_URL} className="text-lattice-muted hover:text-lattice-cyan">Docs</a>
              <Link href="/pricing" className="text-lattice-text hover:text-lattice-cyan">Pricing</Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-2xl px-6 py-16 text-center">
          <div className="panel shadow-panel p-8 fade-up">
            <svg className="mx-auto h-14 w-14 text-lattice-ok" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <h1 className="mt-5 text-2xl font-semibold tracking-tight">Request sent</h1>
            <p className="mt-3 text-lattice-muted">
              Your default email client should have opened with a pre-filled request.
              We&apos;ll reply within 1 business day to confirm scope, timeline, and send the payment link.
            </p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
              <Link href="/pricing" className="btn btn-primary">Back to Pricing</Link>
              <Link href="/" className="btn btn-ghost">Home</Link>
            </div>
            <p className="mt-6 text-xs text-lattice-dim">
              If the email didn&apos;t open, you can copy the full request below and paste it into your email client.
            </p>
            <button onClick={copyToClipboard} className="btn btn-ghost mt-4" disabled={copyStatus === "copied"}>
              {copyStatus === "copied" ? "✓ Copied!" : copyStatus === "error" ? "Failed — select & copy manually" : "Copy request to clipboard"}
            </button>
            <pre className="mt-4 text-xs text-left bg-lattice-bg border border-lattice-line rounded p-4 overflow-auto max-h-60 whitespace-pre-wrap" style={{fontFamily: "inherit"}}>
              {buildEmailBody()}
            </pre>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <header className="sticky top-0 z-40 border-b border-lattice-line bg-lattice-bg">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="text-lattice-text"><Wordmark /></Link>
          <nav className="flex items-center gap-6 text-sm">
            <a href={DOCS_URL} className="text-lattice-muted hover:text-lattice-cyan">Docs</a>
            <Link href="/pricing" className="text-lattice-text hover:text-lattice-cyan">Pricing</Link>
          </nav>
        </div>
      </header>

      <section className="bg-grid">
        <div className="mx-auto max-w-2xl px-6 pb-10 pt-16 text-center">
          <p className="eyebrow fade-up">Book an Audit</p>
          <h1 className="mx-auto mt-5 max-w-3xl text-3xl font-semibold leading-[1.08] tracking-[-0.03em] fade-up md:text-4xl">
            Reserve your Quantum Readiness Audit
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-lattice-muted fade-up">
            Fill in the scope, we&apos;ll confirm within 1 business day, then send the payment link (50% start / 50% delivery).
          </p>
        </div>
      </section>

      <section className="mx-auto max-w-2xl px-6 pb-16">
        <form onSubmit={handleSubmit} className="panel shadow-panel p-6 md:p-8 fade-up space-y-6">
          {/* Package selector */}
          <fieldset>
            <legend className="eyebrow">Select package</legend>
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              {(["starter", "growth", "team"] as PackageId[]).map((pkg) => (
                <label
                  key={pkg}
                  className={`relative cursor-pointer rounded-lg border-2 p-4 transition-colors ${
                    selectedPackage === pkg
                      ? "border-lattice-cyan bg-lattice-cyan/5"
                      : "border-lattice-line hover:border-lattice-dim"
                  }`}
                >
                  <input
                    type="radio"
                    name="package"
                    value={pkg}
                    checked={selectedPackage === pkg}
                    onChange={() => setSelectedPackage(pkg)}
                    className="sr-only"
                  />
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{PACKAGE_LABEL[pkg].split(" — ")[0]}</span>
                    <span className="tnum text-sm font-semibold text-lattice-text">
                      {PACKAGE_LABEL[pkg].match(/₹[\d,]+/)?.[0] || ""}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-lattice-muted">{PACKAGE_SCOPE_HINT[pkg]}</p>
                  {selectedPackage === pkg && (
                    <span className="absolute -top-2 -right-2 h-5 w-5 rounded-full bg-lattice-cyan text-lattice-bg text-[10px] font-bold grid place-items-center">✓</span>
                  )}
                </label>
              ))}
            </div>
          </fieldset>

          {/* Contact */}
          <fieldset>
            <legend className="eyebrow">Contact</legend>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="block text-sm font-medium mb-1">Company / Organization</label>
                <input
                  type="text"
                  value={company}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setCompany(e.target.value)}
                  className="input w-full"
                  placeholder="Acme Corp"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Your Name</label>
                <input
                  type="text"
                  value={contactName}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setContactName(e.target.value)}
                  className="input w-full"
                  placeholder="Ada Lovelace"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Email</label>
                <input
                  type="email"
                  value={contactEmail}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setContactEmail(e.target.value)}
                  className="input w-full"
                  placeholder="ada@acme.com"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Phone / WhatsApp (optional)</label>
                <input
                  type="tel"
                  value={contactPhone}
                  onChange={(e: ChangeEvent<HTMLInputElement>) => setContactPhone(e.target.value)}
                  className="input w-full"
                  placeholder="+91 9XXXXXXXXX"
                />
              </div>
            </div>
          </fieldset>

          {/* Scope */}
          <fieldset>
            <legend className="eyebrow">Scope — Domains &amp; Subdomains</legend>
            <p className="mt-2 text-sm text-lattice-muted">
              One per line. Include <code className="bg-lattice-bg px-1 rounded font-mono text-xs">example.com</code> and any
              subdomains you want assessed (<code className="bg-lattice-bg px-1 rounded font-mono text-xs">api.example.com</code>).
            </p>
            <textarea
              value={domains}
              onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setDomains(e.target.value)}
              rows={5}
              className="input w-full mt-3 font-mono text-sm"
              placeholder="example.com
api.example.com
app.example.com
staging.example.com"
            />
            <p className="mt-2 text-xs text-lattice-dim">
              Selected package: <span className="font-mono">{PACKAGE_SCOPE_HINT[selectedPackage]}</span>
            </p>
          </fieldset>

          {/* Notes */}
          <fieldset>
            <legend className="eyebrow">Additional Notes (optional)</legend>
            <textarea
              value={notes}
              onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setNotes(e.target.value)}
              rows={3}
              className="input w-full mt-3"
              placeholder="Internal PKI, VPN, container images, SBOM available, preferred dates, compliance drivers, etc."
            />
          </fieldset>

          {/* Authorization */}
          <fieldset>
            <legend className="eyebrow">Authorization (required)</legend>
            <label className="mt-3 flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={authorized}
                onChange={(e: ChangeEvent<HTMLInputElement>) => setAuthorized(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-lattice-line text-lattice-cyan focus:ring-lattice-cyan"
                required
              />
              <span className="text-sm leading-relaxed text-lattice-muted">
                I confirm I am authorized to request assessment of the listed assets and will provide access/info as needed for the agreed scope.
              </span>
            </label>
          </fieldset>

          {/* Submit */}
          <button
            type="submit"
            disabled={!authorized}
            className="btn btn-primary w-full justify-center py-3 text-base disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Send Request → Opens Email
          </button>

          <p className="text-xs text-center text-lattice-dim">
            This opens your default email client with a pre-filled request. If it doesn&apos;t open, you can copy the
            generated email and send it manually to <a href={`mailto:${process.env.NEXT_PUBLIC_AUDIT_CONTACT_EMAIL || "ssanju200610@gmail.com"}`} className="text-lattice-cyan underline">{process.env.NEXT_PUBLIC_AUDIT_CONTACT_EMAIL || "ssanju200610@gmail.com"}</a>.
            {process.env.NEXT_PUBLIC_AUDIT_CONTACT_WHATSAPP ? (
              <> Or <a href={process.env.NEXT_PUBLIC_AUDIT_CONTACT_WHATSAPP} target="_blank" rel="noreferrer" className="text-lattice-cyan underline">WhatsApp</a>.</>
            ) : null}
          </p>
        </form>
      </section>

      <footer className="border-t border-lattice-line">
        <div className="mx-auto max-w-6xl px-6 py-8 text-center text-sm text-lattice-muted">
          <p>Questions? <a href="/pricing" className="text-lattice-cyan hover:underline">Pricing details</a> · <a href="https://github.com/sanju-zxt/lattice/blob/master/docs/AUDIT-OFFER-30K.md" target="_blank" rel="noreferrer" className="text-lattice-cyan hover:underline">Full offer (GitHub)</a></p>
          <p className="mt-1">Lattice — Post-Quantum Cryptography Readiness</p>
        </div>
      </footer>
    </div>
  );
}