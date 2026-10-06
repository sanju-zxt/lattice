"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: any) => {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("lattice_token", data.access_token);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Login failed");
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
        <div className="w-full max-w-[400px] fade-up">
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
            <p className="eyebrow">Sign in</p>
            <h1 className="mt-3 text-2xl font-semibold tracking-[-0.02em]">
              Welcome back
            </h1>

            <form onSubmit={submit} className="mt-7 space-y-4">
              <div>
                <label
                  htmlFor="email"
                  className="mb-1.5 block text-[13px] font-medium text-lattice-text"
                >
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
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
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="field"
                />
              </div>
              {error && <p className="text-sm text-lattice-crit">{error}</p>}
              <button
                type="submit"
                disabled={loading}
                className="btn btn-primary w-full"
              >
                {loading ? "Signing in…" : "Sign in"}
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-lattice-muted">
              New to Lattice?{" "}
              <Link
                href="/register"
                className="font-medium text-lattice-text transition-colors hover:text-lattice-cyan"
              >
                Create account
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
