# Q-Hack India 2026 — Lattice 3-Minute Demo Script

**Track:** Quantum Security & Cryptography
**Deliverable:** ≤3:00 demo video, screen recording + **human voiceover required**.
**Style note (hard rule):** No AI avatars. No TTS / synthetic voice. One real
human, one take (or one clean edit pass). If a line can't be spoken naturally, cut it.

**Environments**
- Frontend: `http://localhost:3000` (Next.js)
- Backend: `http://localhost:8000` (FastAPI — interactive docs at `http://localhost:8000/docs`)

**Exact routes used in this demo (verify before recording):**

| Step | Route | Detail |
|---|---|---|
| Login | `POST /auth/login` → `/dashboard` | JWT stored as `lattice_token` |
| Scan | `POST /scan/start` | body field is **`domain`** (not `target`) |
| Poll | `GET /scan/{scan_id}` | drives the four progress bars |
| Results | `GET /results/{scan_id}` | risk score + findings table |
| CBOM | `GET /results/{scan_id}/cbom` | CycloneDX 1.6 JSON → downloads `cbom-{scan_id}.json` |
| PDF | `GET /reports/{scan_id}/pdf` | downloads `lattice-report-{scan_id}.pdf` |
| Dashboard | `GET /dashboard/stats` | fired by the dashboard page on load |
| Quantum | `GET /quantum/circuits`, `POST /quantum/shor/factor`, `GET /quantum/grover`, `POST /quantum/assess` | shown from `/docs` **only if backend is running** |

---

## 1. Three-minute outline

| Time | Block | Screen | Goal |
|---|---|---|---|
| 0:00–0:30 | **Intro** | Landing page `localhost:3000` hero | Name, one-line promise, roadmap of the 3 min |
| 0:30–1:00 | **Problem** | Landing page scroll → "Every one of these breaks in a quantum world" panels | Shor breaks RSA/ECDSA, 2030 deadline, harvest-now-decrypt-later |
| 1:00–2:30 | **Demo** | `/login` → `/dashboard` → `/scan` → `/results/{scan_id}` → CBOM + PDF → `/docs` quantum panels | Live proof: login, scan, results, artifacts, executed Shor/Grover circuits |
| 2:30–3:00 | **Impact** | `/dashboard` (stats from `GET /dashboard/stats`) + Layer product cards | Estate-wide view, six replacement products, closing line |

**Word budget (human voice ≈ 130 wpm):** Intro ~66 · Problem ~75 · Demo ~195 · Impact ~65.
Print this file, do two rehearsal passes, then record.

---

## 2. Pre-flight checklist (do BEFORE hitting record)

1. **PostgreSQL up:** service `postgresql-x64-17` running (`net start postgresql-x64-17` if not).
2. **Backend up:** in `C:\Users\Sanju\lattice\backend` →
   `python -m uvicorn main:app --host 127.0.0.1 --port 8000`.
   Verify `http://localhost:8000/health` returns `"quantum_ready": true`.
3. **Frontend up:** in `C:\Users\Sanju\lattice\frontend` → `npm run dev`.
   Verify `http://localhost:3000` loads.
4. **Warm the quantum engine off-camera (once):** open `http://localhost:8000/docs`,
   run `GET /quantum/circuits` one time. Qiskit's first import is slow (~10–20 s);
   after the warm-up the on-camera Shor execution is fast. The on-camera run is still
   a real live execution — warming only pays the import cost in advance.
5. **Tabs open, left to right:**
   - **Tab A:** `http://localhost:3000` (logged OUT — login must be shown live)
   - **Tab B:** `http://localhost:8000/docs`, **quantum** tag expanded,
     `POST /quantum/shor/factor` opened, body `{"number": 15, "shots": 4096}` typed
     in the Execute-it field but **not** executed yet
   - **Tab C (insurance):** `/dashboard` after a prior login — only used by fallback F3
6. **Demo domain:** `example.com` (responds fast). Rehearse once — the scan must
   complete in <25 s or use fallback F2.
7. **Downloads folder empty** so the CBOM/PDF downloads are visibly new.
8. **Browser:** 110 % zoom, bookmarks bar hidden, notifications off, cursor
   highlight on, dark theme (default).
9. **Mic check**, then speak at ~130 wpm. The script includes breathing room
   during the scan-loading screen.

---

## 3. Full script

Per beat: **SHOT** (framing/cut) → **ACTION** (exact clicks/routes) →
**NARRATION** (verbatim; word count in brackets).

---

### BLOCK 1 — INTRO · 0:00–0:30

