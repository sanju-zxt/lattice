"""Lattice Shield + Lattice Layer — FastAPI application entrypoint."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database.connection import engine
from database.migrations import apply_migrations
from database.models import Base
from routers import (
    auth, scan, results, reports, sdk, keys, proxy, certs, agility, dashboard, quantum,
    zerotrust,
)
from utils import crypto

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lattice")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Lattice API starting up…")
    Base.metadata.create_all(bind=engine)
    logger.info("Tables ensured")
    apply_migrations(engine)

    # Reinstate enrolled workloads so previously issued proofs still verify
    # after a restart, instead of the layer quietly forgetting them.
    try:
        from database.connection import SessionLocal
        from routers.zerotrust import restore_identities

        with SessionLocal() as session:
            restored = restore_identities(session)
        if restored:
            logger.info("Zero Trust: restored %d enrolled workload identities", restored)
    except Exception as exc:  # noqa: BLE001 - never block startup on this
        logger.warning("Zero Trust: identity restore skipped: %s", exc)

    # Reload KMS keys so a key minted before a deploy can still sign and
    # decapsulate afterwards. Private keys are unsealed under LATTICE_MASTER_KEY.
    try:
        from database.connection import SessionLocal
        from database.key_store import PostgresKeyStore
        from security.key_manager import key_manager

        with SessionLocal() as session:
            loaded = key_manager.restore(PostgresKeyStore(session))
        if loaded:
            logger.info("KMS: reloaded %d key(s) from sealed storage", loaded)
    except Exception as exc:  # noqa: BLE001 - never block startup on this
        logger.warning("KMS: key restore skipped: %s", exc)

    if crypto.has_real_pqc():
        logger.info("Post-quantum backend: %s", crypto.backend_info()["backend"])
    else:
        logger.error(
            "NO post-quantum backend loaded -- ML-DSA/ML-KEM endpoints will fail. "
            "Install: pip install kyber-py dilithium-py"
        )
    yield


app = FastAPI(
    title="Lattice Security",
    description="Post-Quantum Cryptography readiness scanning (Shield) & "
                "quantum-safe layer products (Proxy, SDK, CA, KMS, Zero Trust, Agility). "
                "Quantum verdicts are computed from executed circuits by "
                "engines.quantum_engine (Shor + Grover).",
    version="1.1.0",
    lifespan=lifespan,
)

# CORS — tighten to your Vercel domain in production (Phase 6).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://lattice.vercel.app",
        "https://lattice.security",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (auth.router, scan.router, results.router, reports.router,
               sdk.router, keys.router, proxy.router, certs.router,
               agility.router, dashboard.router, quantum.router,
               zerotrust.router):
    app.include_router(router)


@app.get("/")
def root():
    return {
        "service": "Lattice Security API",
        "version": "1.1.0",
        "products": ["Shield (scanner)", "Layer (proxy, sdk, ca, kms, zerotrust, agility)"],
        "quantum_endpoints": ["/quantum/backend", "/quantum/assess", "/quantum/circuits"],
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    """Report the real state of the cryptographic stack.

    ``quantum_ready`` used to be a hardcoded ``True`` -- which stayed true even
    when no post-quantum library was installed and every signature was really an
    HMAC. It now reflects the loaded backend.
    """
    backend = crypto.backend_info()
    return {
        "status": "ok",
        "quantum_ready": backend["real_pqc"],
        "pqc_backend": backend["backend"],
        "pqc_algorithms": [backend["signature_algorithm"], backend["kem_algorithm"]],
        "quantum_engine": "engines.quantum_engine (Shor + Grover, qiskit-aer)",
    }