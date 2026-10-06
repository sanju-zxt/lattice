"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [form, setForm] = useState({ email: "", password: "", company_name: "", full_name: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (k: string) => (e: any) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: any) => {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const { data } = await api.post("/auth/register", form);
      localStorage.setItem("lattice_token", data.access_token);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen bg-lattice-bg text-lattice-text">
      <div
        className="bg-grid pointer-events-none absolute inset-0 [mask-image:radial-gradient(75%_60%_at_50%_38%,#000,transparent)]"
        aria-hidden="true"
      />
      <div className="relative flex min-h-screen flex-col items-center justify-center px-6 py-12">
        <div className="w-full max-w-[440px] fade-up">
          <div className="mb-8 flex justify-center">
            <Link href="/" className="text-lattice-text">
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
            </Link>
          </div>

          <div className="panel p-8 shadow-panel">
            <p className="eyebrow">Create account</p>
            <h1 className="mt-3 text-2xl font-semibold tracking-[-0.02em]">
              Create your account
            </h1>
            <p className="mt-2 text-sm text-lattice-muted">Free scan · No credit card</p>

            <form onSubmit={submit} className="mt-7 space-y-4">
              <div>
                <label
                  htmlFor="company_name"
                  className="mb-1.5 block text-[13px] font-medium text-lattice-text"
                >
                  Company name
                </label>
                <input
                  id="company_name"
                  type="text"
                  value={form.company_name}
                  onChange={set("company_name")}
                  required
                  className="field"
                />
              </div>
              <div>
                <label
                  htmlFor="full_name"
                  className="mb-1.5 block text-[13px] font-medium text-lattice-text"
                >
                  Full name
                </label>
                <input
                  id="full_name"
                  type="text"
                  value={form.full_name}
                  onChange={set("full_name")}
                  required
                  className="field"
                />
              </div>
              <div>
                <label
                  htmlFor="email"
                  className="mb-1.5 block text-[13px] font-medium text-lattice-text"
                >
                  Work email
                </label>
                <input
                  id="email"
                  type="email"
                  value={form.email}
                  onChange={set("email")}
                  required
                  className="field"
                />
              </div>
              <div>
                <label
                  htmlFor="password"
                  className="mb-1.5 block text-[13px] font-medium text-lattice-text"
                >
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  minLength={8}
                  value={form.password}
                  onChange={set("password")}
                  required
                  className="field"
                />
                <p className="mt-1.5 text-xs text-lattice-dim">Min 8 characters</p>
              </div>
              {error && <p className="text-sm text-lattice-crit">{error}</p>}
              <button
                type="submit"
                disabled={loading}
                className="btn btn-primary w-full"
              >
                {loading ? "Creating…" : "Create account"}
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-lattice-muted">
              Already registered?{" "}
              <Link
                href="/login"
                className="font-medium text-lattice-text transition-colors hover:text-lattice-cyan"
              >
                Sign in
              </Link>
            </p>
          </div>

          <p className="mt-6 text-center">
            <Link
              href="/"
              className="text-sm text-lattice-dim transition-colors hover:text-lattice-muted"
            >
              ← Back to home
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