**SHOT 1A (0:00–0:30):** Full-screen browser, landing page `localhost:3000` hero —
"The quantum threat ends **today.**" with the badge "Post-Quantum Security —
FIPS 203 / 204 / 205" visible. Slow 2-second push-in on the headline. No cuts.

**ACTION:**
- Browser resting at `http://localhost:3000` (logged out).
- Cursor circles the headline once, then rests beside the sub-copy.

**NARRATION:**
> This is Lattice — post-quantum risk intelligence for the systems you already run.
> Give it a domain, and it finds the RSA and ECDSA inside your estate, tells you
> which of them a quantum computer breaks, and hands you the fix. In the next three
> minutes I'll sign in, run a live scan, and show you the report, the crypto bill of
> materials, and the quantum evidence behind every number. **[66]**

---

### BLOCK 2 — PROBLEM · 0:30–1:00

**SHOT 2A (0:30–0:45):** One smooth scroll down to the red-banner section
"EVERY ONE OF THESE BREAKS IN A QUANTUM WORLD".

**SHOT 2B (0:45–1:00):** Hold on the six timeline panels (2029 / 2029 / 2030 /
Now / 2031 / Continuous). Cursor taps "Now — 411M certificates…" then
"2031 — RSA-4096 … falls to Shor's algorithm".

**ACTION:**
- Scroll `localhost:3000` to the `#known` section.
- Point at, in order: "Now · 411M certificates already issued with quantum-vulnerable
  signatures" → "2031 · RSA-4096 … falls to Shor's algorithm" → "Continuous ·
  Hybrid attacker: steal today's traffic, decrypt it after quantum arrives".

**NARRATION:**
> Here's the problem. Everything you encrypt today rests on RSA and ECDSA — and
> Shor's algorithm ends both. NIST says they must be gone by 2030. Over four hundred
> million certificates already carry signatures that break. And attackers aren't
> waiting: they harvest your encrypted traffic now and decrypt it the day a quantum
> computer arrives. So every security team has the same question — what inside my
> estate breaks first? Almost nobody can answer it. **[75]**

*(Running long? Cut "Almost nobody can answer it." → 68 words.)*

---

### BLOCK 3 — DEMO · 1:00–2:30

Sub-beats: **D1 login 1:00–1:15 · D2 scan 1:15–1:40 · D3 results 1:40–2:05 ·
D4 CBOM+PDF 2:05–2:18 · D5 quantum panels 2:18–2:30 (conditional — §4 fallbacks).**

---

#### D1 — Login · 1:00–1:15

**SHOT D1:** Full-screen `http://localhost:3000/login` — Lattice ▲ logo,
"Welcome back" card. Typing visible.

**ACTION:**
1. Navigate to `http://localhost:3000/login`.
2. Type the demo email + password (do **not** narrate the password; autofill is fine).
3. Click **Sign in** → `POST /auth/login` → redirects to `/dashboard`, which fires
   `GET /dashboard/stats` and `GET /auth/me`.
4. Hold ~2 s on the four stat cards (Total scans / Avg risk score / Vulnerable
   findings / Layer active).

**NARRATION:**
> Signing in — a normal JWT session, nothing special. This lands me on the
> dashboard, and every number on this screen comes from a single call:
> `GET /dashboard/stats`. One user, one estate, one risk picture. **[37]**

---

#### D2 — Scan · 1:15–1:40

**SHOT D2a:** Click **"+ Start Scan"** (dashboard nav, top-right) → `/scan` page.
Frame the form heading "Start Quantum Security Scan".

**ACTION:**
1. Click **+ Start Scan** → `http://localhost:3000/scan`.
2. In the **Domain** field, type `example.com`.
3. Click **Full Scan** in the Scan Type row.
4. Click **Start Scan** → `POST /scan/start` with `{"domain": "example.com", ...}`.
5. Progress view appears: overall % + four bars — Network / TLS, Certificates,
   Source Code, Containers (polled via `GET /scan/{scan_id}` every 2 s).

**SHOT D2b:** Hold on the four moving bars for ~3 s — this loading screen **is**
the honesty signal; do not cut it. When status hits `completed` the page
auto-redirects to `/results/{scan_id}` (`GET /results/{scan_id}`).

**NARRATION:**
> One scan starts with one field. I type the domain, choose a full scan, hit start —
> and that's a single POST to `/scan/start` carrying just the domain. Lattice now
> enumerates certificates, TLS, source code and containers in parallel; those four
> bars are real scanner progress, polled from the API, and the results page is
> already loading. **[58]**

---

#### D3 — Results · 1:40–2:05

**SHOT D3a:** Results page lands — frame the top row: title
"Scan Results: example.com", **Risk Score** card (big colored number), severity
pie, findings-by-algorithm bar chart.

