# Deploying Lattice

Two services, one repo, no Docker required:

| Component | Host | Config in repo | Public URL |
|---|---|---|---|
| Frontend — Next.js (`frontend/`) | Vercel | `frontend/vercel.json` | `https://lattice-black.vercel.app` → custom domain `https://lattice.security` |
| Backend — FastAPI (`backend/`) | Render web service (Python) | `render.yaml` | `https://lattice-api-kl55.onrender.com` |
| PostgreSQL 17 | Render Postgres (`lattice`, free) | `render.yaml` → `databases:` | internal only — never exposed |

**Why there are no proxy rewrites.** The browser calls the backend directly at
the absolute URL in `NEXT_PUBLIC_API_URL` (`frontend/lib/api.ts`); CORS in
   `backend/main.py` already allows `https://lattice.vercel.app`,
   `https://lattice-black.vercel.app` and
   `https://lattice.security`. A same-origin Vercel rewrite would only be needed
to hide the backend origin — not required here, and none is configured.

**Repo:** `git@github.com:sanju-zxt/lattice.git`, branch `master` (both
platforms watch this branch: Render redeploys on commit, Vercel builds on push).

---

## 0. One-time: generate the two secrets

Run these **on your own machine**. Paste the outputs straight into the Render
dashboard (step 1.4) — they live there only, never in git, never in a file you
commit. Do not reuse values from `backend/.env` if you want production
separately scoped.

```bash
# SECRET_KEY — JWT signing secret
python -c "import secrets; print(secrets.token_urlsafe(48))"

# LATTICE_MASTER_KEY — seals KMS / Zero-Trust private keys at rest
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

> **`LATTICE_MASTER_KEY` is effectively permanent.** Sealed keys are unwrapped
> with a key derived from it; changing it later makes every secret sealed under
> the old value permanently unreadable (README → Security model). Save it in
> your password manager.

**All five backend env vars you must set:** `DATABASE_URL`, `SECRET_KEY`,
`ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `LATTICE_MASTER_KEY`.
Frontend: `NEXT_PUBLIC_API_URL`.

---

## 1. Backend + Postgres → Render

1. **Import the repo.** Render Dashboard → **New → Blueprint** → connect GitHub
   → select `sanju-zxt/lattice`. Render finds `render.yaml` at the repo root
   and previews two resources: web service `lattice-api` and database `lattice`.

2. **Confirm the plan/region before creating** (both are fixed after creation):
   `free` / `oregon` in `render.yaml`. For lower latency from India change
   `region: oregon` → `region: singapore` in `render.yaml` *before* you create
   the blueprint (or accept a rebuild from scratch later).

3. **Create** the blueprint resources.

4. **Immediately fill the five environment variables** (they are declared
   `sync: false`, i.e. Render created them empty and is prompting you):
   `lattice-api` → **Environment** → add/edit:

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | `lattice` database → **Connect** → copy the **Internal Database URL** (same private network, not reachable from the internet). **Rewrite the scheme: `postgres://` → `postgresql://`** — SQLAlchemy 2.0 rejects `postgres://` with `NoSuchModuleError`. |
   | `SECRET_KEY` | value generated in step 0 |
   | `ALGORITHM` | `HS256` |
   | `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` |
   | `LATTICE_MASTER_KEY` | value generated in step 0 |

   If the very first auto-deploy already failed with a database/auth startup
   error, that is expected — the vars were empty. Save the vars, then
   **Manual Deploy → Deploy latest commit**.

5. **Watch the first build** (Logs tab): `pip install -r requirements.txt`
   pulls the heavy pins (qiskit, qiskit-aer, semgrep, sslyze) — several minutes.
   Then uvicorn starts and the startup lifespan runs:
   `Base.metadata.create_all` → `apply_migrations` → Zero-Trust identity
   restore → KMS key reload.

