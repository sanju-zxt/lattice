"use client";
import { useState } from "react";
import Link from "next/link";
import api from "@/lib/api";

export default function ScanPage() {
  const [domain, setDomain] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [scanType, setScanType] = useState("network");
  const [scanning, setScanning] = useState(false);
  const [scanId, setScanId] = useState(null);
  const [progress, setProgress] = useState({ network: 0, code: 0, cert: 0, container: 0 });
  const [error, setError] = useState("");

  const startScan = async (e: any) => {
    e.preventDefault();
    if (!domain && !githubUrl) { setError("Enter a domain or GitHub URL"); return; }
    setError(""); setScanning(true);

    try {
      const { data } = await api.post("/scan/start", {
        domain, github_url: githubUrl || null,
        scan_network: scanType === "network" || scanType === "all",
        scan_code: scanType === "code" || scanType === "all",
        scan_certs: scanType === "certs" || scanType === "all",
        scan_containers: scanType === "containers" || scanType === "all",
      });
      setScanId(data.scan_id);

      // Poll progress
      const poll = setInterval(async () => {
        try {
          const { data: status } = await api.get(`/scan/${data.scan_id}`);
          setProgress({
            network: status.network_progress || 0,
            code: status.code_progress || 0,
            cert: status.cert_progress || 0,
            container: status.container_progress || 0,
          });
          if (status.status === "completed") {
            clearInterval(poll);
            window.location.href = `/results/${data.scan_id}`;
          }
          if (status.status === "failed") {
            clearInterval(poll);
            setError("Scan failed. Please try again.");
            setScanning(false);
          }
        } catch {}
      }, 2000);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to start scan");
      setScanning(false);
    }
  };

  const overallProgress = Math.round((progress.network + progress.code + progress.cert + progress.container) / 4);

  return (
    <div className="min-h-screen bg-[#080C18] text-white p-8">
      <div className="max-w-3xl mx-auto">
        <Link href="/dashboard" className="text-[#00D4FF] text-sm mb-6 inline-block">← Back to Dashboard</Link>
        <h1 className="text-3xl font-bold mb-2">Start Quantum Security Scan</h1>
        <p className="text-gray-400 mb-8">Scan your infrastructure for quantum-vulnerable cryptography</p>

        {!scanning ? (
          <form onSubmit={startScan} className="space-y-6">
            <div>
              <label className="block text-sm font-medium mb-2">Domain</label>
              <input type="text" value={domain} onChange={(e) => setDomain(e.target.value)}
                placeholder="example.com"
                className="w-full bg-[#0A0F1E] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">GitHub URL (optional)</label>
              <input type="text" value={githubUrl} onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/org/repo"
                className="w-full bg-[#0A0F1E] border border-gray-700 rounded-lg px-4 py-3 focus:border-[#00D4FF] focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">Scan Type</label>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {["network", "code", "certs", "all"].map((type) => (
                  <button key={type} type="button" onClick={() => setScanType(type)}
                    className={`p-3 rounded-lg border text-sm font-medium capitalize transition ${
                      scanType === type ? "border-[#00D4FF] bg-[#00D4FF]/10 text-[#00D4FF]" : "border-gray-700 bg-[#0A0F1E] text-gray-400 hover:border-gray-500"
                    }`}>
                    {type === "certs" ? "Certificates" : type === "all" ? "Full Scan" : type}
                  </button>
                ))}
              </div>
            </div>
            {error && <p className="text-[#FF4444] text-sm">{error}</p>}
            <button type="submit" className="w-full bg-[#00D4FF] text-[#080C18] font-bold py-3 rounded-lg hover:bg-[#00B8D9] transition">
              Start Scan
            </button>
          </form>
        ) : (
          <div className="space-y-6">
            <div className="bg-[#0A0F1E] border border-gray-700 rounded-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <span className="text-lg font-bold">Scanning {domain || "repository"}...</span>
                <span className="text-[#00D4FF] font-mono">{overallProgress}%</span>
              </div>
              <div className="w-full bg-gray-800 rounded-full h-3 mb-6">
                <div className="bg-[#00D4FF] h-3 rounded-full transition-all duration-500" style={{ width: `${overallProgress}%` }} />
              </div>

              <div className="space-y-4">
                {[
                  { key: "network", label: "Network / TLS", icon: "🌐" },
                  { key: "cert", label: "Certificates", icon: "🔒" },
                  { key: "code", label: "Source Code", icon: "💻" },
                  { key: "container", label: "Containers", icon: "📦" },
                ].map(({ key, label, icon }) => (
                  <div key={key} className="flex items-center gap-3">
                    <span className="text-lg">{icon}</span>
                    <span className="text-sm text-gray-300 w-32">{label}</span>
                    <div className="flex-1 bg-gray-800 rounded-full h-2">
                      <div className={`h-2 rounded-full transition-all duration-500 ${
                        progress[key as keyof typeof progress] >= 100 ? "bg-[#00FF88]" : "bg-[#00D4FF]"
                      }`} style={{ width: `${progress[key as keyof typeof progress]}%` }} />
                    </div>
                    <span className="text-xs text-gray-500 w-10 text-right">{progress[key as keyof typeof progress]}%</span>
                  </div>
                ))}
              </div>
            </div>
            <p className="text-gray-500 text-sm text-center">Scanning... You'll be redirected to results when complete.</p>
          </div>
        )}
      </div>
    </div>
  );
}