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
"""
from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

log = logging.getLogger("lattice.db")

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
]


def apply_migrations(engine: Engine) -> list[str]:
    """Add any missing columns. Returns the list of statements applied."""
    applied: list[str] = []
    with engine.begin() as connection:
        for table, column in _ADDED_COLUMNS:
            name = column.split()[0]
            statement = f'ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "{name}" {column[len(name):]}'
            try:
                connection.execute(text(statement))
                applied.append(f"{table}.{name}")
            except Exception as exc:  # noqa: BLE001
                # A failed migration must not stop the API from booting; the
                # affected feature degrades instead.
                log.warning("Migration skipped for %s.%s: %s", table, name, exc)
    if applied:
        log.info("Applied %d schema migration(s): %s", len(applied), ", ".join(applied))
    return applied
