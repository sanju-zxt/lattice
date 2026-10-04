"""Integration tests for Zero Trust persistence and tenant isolation.

These run against the configured PostgreSQL database, because the properties
under test -- secrets sealed at rest, identities surviving a restart, and one
user's workloads being invisible to another -- only exist at that boundary. They
are the tests that would have caught the original defects: secrets stored in
plaintext, identities lost on restart, and a process-global registry that let any
authenticated user operate on any enrolled workload.
"""
from __future__ import annotations

import base64
import json
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from database.connection import engine
from database.migrations import apply_migrations
from database.models import Base, ServiceIdentity, User
from security.zero_trust import ZeroTrustService, zero_trust
from routers.zerotrust import (
    _IDENTITY_AAD,
    _KEM_AAD,
    _master_key,
    _owned,
    _persist,
    _seal,
    _unseal,
    restore_identities,
)

Session = sessionmaker(bind=engine)

pytestmark = pytest.mark.integration


def _available() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


if not _available():  # pragma: no cover - environment dependent
    pytest.skip("PostgreSQL is not reachable", allow_module_level=True)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    apply_migrations(engine)
    session = Session()
    # Every test starts from an empty identity table, so a row left behind by an
    # earlier run cannot make an assertion pass or fail for the wrong reason.
    session.query(ServiceIdentity).delete()
    session.commit()
    try:
        yield session
    finally:
        session.query(ServiceIdentity).delete()
        session.commit()
        session.close()


@pytest.fixture
def master_key(monkeypatch):
    """A known master key, so sealing is deterministic within the test.

    Returns the *normalised* value the router derives from the environment, since
    ``LATTICE_MASTER_KEY`` is raw passphrase material that gets base64url encoded.
    """
    monkeypatch.setenv("LATTICE_MASTER_KEY", "lattice-test-master-key")
    return _master_key()


def _user(db, label: str) -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"zt-{label}-{uuid.uuid4().hex[:8]}@latticesecurity.io",
        password_hash="not-a-real-hash",
        plan="starter",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture(autouse=True)
def clean_registry():
    """The service singleton is module-level; keep tests independent of it."""
    zero_trust._identities.clear()
    yield
    zero_trust._identities.clear()


class TestSealingAtRest:
    def test_secrets_are_not_stored_in_plaintext(self, db, master_key):
        user = _user(db, "seal")
        service = zero_trust.enroll("billing.internal")
        secrets = zero_trust.server_secrets("billing.internal")
        _persist(db, user, "billing.internal")

        row = (
            db.query(ServiceIdentity)
            .filter(ServiceIdentity.service_name == "billing.internal")
            .one()
        )
        stored = row.identity_secret_key
        # the real secret must not be recoverable by reading the column
        assert secrets["identity_secret_key"] not in stored
        assert secrets["kem_secret_key"] not in row.kem_secret_key
        # and it must be a real AES-GCM envelope
        envelope = json.loads(stored)
        assert set(envelope) >= {"algorithm", "nonce", "ciphertext", "tag"}
        assert envelope["algorithm"].startswith("AES-256-GCM")

    def test_sealed_value_round_trips_under_the_master_key(self, master_key):
        envelope = _seal(master_key, "top-secret", _IDENTITY_AAD)
        assert _unseal(master_key, envelope, _IDENTITY_AAD) == "top-secret"

    def test_aad_separates_the_two_key_slots(self, master_key):
        """A sealed KEM key must not open as an identity key."""
        envelope = _seal(master_key, "kem-material", _KEM_AAD)
        with pytest.raises(Exception):
            _unseal(master_key, envelope, _IDENTITY_AAD)

    def test_wrong_master_key_cannot_unseal(self, master_key):
        envelope = _seal(master_key, "top-secret", _IDENTITY_AAD)
        wrong = base64.urlsafe_b64encode(b"a-completely-different-master-key").decode()
        with pytest.raises(Exception):
            _unseal(wrong, envelope, _IDENTITY_AAD)

    def test_refuses_to_persist_without_a_master_key(self, db, monkeypatch):
        """Failing closed beats silently storing secrets in the clear."""
        monkeypatch.delenv("LATTICE_MASTER_KEY", raising=False)
        user = _user(db, "nomaster")
        zero_trust.enroll("orphan.internal")
        with pytest.raises(HTTPException) as excinfo:
            _persist(db, user, "orphan.internal")
        assert excinfo.value.status_code == 503
        assert "plaintext" in str(excinfo.value.detail).lower()


