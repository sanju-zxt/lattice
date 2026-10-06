# Lattice — Project Memory / Resume State

Post-Quantum Cryptography startup. Built from scratch.

## ✅ Shor RESOLVED (2026-10-06) — README is publishable
The `RESUME-SHOR.md` defects are FIXED and verified: the WIP patch (UTF-16, so
`git apply` failed as documented) was converted + applied; the mcx oracle's
complement-pattern bug, the bit-swapped measurement decode, the missing period
verification (`pow(base, period, N) == 1`), and continued-fractions estimation
are all in. All 10 demo moduli factor **via the circuit** with verified periods;
N=97 correctly unfactored. README Shor table verified against real
`shor_factor` output. Tests: **235 passing** (213 + 22 new Shor tests).
Changes are in the working tree — **not committed yet** (user pushes themselves).

Last updated: 2026-10-06.

## Current status
- Repo `C:\Users\Sanju\lattice` is under git: 6 commits, working tree dirty
  (Shor fix + README + AGENTS.md, uncommitted).
  `55f0005` → `b3bfd9f` → `400814d` → `f6caa2a` → `e28f188` → `8b451fe`.
- **235 tests passing** (`cd backend; python -m pytest`).
- Backend API: `http://localhost:8000` (FastAPI) — **61 routes**, docs at `/docs`
- Frontend: `http://localhost:3000` (Next.js)
- PostgreSQL 17.11 as Windows service `postgresql-x64-17` on port 5432
- `README.md` (untracked) — **publishable now**: Shor table verified against
  real circuit output; Grover table verified against `calibrate_grover(shots=4096)`.
- Deck `C:\Users\Sanju\Downloads\Q-Hack_India26.pptx` not started (≤10 slides).
  Round-1 deliverables: deck ≤10 slides, ≤3-min demo (human voiceover, no
  AI avatars/TTS), prototype, public GitHub repo. Track: Quantum Security & Cryptography.
- Native `liboqs-python` will not load on this machine (WinError 2); pure-Python
  `kyber-py` / `dilithium-py` are the working FIPS 203/204 path.
- Old "next steps" below about Git are done. Treat the rest as historical.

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