**ACTION:**
1. Cursor circles the **Risk Score** card (0–100; red ≥80, orange ≥50, green <25).
2. Cursor sweeps the **Findings by Severity** pie (Critical/High/Medium/Low/Safe).
3. Scroll to **All Findings** table. Point down the columns in order:
   Severity → Algorithm → Location → **Break Year** → **Fix** → **Effort**.

**SHOT D3b:** Close-up hold on 2–3 rows, making "RSA-2048 / ECDSA-P256",
the break-year estimate, and the recommended fix legible.

**NARRATION:**
> Here's the answer. One risk score, zero to a hundred. Every finding carries the
> algorithm, where it lives, the year it breaks, the recommended fix, and an effort
> estimate in days. This table is the reply to "what breaks first" — and every row
> is evidence-backed: severity never moves without an explanation attached. **[56]**

---

#### D4 — CBOM + PDF · 2:05–2:18

**SHOT D4:** Top-right of results — the two buttons:
"📥 Download CBOM" (violet outline) and "📄 Download PDF" (cyan).

**ACTION:**
1. Click **📥 Download CBOM** → `GET /results/{scan_id}/cbom` → file
   `cbom-{scan_id}.json` downloads. Open it (browser tab is fine).
2. Point at: `"bomFormat": "CycloneDX"`, `"specVersion": "1.6"`,
   `"metadata.quantum_risk_score"`, `"migration_roadmap"` phase_1…phase_4.
3. Back on results, click **📄 Download PDF** → `GET /reports/{scan_id}/pdf` →
   file `lattice-report-{scan_id}.pdf` downloads. Open it, scroll one page:
   header, risk score, findings table.

**NARRATION:**
> Two clicks out. The CBOM — CycloneDX one-point-six — lists every cryptographic
> asset, the quantum risk score, and a four-phase migration roadmap. The PDF is the
> compliance report your CISO signs. Same scan, same numbers, three formats. **[46]**

---

#### D5 — Quantum panels (backend running only) · 2:18–2:30

**SHOT D5:** Switch to Tab B — `http://localhost:8000/docs`, **quantum** tag
expanded. `POST /quantum/shor/factor` open with `{"number": 15, "shots": 4096}`.

**ACTION:**
1. Click **Execute** → watch the response appear (a few seconds after warm-up).
2. Point at the response JSON fields: `"factored": true`, `"factors": [3, 5]`,
   `"period"` (verified: `pow(base, period, N) == 1`), `"circuit_executed": true`,
   `"method"` naming the quantum circuit.
3. *(If time permits — 2 s)* point at `GET /quantum/grover` sitting right below it
   in the same tag: "measured, not modelled".

**NARRATION:**
> And none of this is opinion. The quantum engine runs actual circuits — Shor's
> period-finding just factored fifteen on the simulator, period verified, circuit
> executed. Grover calibrates the symmetric side against measured shots. That's where
> every verdict on that report comes from. **[50]**

**→ If the Shor response is slow, errors, or the panel is missing, do NOT improvise.
Go to §4 fallback ladder (F1 → F2 → F3) and use the matching narration.**

---

### BLOCK 4 — IMPACT · 2:30–3:00

**SHOT 4A (2:30–2:45):** Switch back to Tab A `/dashboard`. Frame the stat row +
**Recent scans** list (the scan you just ran now appears with its risk score).

**SHOT 4B (2:45–2:55):** Scroll to **"The Lattice Layer"** — six product cards
(Proxy, SDK, KMS, CA, Zero Trust, Agility).

**SHOT 4C (2:55–3:00):** Stop on the cards or return to the hero; freeze frame /
fade out on the Lattice ▲ mark.

**ACTION:**
1. Navigate to `http://localhost:3000/dashboard` (page fires `GET /dashboard/stats`).
2. Cursor taps **Avg risk score**, then the new row under **Recent scans**.
3. Scroll to the six **Lattice Layer** cards.

**NARRATION:**
> Back on the dashboard: that scan just joined the rest of the estate — average risk,
> critical findings, and six quantum-safe products standing by to replace what Lattice
> found. Lattice doesn't claim protection it hasn't demonstrated. Scan today, migrate
> on a schedule instead of a deadline. Find your exposure in minutes — that's Lattice. **[57]**

**Total: 3:00.**

---

## 4. Fallbacks (decide BEFORE recording which rung you stop at)

**Honesty rule (project house rule):** never claim a live circuit ran when it
didn't. Every fallback below keeps the narration true.

### F1 — Backend up, but Shor response is slow or fails · 2:18–2:30