class TestRestartHydration:
    def test_identities_survive_a_restart(self, db, master_key):
        """A fresh process must be able to verify previously issued proofs."""
        user = _user(db, "restart")
        zero_trust.enroll("search.internal")
        _persist(db, user, "search.internal")
        token = zero_trust.attest("search.internal")

        # simulate the restart: the in-process registry is empty
        zero_trust._identities.clear()
        assert zero_trust.is_enrolled("search.internal") is False

        restored = restore_identities(db)
        assert restored >= 1
        assert zero_trust.is_enrolled("search.internal") is True

        # the proof minted before the restart still verifies
        result = zero_trust.verify_attestation(token, expected_audience="lattice")
        assert result["allowed"] is True

    def test_restored_identity_can_still_derive_a_session(self, db, master_key):
        user = _user(db, "session")
        for name in ("a.internal", "b.internal"):
            zero_trust.enroll(name)
            _persist(db, user, name)

        zero_trust._identities.clear()
        restore_identities(db)
        session = zero_trust.negotiate_session("a.internal", "b.internal")
        assert session["decapsulated_by"] == "b.internal"
        assert session["caller_cannot_derive_secret"] is True

    def test_a_row_that_cannot_be_unsealed_is_skipped_not_fatal(self, db, master_key):
        """One unreadable row must not take the whole layer down at boot."""
        user = _user(db, "corrupt")
        zero_trust.enroll("good.internal")
        _persist(db, user, "good.internal")

        bad = ServiceIdentity(
            user_id=user.id,
            service_name="corrupt.internal",
            identity_public_key="lattice:mldsa-65:AAAA",
            kem_public_key="lattice:ml-kem-768:AAAA",
            identity_secret_key="not-a-valid-envelope",
            kem_secret_key="not-a-valid-envelope",
            status="active",
        )
        db.add(bad)
        db.commit()

        zero_trust._identities.clear()
        restore_identities(db)
        assert zero_trust.is_enrolled("good.internal") is True
        assert zero_trust.is_enrolled("corrupt.internal") is False


class TestTenantIsolation:
    def test_a_user_cannot_reach_another_users_workload(self, db, master_key):
        alice = _user(db, "alice")
        bob = _user(db, "bob")
        zero_trust.enroll("alice-service.internal")
        _persist(db, alice, "alice-service.internal")

        with pytest.raises(HTTPException) as excinfo:
            _owned(db, bob, "alice-service.internal")
        assert excinfo.value.status_code == 404

    def test_owned_lookup_returns_the_callers_own_row(self, db, master_key):
        alice = _user(db, "owner")
        zero_trust.enroll("mine.internal")
        _persist(db, alice, "mine.internal")
        assert _owned(db, alice, "mine.internal").service_name == "mine.internal"


class TestRestoreMethod:
    def test_restore_rejects_a_blank_name(self):
        service = ZeroTrustService()
        with pytest.raises(ValueError):
            service.restore(
                service_name="   ",
                identity_public_key="a",
                identity_secret_key="b",
                kem_public_key="c",
                kem_secret_key="d",
            )

    def test_restored_identity_reports_its_real_algorithms(self, db, master_key):
        """The algorithm labels are read from the keys, not hardcoded."""
        user = _user(db, "algo")
        zero_trust.enroll("algo.internal")
        _persist(db, user, "algo.internal")
        zero_trust._identities.clear()
        restore_identities(db)
        identity = zero_trust.public_identity("algo.internal")
        assert identity["identity_algorithm"] == "ML-DSA-65"
        assert identity["session_algorithm"] == "ML-KEM-768"

    def test_restore_rejects_material_of_the_wrong_kind(self):
        """A restored identity must be the key type the policy will accept."""
        service = ZeroTrustService()
        with pytest.raises(ValueError, match="mldsa-pub"):
            service.restore(
                service_name="impostor.internal",
                identity_public_key="lattice:mlkem-pub:AAAA",
                identity_secret_key="x",
                kem_public_key="lattice:mlkem-pub:AAAA",
                kem_secret_key="y",
            )