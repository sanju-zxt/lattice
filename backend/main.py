"""Lattice Shield + Lattice Layer — FastAPI application entrypoint."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database.connection import engine
from database.migrations import apply_migrations
from database.models import Base
from routers import (
    ai, auth, scan, results, reports, sdk, keys, proxy, certs, agility, dashboard, quantum,
    zerotrust, billing, findings,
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

    # Start APScheduler for scheduled scans
    scheduler = None
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        from apscheduler.triggers.cron import CronTrigger
        from database.connection import SessionLocal
        from database.models import ScanSchedule, Scan
        from routers.scan import run_scan_pipeline
        from datetime import datetime

        scheduler = AsyncIOScheduler()

        async def check_due_schedules():
            """Check for due scheduled scans and trigger them."""
            with SessionLocal() as db:
                now = datetime.utcnow()
                due_schedules = db.query(ScanSchedule).filter(
                    ScanSchedule.enabled == True,
                    ScanSchedule.next_run != None,
                    ScanSchedule.next_run <= now,
                ).all()

                for schedule in due_schedules:
                    # Create a new scan from the schedule
                    new_scan = Scan(
                        user_id=schedule.user_id,
                        domain=schedule.domain,
                        status="pending",
                    )
                    db.add(new_scan)
                    db.commit()
                    db.refresh(new_scan)

                    # Determine scan options based on depth
                    depth_options = {
                        "quick": {"scan_network": True, "scan_code": False, "scan_certs": True, "scan_containers": False},
                        "standard": {"scan_network": True, "scan_code": True, "scan_certs": True, "scan_containers": False},
                        "deep": {"scan_network": True, "scan_code": True, "scan_certs": True, "scan_containers": True},
                    }
                    opts = depth_options.get(schedule.depth, depth_options["standard"])

                    # Trigger the scan pipeline
                    import asyncio
                    asyncio.create_task(run_scan_pipeline(str(new_scan.id), {
                        "domain": schedule.domain,
                        **opts,
                    }))

                    # Update next_run
                    trigger = CronTrigger.from_crontab(schedule.frequency)
                    schedule.next_run = trigger.get_next_fire_time(None, datetime.utcnow())
                    schedule.updated_at = datetime.utcnow()
                    db.commit()

                    logger.info("Triggered scheduled scan %s for domain %s (schedule %s)", new_scan.id, schedule.domain, schedule.id)

        # Add job to run every minute
        scheduler.add_job(check_due_schedules, "interval", minutes=1, id="check_schedules", replace_existing=True)
        scheduler.start()
        logger.info("APScheduler started for scheduled scans")
    except Exception as exc:  # noqa: BLE001 - never block startup on this
        logger.warning("APScheduler startup skipped: %s", exc)

    if crypto.has_real_pqc():
        logger.info("Post-quantum backend: %s", crypto.backend_info()["backend"])
    else:
        logger.error(
            "NO post-quantum backend loaded -- ML-DSA/ML-KEM endpoints will fail. "
            "Install: pip install kyber-py dilithium-py"
        )

    yield

    # Shutdown scheduler
    if scheduler:
        scheduler.shutdown()
        logger.info("APScheduler shut down")


app = FastAPI(
    title="Lattice Security",
    description="Post-Quantum Cryptography readiness scanning (Shield) & "
                "quantum-safe layer products (Proxy, SDK, CA, KMS, Zero Trust, Agility). "
                "Quantum verdicts are computed from executed circuits by "
                "engines.quantum_engine (Shor + Grover).",
    version="1.1.0",
    lifespan=lifespan,
    swagger_ui_parameters={
        "deepLinking": True,
        "filter": True,
        "displayRequestDuration": True,
        "docExpansion": "list",
        "defaultModelsExpandDepth": 1,
        "persistAuthorization": True,
        "customSiteTitle": "Lattice — API",
        "customCss": """
            body { background: #080C18 !important; }
            .swagger-ui { font-family: Inter, -apple-system, 'Segoe UI', Roboto, sans-serif; }
            .swagger-ui .topbar { display: none; }
            .swagger-ui .info { margin: 20px 0; }
            .swagger-ui .info .title { color: #00D4FF !important; }
            .swagger-ui .info .description p { color: #9aa4bf !important; }
            .swagger-ui .scheme-container {
                background: #0A0F1E !important;
                border: 1px solid #1c2438 !important;
                border-radius: 12px !important;
                box-shadow: none !important;
            }
            .swagger-ui .opblock-tag-section h3 { color: #e6eaf5 !important; }
            .swagger-ui .opblock-tag { color: #9aa4bf !important; }
            .swagger-ui .opblock { border: 1px solid #1c2438 !important; background: #0A0F1E !important; border-radius: 12px !important; margin: 12px 0 !important; }
            .swagger-ui .opblock-summary { padding: 12px 16px !important; }
            .swagger-ui .opblock-summary-method { border-radius: 8px !important; font-weight: 600 !important; }
            .swagger-ui .opblock .opblock-summary-description { color: #9aa4bf !important; }
            .swagger-ui .tab-header .tab-item.active h4 span { color: #00D4FF !important; }
            .swagger-ui .btn { border-radius: 8px !important; font-weight: 600 !important; }
            .swagger-ui .btn.try-out__control { background: transparent !important; color: #00D4FF !important; border-color: #1c2438 !important; }
            .swagger-ui .btn-control { background: #131a2e !important; color: #cdd5e5 !important; }
            .swagger-ui .parameters-col_name, .swagger-ui .parameters-col_description { color: #9aa4bf !important; }
            .swagger-ui .parameter__name { color: #e6eaf5 !important; }
            .swagger-ui .parameter__type { color: #6b7690 !important; }
            .swagger-ui input[type=text], .swagger-ui textarea, .swagger-ui select {
                background: #080C18 !important; color: #e6eaf5 !important;
                border-color: #1c2438 !important; border-radius: 8px !important;
            }
            .swagger-ui .responses-inner h4, .swagger-ui .responses-inner h5 { color: #e6eaf5 !important; }
            .swagger-ui .response-col_status { color: #00D4FF !important; }
            .swagger-ui .response-links a { color: #00D4FF !important; }
            .swagger-ui .model-box { background: #080C18 !important; }
            .swagger-ui .model { color: #9aa4bf !important; }
            .swagger-ui table thead tr th { color: #9aa4bf !important; border-color: #1c2438 !important; }
            .swagger-ui table tbody tr td { border-color: #1c2438 !important; }
            .swagger-ui .wrapper { padding: 0 24px 48px !important; }
            .swagger-ui .information-container { padding: 24px 0 !important; }
            ::-webkit-scrollbar { width: 8px; height: 8px; }
            ::-webkit-scrollbar-track { background: #0A0F1E; }
            ::-webkit-scrollbar-thumb { background: #1f2b4d; border-radius: 4px; }
            ::-webkit-scrollbar-thumb:hover { background: #00D4FF; }
        """,
    },
)

# CORS — tighten to your Vercel domain in production (Phase 6).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://lattice.vercel.app",
        "https://lattice-black.vercel.app", # actual Vercel alias (lattice.vercel.app is taken)
        "https://lattice.security",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (ai.router, auth.router, scan.router, results.router, reports.router,
               sdk.router, keys.router, proxy.router, certs.router,
               agility.router, dashboard.router, quantum.router,
               zerotrust.router, billing.router, findings.router):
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