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
    <div className="min-h-screen bg-[#080C18] grid place-items-center px-6">
      <div className="w-full max-w-md">
        <div className="flex items-center justify-center gap-2 mb-8">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-[#00D4FF] to-[#7C3AED] grid place-items-center font-black">▲</div>
          <span className="text-2xl font-bold">Lattice</span>
        </div>
        <div className="bg-[#0A0F1E] border border-gray-800 rounded-2xl p-8">
          <h1 className="text-2xl font-bold mb-6">Welcome back</h1>
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Email</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required
                className="w-full bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">Password</label>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
                className="w-full bg-[#080C18] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
            {error && <p className="text-[#FF4444] text-sm">{error}</p>}
            <button type="submit" disabled={loading}
              className="w-full bg-[#00D4FF] text-[#080C18] font-bold py-3 rounded-lg hover:bg-[#00B8D9] disabled:opacity-50">
              {loading ? "Signing in…" : "Sign in"}
            </button>
          </form>
          <div className="text-center text-sm text-gray-400 mt-6">
            New to Lattice?{" "}
            <Link href="/register" className="text-[#00D4FF] hover:text-[#00B8D9]">Create account</Link>
          </div>
        </div>
        <div className="text-center mt-6">
          <Link href="/" className="text-sm text-gray-500 hover:text-gray-300">← Back to home</Link>
        </div>
      </div>
    </div>
  );
}