6. **There is no migration step to run.** Schema is created/updated idempotently
   on every boot (`backend/main.py` lifespan). Keep it that way until you adopt
   Alembic for real migrations.

7. **Record the backend URL** from the service page (Public Hostname, e.g.
   `https://lattice-api.onrender.com`). You need it in step 2.3.

### Free-tier caveats (Render)

- Web service: 0.1 CPU / 512 MB, spins down after ~15 min idle → first request
  after idle takes 30–60 s (cold start). Move to a paid instance for demos.
- Free Postgres: 1 GB, **expires 30 days after creation**, then a 14-day grace
  period before deletion; one free database per workspace. Export or upgrade
  before expiry if the data matters.
- 500 build minutes/month — the dependency install is the big consumer.
- **Shor on the free instance:** a Shor circuit for a modulus > ~63 starves the
  0.1-CPU instance until Render recycles it (client sees 502 + 30–60 s cold
  restart), and `/health` stops answering while the event loop is blocked.
  README bounds the promise to **composites 15–55**, which factor via real
  circuits in ~2–4 s. `LATTICE_SHOR_MAX_BASES` (see §4) is set to `1` in the
  Render env and keeps out-of-range/prime inputs on a fast, honestly-labelled
  fallback instead of a hang. Deploy smoke run: 15/21/35/55 real
  `circuit_executed: true`, 49 trial-division `circuit_bases_capped`, 53 prime
  fast fail — all under 4 s. Do not demo N=97 against the deployed free box.

---

## 2. Frontend → Vercel

1. **Import the repo.** vercel.com → **Add New → Project** → import
   `sanju-zxt/lattice`. Preset: **Next.js** (auto-detected).

2. **Set the root directory — this is mandatory.** Settings →
   **Build & Deployment → Root Directory → `frontend`**. The app lives in a
   subfolder of the monorepo; build settings (`framework`, `buildCommand`,
   `outputDirectory`) are supplied by `frontend/vercel.json`, which Vercel reads
   from that root directory.

3. **Set the env var before the first build.** Settings → **Environment
   Variables** → add `NEXT_PUBLIC_API_URL` = the Render URL from step 1.7
   (e.g. `https://lattice-api.onrender.com`, no trailing slash), scopes
   **Production + Preview**. It is inlined into the JS bundle at build time —
   if you add or change it later, **redeploy** (Deployments → ⋯ → Redeploy,
   with "Use existing Build Cache" **off** if it still shows the old URL).

