"""Lightweight, idempotent schema migrations.

The project calls ``Base.metadata.create_all`` at startup, which creates missing
tables but never alters existing ones. Adding a column to a model therefore does
nothing to a database that already has the table -- so an existing install would
keep the old ``findings`` schema and every scan would fail inserting the new
quantum columns.

Alembic is listed in requirements but was never wired up. For a project at this
stage a short list of ``ADD COLUMN IF NOT EXISTS`` statements is the honest
trade: no migration history to maintain, safe to run on every boot, and it
converges. Swap for Alembic if the schema starts churning.

Concurrency notes (billing columns added while other test runs are live):
  * ``ALTER TABLE ... ADD COLUMN`` needs an ``AccessExclusiveLock``. If another
    session holds a read lock on the row/table for a long time, boot would
    block behind it -- and one hung run can wedge every later boot.
  * So: (1) check ``information_schema`` first and skip the ALTER entirely when
    the column already exists (catalog read takes no table lock), (2) run each
    statement in its own transaction with a bounded ``lock_timeout`` so a
    contended statement fails fast and gets logged instead of hanging startup,
    (3) keep the degrade-don't-block rule: a skipped statement is a warning,
    never an exception out of this function.
"""
from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

log = logging.getLogger("lattice.db")

# How long any single migration statement may wait on a table lock before it
# gives up (and is logged + skipped until the next boot). Keeps one deadlocked
# client from wedging every future start of the API.
_LOCK_TIMEOUT = "10s"

# Columns added after the initial schema, in the order they were introduced.
_ADDED_COLUMNS: list[tuple[str, str]] = [
    # Quantum verdict, so the CBOM and the PDF report can cite a computed number.
    ("findings", "quantum_algorithm VARCHAR"),
    ("findings", "primitive_family VARCHAR"),
    ("findings", "post_quantum_effective_bits INTEGER"),
    ("findings", "classical_security_bits INTEGER"),
    ("findings", "key_size_bits INTEGER"),
    ("findings", "quantum_speedup VARCHAR"),
    ("findings", "quantum_rationale TEXT"),
    ("findings", "components JSON"),
    ("findings", "detected_by VARCHAR"),
    ("findings", "scan_status VARCHAR DEFAULT 'scanned'"),
    ("findings", "inferred BOOLEAN DEFAULT FALSE"),
    # Risk-scoring transparency.
    ("scans", "risk_breakdown JSON"),
    # The ML-KEM decapsulation key, sealed at rest, so sessions can be derived
    # after a restart instead of only within the process that enrolled them.
    ("service_identities", "kem_secret_key TEXT"),
    # Subscription billing (routers/billing.py). Added with the billing router;
    # every column is nullable so existing accounts keep working untouched.
    ("users", "stripe_customer_id VARCHAR"),
    ("users", "subscription_id VARCHAR"),
    ("users", "subscription_status VARCHAR"),
]

# Row backfills for columns that existed before but can hold NULL on rows
# written before the column had a default. Idempotent and safe to re-run.
_BACKFILL_ROWS: list[str] = [
    # An account with no plan string is not "on no plan" -- it is on the plan
    # every account is created on, and gating must treat it that way.
    "UPDATE users SET plan = 'starter' WHERE plan IS NULL",
]


def _column_exists(connection, table: str, name: str) -> bool:
    """True if ``table.name`` is already in the catalog.

    Reads only ``information_schema`` (a catalog AccessShareLock) -- it never
    touches the table itself, so it is safe to run while another session holds
    or waits for a lock on the table.
    """
    row = connection.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = current_schema() "
            "AND table_name = :table AND column_name = :name"
        ),
        {"table": table, "name": name},
    ).first()
    return row is not None


def apply_migrations(engine: Engine) -> list[str]:
    """Add any missing columns. Returns the list of statements applied."""
    applied: list[str] = []
    with engine.connect() as connection:
        for table, column in _ADDED_COLUMNS:
            name = column.split()[0]
            try:
                # Every statement runs in its own explicit transaction so a
                # failure rolls back cleanly and the next iteration can begin
                # again (the catalog check below would otherwise autobegin one).
                with connection.begin():
                    # Skip without ever locking the table once the column is
                    # there: this is the steady state on every boot after the
                    # first run.
                    if _column_exists(connection, table, name):
                        continue
                statement = (
                    f'ALTER TABLE {table} ADD COLUMN IF NOT EXISTS '
                    f'"{name}" {column[len(name):]}'
                )
                # Its own transaction + bounded lock wait: if another session
                # is sitting on the table, this fails in ~_LOCK_TIMEOUT instead
                # of queueing forever behind it, and later statements still run.
                with connection.begin():
                    connection.execute(text(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'"))
                    connection.execute(text(statement))
                applied.append(f"{table}.{name}")
            except Exception as exc:  # noqa: BLE001
                # A failed migration must not stop the API from booting; the
                # affected feature degrades instead.
                log.warning("Migration skipped for %s.%s: %s", table, name, exc)
        for statement in _BACKFILL_ROWS:
            try:
                with connection.begin():
                    connection.execute(text(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'"))
                    connection.execute(text(statement))
            except Exception as exc:  # noqa: BLE001 - same degrade-don't-block rule
                log.warning("Backfill skipped: %s", exc)
    if applied:
        log.info("Applied %d schema migration(s): %s", len(applied), ", ".join(applied))
    return applied
