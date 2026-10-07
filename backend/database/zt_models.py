"""Zero Trust product tables.

Registered on the shared SQLAlchemy ``Base`` by ``routers.zerotrust`` (which
imports this module at the top of the file), so ``main.py``'s import of the
router happens before the lifespan calls ``Base.metadata.create_all``.

New tables only. Columns on existing tables belong in ``database/migrations.py``.
"""
from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID

from database.models import Base


class ZTAuditEvent(Base):
    """One entry in the operator-reviewable Zero Trust audit trail.

    Append-only: routes insert rows and never update or delete them, so the
    record of who attested what, when, and whether access was granted survives
    a restart exactly like the enrolled identities do. Rows are tenant-scoped
    through ``user_id``; an operator only ever reviews their own workloads.
    """
    __tablename__ = "zt_audit_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    # The workload the event concerns. Nullable because a rejected attempt can
    # name a service that was never enrolled.
    service_name = Column(String, nullable=True)
    # enroll | attest | verify | access | revoke | reinstate | unenroll | session
    event = Column(String, nullable=False)
    # enrolled | issued | allowed | denied | revoked | reinstated | removed | derived
    outcome = Column(String, nullable=False)
    # The operator who performed the action, as recorded for review.
    actor = Column(String, nullable=True)
    # For access events: the protected resource that was requested.
    resource = Column(String, nullable=True)
    # Human-readable reasoning, e.g. why a proof was denied.
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
