from sqlalchemy import (
    Column, String, Integer, Float,
    Boolean, DateTime, ForeignKey, Text, JSON
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from database.connection import Base


class ScanSchedule(Base):
    """Scheduled scan configuration for recurring scans."""
    __tablename__ = "scan_schedules"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    domain = Column(String, nullable=False)
    frequency = Column(String, nullable=False)  # cron expression
    depth = Column(String, default="standard")  # quick, standard, deep
    enabled = Column(Boolean, default=True)
    next_run = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    company_name = Column(String, nullable=True)
    full_name = Column(String, nullable=True)
    plan = Column(String, default="starter")
    # Subscription billing (routers/billing.py). NULL until the account has
    # checked out -- the app runs fully without Stripe configured, and a
    # missing customer id must never be mistaken for a paid plan.
    stripe_customer_id = Column(String, nullable=True)
    subscription_id = Column(String, nullable=True)
    subscription_status = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    scans = relationship("Scan", back_populates="user")
    billing_events = relationship("BillingEvent", back_populates="user")
    keys = relationship("KeyRecord", back_populates="user")
    proxies = relationship("ProxyRecord", back_populates="user")
    certificates = relationship("CertRecord", back_populates="user")
    service_identities = relationship("ServiceIdentity", back_populates="user")

class Scan(Base):
    __tablename__ = "scans"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    domain = Column(String, nullable=False)
    github_url = Column(String, nullable=True)
    status = Column(String, default="pending")
    # 0 = safe, 100 = critical. See engines/risk_scorer.py for the derivation.
    risk_score = Column(Float, nullable=True)
    risk_breakdown = Column(JSON, nullable=True)
    total_assets = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)
    safe_count = Column(Integer, default=0)
    network_progress = Column(Float, default=0)
    code_progress = Column(Float, default=0)
    cert_progress = Column(Float, default=0)
    container_progress = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    user = relationship("User", back_populates="scans")
    findings = relationship("Finding", back_populates="scan")

class Finding(Base):
    __tablename__ = "findings"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scans.id"))
    asset_type = Column(String)
    location = Column(String)
    algorithm = Column(String)
    risk_level = Column(String)
    # Computed by engines.quantum_engine, never asserted. Deliberately defaults
    # to False: a finding must earn the "vulnerable" label, not inherit it.
    quantum_vulnerable = Column(Boolean, default=False)
    break_year_estimate = Column(String, nullable=True)
    recommended_fix = Column(String, nullable=True)
    fix_standard = Column(String, nullable=True)
    effort_days = Column(Integer, nullable=True)
    status = Column(String, default="open")
    details = Column(Text, nullable=True)
    regulatory_impact = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    # --- quantum verdict, persisted so the CBOM and PDF can cite it ---
    quantum_algorithm = Column(String, nullable=True)      # Shor | Grover | none
    primitive_family = Column(String, nullable=True)       # asymmetric | symmetric | hash | ...
    post_quantum_effective_bits = Column(Integer, nullable=True)
    classical_security_bits = Column(Integer, nullable=True)
    key_size_bits = Column(Integer, nullable=True)
    quantum_speedup = Column(String, nullable=True)
    quantum_rationale = Column(Text, nullable=True)
    components = Column(JSON, nullable=True)               # composite TLS suites
    detected_by = Column(String, nullable=True)            # which engine produced it
    scan_status = Column(String, default="scanned")        # scanned | clean | unavailable
    inferred = Column(Boolean, default=False)              # deduced, not directly observed
    scan = relationship("Scan", back_populates="findings")

class KeyRecord(Base):
    __tablename__ = "keys"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    key_id = Column(String, unique=True)
    key_type = Column(String)
    algorithm = Column(String)
    purpose = Column(String, nullable=True)
    public_key = Column(Text)
    encrypted_private_key = Column(Text)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="keys")

class ProxyRecord(Base):
    __tablename__ = "proxies"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    domain = Column(String)
    origin_server = Column(String)
    status = Column(String, default="active")
    algorithm = Column(String, default="X25519MLKEM768")
    requests_proxied = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="proxies")

class CertRecord(Base):
    __tablename__ = "certificates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    domain = Column(String)
    algorithm = Column(String, default="ML-DSA-65")
    certificate_pem = Column(Text)
    expiry = Column(DateTime, nullable=True)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="certificates")

class ServiceIdentity(Base):
    """A workload enrolled in the Zero Trust layer.

    Each enrolled service holds a real ML-DSA-65 signing key (the identity) and
    a real ML-KEM-768 key encapsulation key (for session key agreement). The
    access token is a genuine ML-DSA-65 signature over the service name and
    expiry, not a token this server minted and then trusts because it minted it.
    """
    __tablename__ = "service_identities"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    service_name = Column(String, nullable=False)
    # base64 ML-DSA-65 public key + the ML-KEM-768 encapsulation key
    identity_public_key = Column(Text, nullable=False)
    kem_public_key = Column(Text, nullable=False)
    # Retained so the server can actually verify the proofs it issues, and so
    # sessions can be derived after a restart. Both are sealed at rest under
    # LATTICE_MASTER_KEY; neither is ever returned by a route.
    identity_secret_key = Column(Text, nullable=False)
    kem_secret_key = Column(Text, nullable=False)
    status = Column(String, default="active")
    enrolled_at = Column(DateTime, default=datetime.utcnow)
    last_attested_at = Column(DateTime, nullable=True)
    attestation_count = Column(Integer, default=0)
    user = relationship("User", back_populates="service_identities")

class BillingEvent(Base):
    """Append-only audit record of a Stripe webhook event applied to an account.

    ``stripe_event_id`` is unique in practice; it is used to make webhook
    handling idempotent, since Stripe redelivers events until they are 2xx'd.
    """
    __tablename__ = "billing_events"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    stripe_event_id = Column(String, nullable=True)
    event_type = Column(String, nullable=False)
    plan = Column(String, nullable=True)
    payload = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="billing_events")
