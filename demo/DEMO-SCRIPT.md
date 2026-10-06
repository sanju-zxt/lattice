# Lattice — Q-Hack India 2026, Round 1 — 3-Minute Demo Script

Track: Quantum Security & Cryptography · Total runtime **180s exactly** · Human VO (one team member, read aloud, conversational) · 1920×1080, 30fps
Read the VO lines like you're explaining it to a friend — contractions, natural pace (~2.5 words/sec). Do not read the [VISUAL] cues aloud.

## Shot timeline

| # | Time | Dur | On screen | Voiceover |
|---|---|---|---|---|
| 1 | 0:00–0:15 | 15s | Title card: Lattice logo + tagline on `#080C18` | "Harvest now, decrypt later. Adversaries are already stockpiling encrypted traffic, waiting for a quantum computer to break it. So the real question isn't whether your stack is exposed — it's whether you can prove what's actually inside it." |
| 2 | 0:15–0:30 | 15s | Landing page `http://localhost:3000` — hero tagline "Post-quantum risk intelligence for the systems you already run" | "Most scanners stop at 'this uses RSA.' Lattice doesn't. We look at certificates, networks, containers and source code — then tell you what a cryptographically relevant quantum adversary could actually do with each finding, and what to do about it." |
| 3 | 0:30–0:55 | 25s | **MVP walkthrough:** `/dashboard` → click **New Scan** → `/scan` → type `example.com`, scan type **all** → **Start Scan** → four progress bars (network / code / cert / container) fill → auto-redirect | "Here's the actual product. I'm on the dashboard, I start a scan, type a domain, and Lattice gets to work — enumerating certificates, negotiating cipher suites, reading dependency manifests and image layers. One call to POST slash-scan-slash-start, four progress bars, and the results go straight into the risk engine." |
| 4 | 0:55–1:25 | 30s | `/results/{scan_id}`: risk score card (0–100), severity pie, **All Findings** table — scroll and hover a row showing algorithm, break year, fix, effort | "This is where we differ from a checklist. Every finding carries its reasoning — severity, explanation, evidence, and which detector produced it. Shor is binary: if it's asymmetric, it's broken, zero effective bits, no partial credit. Grover is arithmetic — AES-256 halves to 128 effective bits. And unknown stays unknown: we never round an algorithm up to safe, or down to broken." |
| 5 | 1:25–1:45 | 20s | Same results page: click **Download CBOM** (file lands in Downloads), click **Download PDF** (open it, show first page) | "From that same screen we export a CycloneDX CBOM — a machine-readable bill of materials for your cryptography — and a PDF report for the humans who don't read JSON. Both are generated from the scan you just watched. Nothing in here is hand-written." |
| 6 | 1:45–2:10 | 25s | **Architecture diagram** (slide/overlay): `scanners → engines/quantum_engine → engines/risk_scorer → CBOM · PDF · dashboard`, six product-layer chips below (KMS, CA, Proxy, Zero Trust, Agility, SDK) | "Under the hood it's one clean pipeline: scanners enumerate and classify, the quantum engine runs the Shor and Grover assessment, and the risk scorer turns that into a zero-to-hundred score with the reasoning kept attached — out comes the CBOM, the PDF, the dashboard. Six product layers sit on top, and the crypto inside them is real FIPS 203 ML-KEM-768 and FIPS 204 ML-DSA-65 code." |
| 7 | 2:10–2:35 | 25s | **Quantum proof** — terminal: run `python -c "from engines import quantum_engine as q; print(q.shor_factor(35))"` → output shows `factors [5,7]`, `period 12`, `circuit_executed True`; overlay Grover table (8 qubits: 12 iterations vs 256 queries, 21.3×, peak success 1.000) | "And we don't just cite the papers. That's Shor's period-finding circuit actually executing on Qiskit — n equals 35, it finds period twelve, verifies it classically, and factors five times seven. The Grover sweep is measured too: at 8 qubits, twelve iterations instead of 256 queries — a 21× speedup, fitted to within 7% of pi over four." |
| 8 | 2:35–3:00 | 25s | **Closing montage** (3–4s each): results page → CBOM JSON + PDF side by side → circuit output → end card (logo, tagline, GitHub link) | "So — a scan you can watch, a score you can audit, a CBOM and a PDF your auditor will accept, and quantum circuits that genuinely run instead of being name-dropped. Two hundred and thirty-five tests pass, and where Lattice can't do something yet, it says so instead of faking it. Lattice: post-quantum risk intelligence for the systems you already run." |

Sum check: 15 + 15 + 25 + 30 + 20 + 25 + 25 + 25 = **180s**.

## Record checklist (do this before hitting record)

- **Servers up:** backend `python -m uvicorn main:app --host 127.0.0.1 --port 8000` in `lattice\backend`; frontend `npm run dev` in `lattice\frontend` (→ `http://localhost:3000`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`); PostgreSQL service `postgresql-x64-17` running.
- **Sanity check:** `curl http://127.0.0.1:8000/dashboard/stats` returns 200; frontend loads.
- **Logged in already:** user `e2e@latticesecurity.io` (session/JWT fresh — re-login if unsure). Have `/dashboard` as the starting tab.
- **Completed scan ready as fallback:** two `example.com` scans exist in the DB (risk 52 & 65) — have `/results/<id>` open in a second tab so shot 4/5 survive if a live scan stalls.
- **Terminal pre-staged for shot 7:** a terminal in `lattice\backend` with the venv activated and the `shor_factor(35)` command already typed (not executed). Pre-run it once so you know the output; then Ctrl+C and re-run live.
- **Prove the tests claim:** run `python -m pytest` once before recording (expect `235 passed`); optionally have that output on screen for a split second in shot 8.
- **Screen settings:** record at 1920×1080, browser at 100% zoom, one browser window only, bookmarks bar hidden, all other tabs closed, notifications/DND on, taskbar auto-hide, light theme OFF (app is dark).
- **Downloads folder emptied** so the CBOM/PDF downloads in shot 5 are visibly new files.
- **1-take tips:** record VO and screen separately if you can (screen silent, VO over the top); speak ~5% slower than feels natural; keep a glass of water; pause 1s between shots for clean cuts; if you flub a line, clap once on the mic and keep going — the clap marks the splice point.

## Backup lines

**If running LONG (cut these, in order):**
- Shot 4: drop "And unknown stays unknown…" sentence (−7s).
- Shot 6: drop "Six product layers sit on top…" sentence (−7s).
- Shot 8: shorten to "A scan you can watch, a score you can audit, circuits that actually run. Lattice — post-quantum risk intelligence for the systems you already run." (−8s).

**If running SHORT (add these):**
- Shot 3: "The scan type, the domain, the whole thing — it's one POST with a domain field, and the frontend just polls for progress." (+6s)
- Shot 7: "Ninety-seven doesn't factor — the circuit reports it honestly instead of guessing." (+5s) *(N=97 correctly returns unfactored.)*
- Shot 8: "Pure-Python FIPS 203 and 204 today, liboqs when it loads — we label the difference instead of hiding it." (+7s)

**If a live scan fails mid-recording:** cut straight to shot 4 using the pre-opened results tab; the VO still works because shot 4 never references the live run.
