"use client";

import Link from "next/link";

export default function KanbanPage() {
  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-6">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">A</span>
            <span className="font-semibold tracking-tight">Lattice</span>
          </Link>
          <Link href="/dashboard" className="btn btn-ghost text-sm">Dashboard</Link>
        </div>
      </nav>
      <main className="mx-auto max-w-7xl px-6 py-10">
        <div className="eyebrow">Remediation</div>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">Findings Kanban</h1>
        <p className="mt-2 text-sm text-lattice-muted">Kanban view is temporarily simplified while build issues are resolved.</p>
      </main>
    </div>
  );
}
