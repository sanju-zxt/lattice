# Lattice — Project Memory / Resume State

Post-Quantum Cryptography startup. Built from scratch.

## 🏁 Q-Hack Round-1 submission state — SAVED 2026-10-06 (end of session)
**Repo: pushed, clean, green.** `master` = `origin/master`
(`git@github.com:sanju-zxt/lattice.git`), HEAD **`127357e`** "Polish UI/UX, fix
Shor verification, add demo + deck for Q-Hack; keep honest claims".
**235 tests passing** (`cd backend; python -m pytest`, exit 0).

### Q-HACK INDIA 2026 (Devfolio) — Round 1 deliverables
Track: **Quantum Security & Cryptography**. All built this session:
- **Deck (10 slides):** `C:\Users\Sanju\Downloads\Q-Hack_India26.pptx` +
  `demo\Q-Hack_India26.pptx` (builder: `C:\Users\Sanju\build_deck.py`, python-pptx,
  dark #080C18/cyan/violet). Honest Shor/Grover claims only.
- **Demo video (silent, 179.6s ≈ 3:00):** `demo\lattice-demo-3min.mp4`
  (recorder: `demo\record_demo.js`, playwright@1.62.1 in `demo\node_modules`).
  Flow: landing→login→dashboard→live scan→risk-65 results→CBOM/PDF→layers→
  live Shor in Swagger (`POST /quantum/shor/factor {"number":15}`)→Grover→close.
  **USER MUST RECORD HUMAN VOICEOVER** over it (Devfolio: no AI avatars/TTS).
  Script with 8-shot/180s timeline: `demo\DEMO-SCRIPT.md`.
- README publishable (Shor table = real circuit output). Secrets gitignored;
  `demo/*.mp4`, `demo/*.webm`, `demo/node_modules` ignored too.
- **USER TODO:** record voiceover, upload video (YouTube/Drive public),
  create Devfolio team (MANDATORY), submit Round-1 form (deck + video + repo
  + details). Scoring: impl 30%, quantum 20%, originality 20%.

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