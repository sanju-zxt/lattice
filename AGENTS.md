# Lattice — Project Memory / Resume State

Post-Quantum Cryptography startup. Built from scratch.

## 💸 REVENUE PLAN session 2026-10-08 (real money, outside hackathons) — RESUME POINT
User confirmed (via choice prompt): **make real money with Lattice**, not just pitch it.
**DECIDED STRATEGY (services-first):**
1. **Sell the audit service now** — the scan→risk report+CBOM+PDF that already works is the product. Price **₹25–50k per audit** (Indian mid-size), $1–2.5k enterprise. 2/mo = real income. Sales hook: NIST FIPS 203–205 + RBI quantum-risk push.
2. **Stripe Payment Links (zero code)** — user opens own Stripe account → add "Book an audit" button to `/pricing`. I can wire it.
3. **SaaS later (2–6mo)** — the already-built billing (`routers/billing.py`, plans, require_plan) flips on with user's Stripe keys; realistic $49/mo × 10 ≈ $490 MRR. Requires moving off Render free (0.1 CPU, expiring DB) to ~$5/mo VPS + entity/GST first.
4. **Moat** = "NIST PQC migration-readiness" positioning; big vendors ignore the small contract.
- **Honest reality locked in** (user asked for honesty): student success odds single-digit for a scaled company, 30–50% for side income via services. Enterprise sales cycle months → services fund SaaS. Code is AI-written (me) at user's command — user CANNOT maintain/demo it yet → they must learn talk-track demo level before selling (top fix #1). User's job = sales/marketing/demos/pitch/entity/money + directing me. Never sell absolute safety (liability) — default unassessed→unknown, cap liability to fee.
- **The interview close** (user made me interviewer+defendant): answer to "this won't work" = **"go get the first ₹30k contract that disproves it — the first CTO who signs decides, not the skeptic."**
- **NEXT SESSION — FIRST ACTION (user picks):** (a) wire Stripe Payment Links on /pricing, or (b) draft the one-page ₹30k audit-service offer.
- Anything user says they were told "100% guaranteed revenue" is a mis-remembering — no such promise was made; we track checkable monthly targets instead.

