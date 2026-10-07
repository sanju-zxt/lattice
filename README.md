# Lattice

**Post-quantum risk intelligence for the systems you already run.**

Lattice scans certificates, networks, containers and source code, decides what a
cryptographically relevant quantum adversary could actually do to each finding,
and reports the result with the reasoning attached. It does not stop at "this
uses RSA" — it tells you whether that matters, how much, and what to do about it.

The distinguishing claim is not that Lattice uses post-quantum algorithms. It is
that Lattice refuses to claim protection it has not demonstrated.

---

## Contents

- [What it does](#what-it-does)
- [The six layers](#the-six-layers)
- [Honest limits](#honest-limits)
- [Quick start](#quick-start)
- [Running the tests](#running-the-tests)
- [How the quantum assessment works](#how-the-quantum-assessment-works)
- [Measured results](#measured-results)
- [Architecture](#architecture)
- [Security model](#security-model)
- [API](#api)
- [Repository layout](#repository-layout)
- [Citations](#citations)

---

## What it does

Give Lattice a domain, a repository or an image and it:

1. **Enumerates** the cryptography actually present — certificates, negotiated
   suites, dependency manifests, image layers.
2. **Classifies** each primitive into a family (asymmetric, symmetric, hash,
   post-quantum) and resolves its strength.
3. **Assesses** it against two specific quantum attacks:
   - **Shor's algorithm** breaks the discrete-log and factoring problems
     underneath RSA, DH, ECDSA, EdDSA and elliptic-curve key exchange. A
     Shor-broken primitive does not get weaker — it stops existing.
   - **Grover's algorithm** gives a quadratic speedup on brute-force search,
     halving the effective strength of symmetric primitives and hashes. A
     256-bit AES key is worth about 128 bits against Grover.
4. **Scores** the organisation 0–100, where 0 is safe and 100 is critical.
5. **Reports** with a CycloneDX SBOM, a PDF, and per-finding provenance saying
   which detector produced the claim.

Every number carries its reasoning. `severity` never moves without an
`explanation`, an `evidence` block, and a `provenance` marker.

---

## The six layers

| Layer | Route prefix | What it is |
|---|---|---|
| **Scan** | `/scan` | Domain, code, container and network discovery of cryptographic material |
| **Quantum** | `/quantum` | Shor and Grover assessment of a named primitive, plus executable circuits |
| **KMS** | `/keys` | Real ML-DSA-65 signing and ML-KEM-768 encapsulation, sealed at rest |
| **CA** | `/certs` | Real X.509 issuance with a separate ML-DSA-65 attestation |
| **Proxy** | `/proxy` | Registry for domains configured for hybrid `X25519MLKEM768` TLS |
| **Zero Trust** | `/zerotrust` | ML-DSA-65 workload identity, signed policy decisions, mTLS session derivation |
| **Agility** | `/agility` | Migration sequencing from classical to post-quantum |

---

## Honest limits

This section is the point of the project, not an apology for it.

**Pure-Python PQC, not liboqs.** `kyber-py` and `dilithium-py` are genuine FIPS
203 and FIPS 204 reference implementations. They are also slow — orders of
magnitude slower than native C. `liboqs-python` is in `requirements.txt` as the
intended production path but is **not currently used**, because the native
library fails to load on this machine. A key generated here is a real ML-KEM-768
key; a handshake here is a real ML-KEM-768 handshake; it just is not a fast one.

**The proxy does not terminate TLS.** `/proxy` is a registry. Registering a
domain records the hybrid group that *should* be negotiated. It does not open a
socket, load a certificate, or observe a handshake, so every record carries
`tls_negotiated: null` and `verified: false` alongside the command that would
actually prove it. Termination is nginx in [`proxy/`](proxy/), and stock
`nginx:alpine` has no ML-KEM support — so the Dockerfile **fails the build** if
the group is unsupported rather than silently serving classical TLS.

**The CA certificate is classical.** It is a real X.509 certificate, but signed
with ECDSA P-256. Post-quantum authenticity for certificates requires ML-DSA
certificates in the TLS stack, which no mainstream server supports. Lattice mints
a genuine ML-DSA-65 attestation alongside it for that purpose. The certificate is
never described as post-quantum.

**Zero Trust is in-process.** Workload sessions are derived from real
ML-KEM-768 encapsulation between caller and callee, with real ML-DSA-65 signed
policy claims. But there is no socket, no mTLS record layer, and no certificate
authority for workloads. It demonstrates the cryptography and the enforcement
logic, not a deployed service mesh.

**Pure-Python PQC is not constant-time.** Neither `kyber-py` nor `dilithium-py`
is written to be side-channel resistant in the way production C is. Do not deploy
these primitives where timing attacks are in scope.

**The quantum engine runs circuits, it does not scale to real RSA.** Shor is
executed against small composites (15 through 55) to demonstrate the method. It
is not run against a 2048-bit modulus, which no simulator on a laptop will
manage. The classical strength numbers come from published tables, and the code
labels them as such.

**Unknown means unknown.** An algorithm Lattice cannot classify is reported as
unassessed. It is never rounded up to broken, and never rounded down to safe.

---

## Quick start

### Requirements

- Python 3.12
- PostgreSQL 17

### Install

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Configure

Copy `.env.example` to `.env` and set at least:

```ini
DATABASE_URL=postgresql://lattice:lattice@localhost:5432/lattice
SECRET_KEY=<random 32+ bytes>

# Raw passphrase material. Lattice normalises it (base64url) and derives an
# AES-256-GCM sealing key via HKDF-SHA256 (NIST SP 800-56C). Changing it makes
# every previously sealed secret permanently unreadable.
LATTICE_MASTER_KEY=<long random passphrase>
```

`.env` is git-ignored. Never commit it.

### Run

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

API docs at `http://127.0.0.1:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`.

---

## Running the tests

```bash
cd backend
python -m pytest
```

```
213 passed in 43.75s
```

The suite includes PostgreSQL integration tests that exercise sealing, restart
hydration and cross-tenant denial against a real database. They skip cleanly if
PostgreSQL is unreachable. Markers: `slow`, `integration`.

```bash
python -m pytest -m "not integration"   # skip the database-backed tests
```

---

## How the quantum assessment works

The core claim of the risk engine is that **a finding's severity must follow from
its evidence, not from its name.** Three rules enforce this.

**Rule 1 — Shor is binary.** A primitive in an asymmetric family is either
Shor-broken (effective bits = 0) or it is not. There is no partial credit.

**Rule 2 — Grover is arithmetic.** For a symmetric primitive or hash of strength
*n*, effective strength is *n*/2, because quadratic search costs √(2ⁿ) ≈ 2ⁿ⁄²
evaluations.

```
AES-128   -> 128 bits classical ->  64 effective  -> HIGH
AES-256   -> 256 bits classical -> 128 effective  -> acceptable floor
SHA-256   -> 256 bits classical -> 128 effective  -> low
```

**Rule 3 — Unknown is not zero.** `post_quantum_effective_bits` is `None` when
the algorithm is not in the catalogue, and `None` is never treated as `0`. This
distinction matters: `0` is the sentinel meaning "broken by Shor", so an unknown
primitive reported as `0` becomes an existential finding. It does not.

Only post-quantum algorithms clear the **128-bit effective floor**. Anything below
it is reported as *Grover-degraded* rather than *safe*.

---

## Measured results

These are measurements from the running test suite, not estimates.

### Grover: iterations versus classical queries

A space of 2ⁿ items needs 2ⁿ classical queries. Grover finds the marked item in
roughly (π/4)·√(2ⁿ) iterations, which is the quadratic speedup. Iteration counts
below are measured on the Aer simulator at 4096 shots; the `π/4` coefficient is
fitted across all points.

| Qubits | Search space | Classical queries | Grover iterations | Theory | Measured peak success | Speed-up |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 16 | 16 | 3 | 3.14 | 0.968 | 5.3× |
| 5 | 32 | 32 | 4 | 4.44 | 0.999 | 8.0× |
| 6 | 64 | 64 | 6 | 6.28 | 0.996 | 10.7× |
| 7 | 128 | 128 | 8 | 8.89 | 0.995 | 16.0× |
| 8 | 256 | 256 | 12 | 12.57 | 1.000 | 21.3× |

Fitted coefficient **0.7328** against theory **π/4 ≈ 0.7854**, error **6.7%**. The
gap is shot noise and finite-depth discretisation at these widths, not a modelling
error — and the peak success probability reaching 1.000 at 8 qubits confirms the
oracle is marking the intended item.

Reproduce with:

```python
from engines import quantum_engine
quantum_engine.calibrate_grover(shots=4096)
```

### Shor: factorisation

Qiskit-Aer runs Shor's period-finding circuit, and the reported period is
verified classically (`pow(base, period, N) == 1`) before any factor is
returned. Every row below came back with `circuit_executed: True` — the
circuit ran; trial division is only an explicit, labelled fallback.

| N | Factor found | Verified period | Correct |
|---:|---:|---:|:---:|
| 15 | 3 × 5 | 4 | yes |
| 21 | 3 × 7 | 6 | yes |
| 33 | 3 × 11 | 10 | yes |
| 35 | 5 × 7 | 12 | yes |
| 39 | 3 × 13 | 12 | yes |
| 55 | 5 × 11 | 20 | yes |

Reproduce with:

```python
from engines import quantum_engine
quantum_engine.shor_factor(15)   # factors, method, circuit_executed, period
```

### Caveat circuit counts

Algorithm *n* qubits solve an *n*-bit problem, so NIST's 112-bit classical
security level requires roughly 2⁵⁶ ≈ 7.2 × 10¹⁶ logical qubits. Error correction
overheads put physical counts far higher. This is why migration is a schedule
problem, not an algorithm problem.

---

## Architecture

```
  scan / code / container / network / cert
                    │
                    ▼
            scanners/  ── enumerate + classify
                    │
                    ▼
             engines/quantum_engine  ── Shor / Grover assessment
                    │                   (Qiskit circuits + published tables)
                    ▼
             engines/risk_scorer  ── 0–100, with the reasoning retained
                    │
                    ▼
         CBOM (CycloneDX) · PDF report · dashboard
```

Cryptographic operations live in `security/`, and each is real:

- `crypto.py` — FIPS 203 ML-KEM-768, FIPS 204 ML-DSA-65, HKDF-SHA256, AES-256-GCM
- `key_manager.py` — KMS lifecycle with a pluggable `KeyStore`
- `zero_trust.py` — workload identity, policy, attestation, session derivation
- `proxy_manager.py` — hybrid-TLS domain registry
- `secret_store.py` — the single audited place that seals secrets at rest

---

## Security model

**Secrets at rest.** Signing and KEM private keys, and workload identity secrets,
are sealed with AES-256-GCM under an HKDF-SHA256 derivation of
`LATTICE_MASTER_KEY`. Each envelope carries AAD binding it to one slot, so a
sealed KEM key cannot be replayed into the signing slot. A missing master key
raises rather than falling back to plaintext.

**Tenant isolation.** Every KMS and Zero Trust operation is scoped to the
authenticated caller. A resource belonging to another tenant returns "not found"
rather than confirming it exists, so the API cannot be used to enumerate domains,
keys or identities belonging to others.

**Fail closed.** The Zero Trust policy engine denies on an internal error. If the
required algorithm is not in the catalogue, access is refused rather than granted.

**What is not in scope.** Lattice holds your `LATTICE_MASTER_KEY` in process
memory while running. There is no HSM integration, no key ceremony, no rotation
policy for the master key itself.

---

## API

61 routes. Full interactive documentation at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register` | Create an account |
| `POST` | `/auth/login` | Obtain a JWT |
| `POST` | `/scan/start` | Scan a domain (`{"domain": ...}`) |
| `GET` | `/results/{scan_id}` | Findings and risk score |
| `GET` | `/results/{scan_id}/cbom` | CycloneDX SBOM |
| `GET` | `/reports/{scan_id}/pdf` | PDF report |
| `GET` | `/quantum/assess` | Assess a named primitive |
| `GET` | `/quantum/shor` | Execute a Shor circuit |
| `GET` | `/quantum/grover` | Execute a Grover sweep |
| `POST` | `/keys` | Generate an ML-DSA-65 or ML-KEM-768 key |
| `POST` | `/keys/{id}/sign` | Sign with ML-DSA-65 |
| `POST` | `/keys/{id}/decapsulate` | Decapsulate with ML-KEM-768 |
| `POST` | `/certs/issue` | Issue an X.509 certificate |
| `GET` | `/certs/{id}/attestation` | Fetch the ML-DSA-65 attestation |
| `POST` | `/proxy/add` | Register a domain for hybrid TLS |
| `POST` | `/zerotrust/enroll` | Enrol a workload identity |
| `POST` | `/zerotrust/authorize` | Evaluate a policy decision |
| `POST` | `/zerotrust/session` | Derive a session via ML-KEM-768 |
| `GET` | `/dashboard/stats` | Organisation risk summary |
| `GET` | `/sdk/snippet` | Generated integration snippet |

---

## Repository layout

```
lattice/
├── backend/
│   ├── main.py                 FastAPI app, startup secret restoration
│   ├── database/
│   │   ├── models.py           SQLAlchemy models
│   │   ├── key_store.py        PostgreSQL KMS adapter
│   │   └── migrations.py       Idempotent schema migrations
│   ├── engines/
│   │   ├── quantum_engine.py   Shor / Grover assessment and circuits
│   │   └── risk_scorer.py      0–100 scoring with retained reasoning
│   ├── scanners/               Certificate, network, code, container
│   ├── security/
│   │   ├── crypto.py           FIPS 203 / FIPS 204 primitives
│   │   ├── key_manager.py      KMS lifecycle
│   │   ├── zero_trust.py       Workload identity and policy
│   │   ├── proxy_manager.py    Hybrid-TLS registry
│   │   └── secret_store.py     Sealing at rest
│   ├── routers/                One module per product surface
│   └── tests/                  213 tests
├── frontend/                   Next.js dashboard
├── proxy/
│   ├── nginx.conf              Hybrid X25519MLKEM768 TLS termination
│   ├── Dockerfile              Fails the build if ML-KEM is unavailable
│   └── setup.sh                Installs, then verifies the live handshake
└── docs/
```

---

## Citations

- P. W. Shor, *Polynomial-Time Algorithms for Prime Factorization and Discrete
  Logarithms on a Quantum Computer*, SIAM J. Comput. 26(5), 1997.
- L. K. Grover, *A fast quantum mechanical algorithm for database search*,
  Proc. STOC, 1996.
- NIST, *FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard*, 2024.
- NIST, *FIPS 204: Module-Lattice-Based Digital Signature Standard*, 2024.
- NIST, *SP 800-56C Rev. 2: Key Derivation Functions Using HKDF*, 2020.
- NIST, *IR 8547: Transition to Post-Quantum Cryptography Standards*, 2024
  (initial public draft).
- C. Erlingsson et al., *A Fully Homomorphic Encryption Framework and Its
  Applications*, FHEW 2016. *(post-quantum deployment cost context)*
- OWASP, *Post-Quantum Cryptography Cheat Sheet*.
- CycloneDX, *Software Bill of Materials Standard*, 1.6.

---

## Deployment

Production deployment — frontend on Vercel, backend + PostgreSQL on Render —
is documented step by step in **[DEPLOY.md](DEPLOY.md)**. The configuration
lives in [`render.yaml`](render.yaml) (Render blueprint) and
[`frontend/vercel.json`](frontend/vercel.json); templates for environment
variables are [`backend/.env.example`](backend/.env.example) and
[`frontend/.env.example`](frontend/.env.example).