Swap D5 for one of these, in order of preference:

**F1a — Grover instead (fast, cached):** execute `GET /quantum/grover` from the
same **quantum** tag. Show the measured calibration (qubits vs Grover iterations).
> **NARRATION (F1a):** "Grover's calibration is on screen — measured shots, not
> modelled numbers. The same engine runs Shor's period-finding for the asymmetric
> side; I'm showing you the faster circuit live because the report's verdicts rest
> on both."

**F1b — Assess instead of execute:** run `POST /quantum/assess` with body
`{"algorithm": "ECDHE-RSA-AES128-GCM-SHA256"}` → the JSON verdict shows the
Shor-broken classification (effective bits 0).
> **NARRATION (F1b):** "Here's the verdict the scanner applies to every asymmetric
> finding — Shor-broken, effective bits zero. The circuit execution behind it is
> the same engine the README reproduces in six lines of Python."

**F1c — Pre-captured Shor JSON:** have a browser tab ready showing the
`POST /quantum/shor/factor` response **captured from this same endpoint earlier
today** (`circuit_executed: true`, factors `[3, 5]`, period 4 for N=15).
Say the word "captured":
> **NARRATION (F1c):** "Here's that same call's response, captured from this
> endpoint earlier today: factored, period verified, circuit executed. The README
> publishes the full six-modulus table so anyone can reproduce it."

### F2 — Scan taking too long (>25 s) · 1:15–1:40

While the live scan polls, narrate the loading bars (D2b narration covers ~15 s).
If it still hasn't completed by 1:40: go to **Dashboard → Recent scans**, click the
pre-existing completed `example.com` scan (risk 52 or 65 already in the DB) —
`GET /results/{scan_id}` loads instantly. Narration bridge:
> "While that finishes — here's an earlier run of the same scan, completed in full."
Then continue at D3. Never show a stuck 0 % bar for more than ~10 s.

### F3 — Backend completely down (frontend pages fail) · any block

1. First signal: login or scan shows a red error / redirects. Do not keep clicking.
2. Cut to Tab C (already-logged dashboard) if only some calls fail; if everything
   fails, stop the take — boot the backend (`uvicorn` command in §2) and re-record.
   The demo must show real API responses; there is no narration that rescues a dead
   API without lying.
3. If re-recording is impossible before the deadline: submit the best take up to
   the failure point plus a **spoken** (human) outro over the landing page —
   state plainly which parts were demonstrated live.

### F4 — CBOM or PDF download fails · 2:05–2:18

Show the other artifact and the raw endpoint in Tab B (`GET /results/{scan_id}/cbom`
in `/docs` with the response body on screen). Narration:
> "The CBOM call just returned the CycloneDX document — bomFormat CycloneDX, spec
> one-point-six, with the migration roadmap attached."

### F5 — `/docs` page itself won't load · 2:18–2:30

Use F1c (pre-captured JSON), then spend the remaining seconds on the results
table's **Break Year** column instead — the panel section on the landing page
(Block 2 shots) is static and always renders.

**Which rung to take:** decide during rehearsal, keep the decision to yourself
while recording, and always match the narration to what is actually on screen.

---

## 5. Timing safety net

| Symptom | Fix |
|---|---|
| Intro + Problem drift past 1:00 | Cut "Almost nobody can answer it." and start Demo at the hard timecode regardless — clock matters more than polish |
| Demo running long at D4 | Drop the PDF open; keep the CBOM and narrate "…and the same data exports as a signed PDF report" |
| Quantum segment (D5) can't fit before 2:30 | Take F1a/F1b (shorter) or fold quantum narration over the results table (Break Year column) and use F1c only if asked |
| Narration faster than 130 wpm | Slow down on Block 4 — the closing line should land at 2:55, not 2:45 |

---

## 6. Recording & delivery notes

- **Voice:** one human, recorded live over the screen capture (or one clean VO pass
  afterwards). **No AI avatar, no TTS, no synthetic voice — competition rule.**
- **Screen:** 1920×1080, single continuous capture preferred; the only acceptable
  cuts are the fallback rungs in §4 and the D2→D3 auto-redirect (never cut *away* from
  an error — fix or re-record).
- **Cursor:** keep it slow and pointed; every number you mention must be under the
  cursor when you say it.
- **What judges should be able to pause on:** login form → domain field → progress
  bars → risk score → findings table → CBOM JSON → PDF → Shor JSON with
  `circuit_executed: true` → dashboard stats.
- **Before upload:** re-run §2 items 1–3 (all three services up), confirm the
  final file is ≤3:00, and re-listen once for any sentence that claims more than
  the screen shows.