4. **Deploy.** Build runs `npm ci` + `next build` from `frontend/`. On success
   you get the project alias — **`https://lattice-black.vercel.app`** for this
   account (`lattice.vercel.app` itself is already registered by another user,
   so Vercel appended a suffix when the project was created).

   > Deploy with the project name **`lattice`** and from the **repo root**
   > (`vercel deploy --prod` — the project's Root Directory is `frontend`, so a
   > deploy started *inside* `frontend/` fails with "Root Directory frontend does
   > not exist"). Whatever alias Vercel assigns must be in the backend CORS
   > allowlist (`backend/main.py`); a different subdomain (or adding `www.`)
   > requires editing `allow_origins` — a code change this deploy setup
   > deliberately does not make.

5. **Custom domain `lattice.security`:**
   - Vercel → Project → **Settings → Domains** → add `lattice.security`.
     When Vercel offers `www.lattice.security`, add it **as a redirect to the
     apex** (not as a second serving origin) — CORS allows only the bare apex.
   - DNS at your registrar:
     - apex `@` → **A** record → `76.76.21.21`
     - `www` → **CNAME** → `cname.vercel-dns.com`
   - HTTPS certificate is provisioned automatically once DNS propagates.
   - `https://lattice.security` is already in the backend CORS allowlist.

---

## 3. Post-deploy smoke checklist

Run against `BASE=https://lattice-api.onrender.com` (first hit may cold-start).

```bash
curl -s $BASE/            # service + version 1.1.0, /docs, /health links
curl -s $BASE/health      # MUST show "quantum_ready": true and a real
                          # pqc_backend (kyber/dilithium) — false means the
                          # PQC libs did not load and ML-DSA/ML-KEM endpoints fail
curl -s -o /dev/null -w "%{http_code}\n" $BASE/docs   # 200, themed Swagger UI loads
```

Authenticated flow (either via `/docs` "Try it out", the deployed UI, or curl):

- [ ] `POST /auth/register` creates an account (real-looking email — the
      validator rejects `.test` TLDs), `POST /auth/login` returns a JWT.
- [ ] `GET /auth/me` with `Authorization: Bearer <token>` returns the profile.
- [ ] `POST /scan/start` with body `{"domain": "example.com"}` returns a
      `scan_id`; poll `GET /scan/{scan_id}` until it finishes; `GET
      /results/{scan_id}` returns findings + risk score.
- [ ] `GET /results/{scan_id}/cbom` and `GET /reports/{scan_id}/pdf` download.
- [ ] Optional quantum check: `POST /quantum/shor/factor` with `{"number": 15}`
      returns a factor with `"circuit_executed": true`.
- [ ] Outbound note: scans call external services (crt.sh, target hosts) from
      Render's network — a scan that works locally but times out here is an
      outbound-network/timeout issue, not CORS.

Frontend:

- [ ] `https://lattice-black.vercel.app` (or `https://lattice.security`) renders the
      dark `#080C18` landing page with Inter type.
- [ ] Register → login → dashboard loads stats (calls `/dashboard/stats`,
      `/auth/me`).
- [ ] Start one scan from the UI end-to-end, open results, CBOM and PDF.
- [ ] The landing page's API-docs link opens `$BASE/docs`.

> **PowerShell + curl:** never inline JSON in `curl -d` under PowerShell — it
> gets mangled before curl sees it. Write the body to a file and use
> `curl -d @body.json`.

---

## 4. Environment variable reference

| Key | Component | Secret? | Where it is set | Example / notes |
|---|---|---|---|---|
| `DATABASE_URL` | backend | yes (credentials inside) | Render dashboard (render.yaml `sync: false`) | Internal Database URL, scheme `postgresql://` |
| `SECRET_KEY` | backend | **yes — generate** | Render dashboard | JWT signing secret (step 0) |
| `ALGORITHM` | backend | no | Render dashboard | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | no | Render dashboard | `1440` |
| `LATTICE_MASTER_KEY` | backend | **yes — generate** | Render dashboard | sealing passphrase; never rotate (step 0) |
| `NEXT_PUBLIC_API_URL` | frontend | no (public, but build-time) | Vercel dashboard | `https://lattice-api.onrender.com` |
| `PYTHON_VERSION` | backend | no | `render.yaml` (hardcoded) | `3.12.10` — Render requires fully-qualified |
| `LATTICE_SHOR_MAX_BASES` | backend | no | Render dashboard | upper bound on Shor circuit bases; `1` on the free instance (see §1 free-tier caveats), unset/`0` locally for unlimited |

`.env` / `.env.local` are git-ignored (verified in `.gitignore`); the example
files `backend/.env.example` and `frontend/.env.example` carry placeholders
only. Real values never belong in the repo — Render and Vercel dashboards are
the sources of truth in production.

---

## 5. Rollback / redeploys

- **Backend:** Render → `lattice-api` → **Deploys** → pick a previous deploy →
  **Rollback** (or push a revert; `autoDeployTrigger: commit` rebuilds).
  Startup migrations are idempotent, so older code boots on the newer schema
  only if it understands it — prefer reverting schema-affecting changes
  together with the code.
- **Frontend:** Vercel → **Deployments** → select a previous deployment →
  **Promote to Production** (instant, no rebuild).
- **Database:** free tier has no automatic backups — take a manual
  snapshot/`pg_dump` before risky changes.