## 🚀 PRODUCT + DEPLOY session 2026-10-07 — **DEPLOY COMPLETE (live)**
**Backend LIVE:** https://lattice-api-kl55.onrender.com — `/health` 200, `quantum_ready: true`, 68 routes in `/openapi.json`. 17/17 API smoke checks (landing dark #080C18 in CSS bundle, register/login/me/scan/cbom/pdf, CORS preflight `access-control-allow-origin: https://lattice-black.vercel.app` ✅).
**Frontend LIVE:** https://lattice-black.vercel.app (Vercel project `lattice` id `prj_FGtEUUdR8hRKK4VMdqb6nRoVIiWg`, `lattice.vercel.app` taken → suffix). `NEXT_PUBLIC_API_URL` env (id `1yIQw0ljvgiqWfDH`, Production+Preview scope) = the Render URL above.
Real-browser E2E on the deployed stack passed: landing load → login (`smoke-fed8a15c@latticesecurity.io` / `SmokePass123!`) → dashboard live stats (TOTAL SCANS 1, AVG RISK 10) → UI scan → results page renders (RISK 10 low, findings, CBOM/PDF buttons). Results pages are auth-guarded by design (verified redirect).
- **What fixed the failed deploy:** `No module named 'jwt'` → added `PyJWT==2.14.0` + `bcrypt==4.0.1` to `backend/requirements.txt` (bcrypt must stay <4.1 for passlib 1.7.4). CORS: added `lattice-black.vercel.app` to `allow_origins` in `backend/main.py`.
- **Shor on free Render (0.1 CPU):** N>~63 502s/starvates the instance → shipped `LATTICE_SHOR_MAX_BASES` cap in `backend/engines/quantum_engine.py` (env, default 0 = unlimited; fallbacks carry `circuit_bases_capped` flag) + test `test_circuit_budget_caps_the_prime_walk`. Set to `1` on Render via PUT-full-array env API. Verified live: 15/21/35/55 real circuits 2.6–3.6s, 49 trial-division capped, 53 prime fast fail, health stays 200. **N=97 → 502 = accepted, outside README promise (15–55); do NOT demo against deployed box.**
- **Render API notes:** env vars = PUT `/v1/services/{id}/env-vars` with FULL array of `{"key","value"}` (POST is 405; must merge existing or you clobber). Env changes do NOT auto-deploy — manual deploy (`POST /v1/services/{id}/deploys`) after each change. Free Postgres expires ≈ **2026-11-06**; 500 build-min/mo — docs-only commits still trigger rebuilds, toggle `autoDeploy` off first if switching to skip.
- **Vercel deploy:** project is NOT git-connected (`link: null`) → CLI deploys only; Root Directory = frontend, so run `vercel deploy --prod` from the repo ROOT or it fails with "Root Directory frontend does not exist". Env inlining needs rebuild with cache off if you change the URL.
- Tokens: `C:\Users\Sanju\.lattice-deploy-tokens.txt` (VERCEL_TOKEN + RENDER_KEY, revocable). Scripts live in `%TEMP%\opencode\` (`render_deploy.py` needs `-u` + `$env:RENDER_KEY`, `smoke_deploy.py`, `render_env.py`, `fetch_logs.py`, `recheck.py`, `shor_deployed.py`, `time_shor.py`).
- **Commits this session (all pushed to master, HEAD = `75f6c7d`):** `4dedf93` requirements fix, `c39a65c` CORS + DEPLOY.md, `7405cc4` gitignores, `75f6c7d` Shor cap + test. Full suite **300/300 green** (`backend/` `python -m pytest`).
- **Additions from companion session:** `demo/ui_e2e.js`/`demo/dump_result.js` were throwaway Playwright probes (deleted; `playwright` module resolves only from `demo/`). DEPLOY.md now documents actual backend URL, Shor free-tier caveats, `LATTICE_SHOR_MAX_BASES` env row.
- **Pitch assets (repo):** 10-slide deck `demo\lattice-pitch-deck.pptx` + silent 3-min demo video (`demo/lattice-demo-3min.mp4`) + shot script (`demo\DEMO-SCRIPT.md`). **USER TODO: record human voiceover over the video (mandatory, no TTS), then upload publicly.**

## ⚠️ NEVER CLAIM HACKATHON PARTICIPATION (user confirmed 2026-10-21)
There is **no** Q-Hack / Devfolio / hackathon-round participation or result for Lattice. It did not happen. Do not put it in any resume, email, LinkedIn profile, deck, README or pitch — and do not tell a recruiter "I made Round 1" or "I was selected". Lattice's proof points are: live backend + frontend URLs, 68 API routes, 300-test suite, real Shor/Grover circuits, Stripe billing, Zero Trust audit trail. That is more than enough — the deck and demo video are generic pitch assets, not a competition entry.

## 🏁 Pitch-asset + Shor-verification session — SAVED 2026-10-06 (end of session)
**Repo: pushed, clean, green.** `master` = `origin/master`
(`git@github.com:sanju-zxt/lattice.git`), HEAD **`127357e`** "Polish UI/UX, fix
Shor verification, add demo + deck; keep honest claims".
**235 tests passing** (`cd backend; python -m pytest`, exit 0).

### Deck + demo deliverables (generic pitch assets — NOT a competition entry)
All built this session:
- **Deck (10 slides):** `demo\lattice-pitch-deck.pptx` (builder: `C:\Users\Sanju\build_deck.py`,
  python-pptx, dark #080C18/cyan/violet). Honest Shor/Grover claims only.
- **Demo video (silent, 179.6s ≈ 3:00):** `demo\lattice-demo-3min.mp4`
  (recorder: `demo\record_demo.js`, playwright@1.62.1 in `demo\node_modules`).
  Flow: landing→login→dashboard→live scan→risk-65 results→CBOM/PDF→layers→
  live Shor in Swagger (`POST /quantum/shor/factor {"number":15}`)→Grover→close.
  **USER MUST RECORD HUMAN VOICEOVER** over it (no AI avatars/TTS).
  Script with 8-shot/180s timeline: `demo\DEMO-SCRIPT.md`.
- README publishable (Shor table = real circuit output). Secrets gitignored;
  `demo/*.mp4`, `demo/*.webm`, `demo/node_modules` ignored too.
- **USER TODO:** record voiceover, upload video (YouTube/Drive public) to use
  as a portfolio/demo asset on the website and in pitches.

### Session 2026-10-06 also shipped
- **Shor fixed for real** (was trial-division disguised): complement-pattern mcx
  oracle bug, bit-swapped decode, period verification `pow(base,period,N)==1`,
  continued-fractions candidates. All 10 moduli factor via circuit, N=97 honest
  fail. Details/history: `RESUME-SHOR.md` (historical — defects now fixed).
- **UI/UX premium polish** (17 files, ~+2355): Inter font + preconnect, radial
  dark bg, refined inputs (focus rings), gradient stat cards, glass panels,
  micro-interactions across landing/login/dashboard/scan/results/6 layer pages,
  tailwind `lattice.*` tokens.
- **`/docs` themed** (`backend/main.py` `swagger_ui_parameters.customCss`):
  dark #080C18, cyan titles, rounded opblocks, filters, persistAuthorization.
- Demo flow verified E2E: routes `POST /auth/login`, `POST /scan/start {domain}`,
  poll `GET /scan/{id}`, results/cbom/pdf need Bearer; Shor = `POST /quantum/shor/factor`
  `{number}` (NOT GET /quantum/shor); rich scans `bb10164a…`(65) `bda6716c…`(52);
  fresh scans thin (crt.sh 502, no sslyze). Grover ~6s first call — pre-warm.
- Known cosmetic: `→`/`—` render as `???` in some HTML output (font/encoding in
  dev logs) — check visually before worrying.

Last updated: 2026-10-06 (sleep — continue tomorrow).

## Historical: Shor resolution note (2026-10-06, done)
`RESUME-SHOR.md` defects FIXED + committed: UTF-16 WIP patch converted/applied,
oracle complement bug, decode reversal, period verification, CF estimation.
Tests 213 → **235**. (Superseded by block above.)

## Historical: current status (earlier 2026-10-06)

## Historical status: LIVE (2026-09-18)
- Backend API: `http://localhost:8000` (FastAPI) — 41 routes, docs at `/docs`
- Frontend: `http://localhost:3000` (Next.js, HTTP 200)
- PostgreSQL 17.11 running as Windows service `postgresql-x64-17` (Auto start) on port 5432
- Local E2E fully verified: register → login (JWT) → /auth/me → scan → results → CBOM → PDF → all 6 Layer products (SDK, KMS, Proxy, CA, Zero Trust, Agility) → dashboard
- 2 completed example.com scans in DB (risk 52 & 65)

## Credentials (dev only)
- DB: `postgresql://lattice:lattice@localhost:5432/lattice` (superuser `postgres` pw = `lattice`, user `lattice` pw = `lattice`)
- `.env` (backend): real `SECRET_KEY` + `LATTICE_MASTER_KEY` already generated and written
- E2E test user: `e2e@latticesecurity.io` / `TestPass123!` (plan: starter). NOTE: email validator rejects `.test` TLDs — use real-looking domains.

## Key fixes that MUST be remembered (hard-won)
- **Install PostgreSQL**: winget returns exit 1 but install actually completes (partial). Fix = run cluster init manually: `initdb -D "C:\Program Files\PostgreSQL\17\data" -U postgres -A scram-sha-256 --pwfile=<file>` then register service via `cmd /c 'sc create "postgresql-x64-17" binPath= "\"...pg_ctl.exe\" runservice -N ... -D ... -w" start= auto obj= "NT AUTHORITY\NetworkService" password= ""'`, grant `icacls ...data /grant "NT AUTHORITY\NetworkService:(OI)(CI)F"`. Data dir must be empty first. `pg_ctl register` does NOT exist in modern PG — use sc.exe.
- **requirements.txt pins needed** (sslyze 5.2.0 conflicts): `cryptography==41.0.7` (not 42), `pydantic==2.3.0`, `pyOpenSSL==23.3.0`. Plus `bcrypt==4.0.1` (passlib 1.7.4 crashes with bcrypt>=4.1: "password cannot be longer than 72 bytes") and `PyJWT` must be installed separately (code does `import jwt`).
- `scanners/cert_scanner.py:71` had a corrupted unicode char in an f-string (rendered as `�`) — fixed to `f"{domain} | {cert.get('common_name') or 'unknown'} ({cert.get('id', '')})"`. If you see a `�` in source, it's corruption, not an em-dash.
- **PowerShell 5.1 quirk**: escaped JSON in curl -d gets mangled (`{"detail":[...json_invalid]}`). ALWAYS write JSON body to a temp file and use `curl -d @file.json`. Files opened as .test TLD emails fail.
- API route names: scan = `/scan/start` (uses `domain` field, not `target`), results = `/results/{scan_id}`, CBOM = `/results/{scan_id}/cbom`, PDF = `/reports/{scan_id}/pdf`, dashboard = `/dashboard/stats` (not `/dashboard`).

## How to boot (if servers are down)
1. Backend: `python -m uvicorn main:app --host 127.0.0.1 --port 8000` in `C:\Users\Sanju\lattice\backend`
2. Frontend: `npm run dev` in `C:\Users\Sanju\lattice\frontend`
3. Check logs: `backend\uvicorn.err.log`, `frontend\dev.err.log`

## Next steps (user will pick when to resume — PAUSED for now)
1. **Git + GitHub**: project is NOT under version control. `git init` in `C:\Users\Sanju\lattice`, commit (`.gitignore` exists, secrets excluded), push to private repo.
2. **Deploy**: frontend → Vercel (CORS already allows `https://lattice.vercel.app` & `https://lattice.security`; set `NEXT_PUBLIC_API_URL`), backend + Postgres → Render/Railway/VPS.
3. **Demo materials**: screenshots + recorded walkthrough for investor pitch.
4. **Product gaps**: Stripe billing/plans (only "starter" exists), Zero Trust product, mobile quizzes.