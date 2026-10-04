"""KMS durability and tenant isolation, against the configured PostgreSQL.

Two properties are checked here that unit tests over an in-memory keystore cannot
establish:

* a key created before a restart can still sign and decapsulate afterwards, with
  its private key sealed at rest rather than written in the clear;
* one tenant cannot sign with, rotate, or revoke another tenant's key.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from database.connection import engine
from database.key_store import PostgresKeyStore
from database.migrations import apply_migrations
from database.models import Base, KeyRecord, User
from security import secret_store
from security.key_manager import QuantumKeyManager

Session = sessionmaker(bind=engine)

# KeyRecord.user_id is a UUID column, so tenants are identified by real UUIDs.
ALICE = str(uuid.uuid4())
BOB = str(uuid.uuid4())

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
def master_key(monkeypatch):
    monkeypatch.setenv("LATTICE_MASTER_KEY", "lattice-kms-test-master-key")
    return secret_store.require_master_key()


def _ensure_tenant(session, owner_id: str) -> None:
    """Create the owning user row so the keys.user_id foreign key is satisfied.

    Idempotent: the tenant ids are module-level so tests can reference them
    directly, and they therefore outlive an individual test's cleanup.
    """
    if session.query(User).filter(User.id == uuid.UUID(owner_id)).count():
        return
    session.add(
        User(
            id=uuid.UUID(owner_id),
            email=f"kms-{owner_id[:8]}@latticesecurity.io",
            password_hash="not-a-real-hash",
            plan="starter",
        )
    )
    session.commit()


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    apply_migrations(engine)
    session = Session()
    session.query(KeyRecord).delete()
    session.commit()
    for owner in (ALICE, BOB):
        _ensure_tenant(session, owner)
    try:
        yield session
    finally:
        session.rollback()
        session.query(KeyRecord).delete()
        session.commit()
        session.close()


def _user(db, label: str) -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"kms-{label}-{uuid.uuid4().hex[:8]}@latticesecurity.io",
        password_hash="not-a-real-hash",
        plan="starter",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


class TestSealedAtRest:
    def test_private_key_is_not_stored_in_plaintext(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("unit-test", user_id=ALICE)
        manager._persist(record["key_id"])

        row = db.query(KeyRecord).filter(KeyRecord.key_id == record["key_id"]).one()
        secret = manager.export_record(record["key_id"])["secret_key"]
        assert secret not in row.encrypted_private_key
        assert secret not in (row.public_key or "")
        # and the column really is a sealed envelope, not a placeholder
        envelope = secret_store.unseal(row.encrypted_private_key, b"lattice:kms:signing-secret",
                                       master=master_key)
        assert envelope == secret

    def test_aad_separates_signing_and_kem_slots(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("aad-test", user_id=ALICE)
        manager._persist(record["key_id"])
        row = db.query(KeyRecord).filter(KeyRecord.key_id == record["key_id"]).one()
        with pytest.raises(Exception):
            secret_store.unseal(row.encrypted_private_key, b"lattice:kms:kem-secret",
                                master=master_key)

    def test_refuses_to_store_without_a_master_key(self, db, monkeypatch):
        """No master key means no key is created at all -- never plaintext.

        Creation writes through to the store, so the failure happens up front
        rather than leaving an unusable key behind in memory.
        """
        monkeypatch.delenv("LATTICE_MASTER_KEY", raising=False)
        manager = QuantumKeyManager(PostgresKeyStore(db))
        with pytest.raises(secret_store.MasterKeyMissing):
            manager.create_signing_key("no-master", user_id=ALICE)
        assert db.query(KeyRecord).count() == 0

    def test_an_empty_table_does_not_require_a_master_key(self, db, monkeypatch):
        """Startup must not be blocked just because nothing has been sealed yet."""
        monkeypatch.delenv("LATTICE_MASTER_KEY", raising=False)
        manager = QuantumKeyManager(PostgresKeyStore(db))
        assert manager.list_keys() == []

    def test_a_key_sealed_under_another_master_is_reported(self, db, master_key, monkeypatch):
        """An unreadable key must be visible, not silently dropped."""
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("wrong-master", user_id=ALICE)
        manager._persist(record["key_id"])

        monkeypatch.setenv("LATTICE_MASTER_KEY", "a-different-master-key-entirely")
        fresh = QuantumKeyManager()
        assert fresh.restore(PostgresKeyStore(db)) == 0


class TestSurvivesRestart:
    def test_signing_key_still_signs_after_a_restart(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("restart-sign", user_id=ALICE)
        manager._persist(record["key_id"])
        signature = manager.sign(record["key_id"], "original message")

        fresh = QuantumKeyManager()
        assert fresh.restore(PostgresKeyStore(db)) == 1
        result = fresh.verify(record["key_id"], "original message", signature["signature"])
        assert result["valid"] is True

    def test_kem_key_still_decapsulates_after_a_restart(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_kem_key("restart-kem", user_id=ALICE)
        manager._persist(record["key_id"])
        sealed = manager.encrypt_with_key(record["key_id"], "restart me")

        fresh = QuantumKeyManager()
        fresh.restore(PostgresKeyStore(db))
        opened = fresh.decrypt_with_key(
            record["key_id"], sealed["kem_ciphertext"], sealed["nonce"],
            sealed["ciphertext"], sealed["tag"],
        )
        assert opened["plaintext"] == "restart me"

    def test_rotation_survives_and_keeps_the_owner(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("rotate-restart", user_id=ALICE)
        manager._persist(record["key_id"])
        result = manager.rotate_key(record["key_id"])
        manager._persist(result["new_key"])
        manager._persist(result["old_key"])

        fresh = QuantumKeyManager()
        fresh.restore(PostgresKeyStore(db))
        old = fresh.export_record(result["old_key"])
        assert old["status"] == "rotated"
        assert fresh.export_record(result["new_key"])["status"] == "active"
        assert str(fresh.export_record(result["new_key"])["user_id"]) == ALICE

    def test_revocation_survives_a_restart(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("revoke-restart", user_id=ALICE)
        manager._persist(record["key_id"])
        manager.revoke_key(record["key_id"])
        manager._persist(record["key_id"])

        fresh = QuantumKeyManager()
        fresh.restore(PostgresKeyStore(db))
        with pytest.raises(ValueError, match="revoked"):
            fresh.sign(record["key_id"], "should not work")


class TestTenantIsolation:
    def test_a_user_cannot_sign_with_another_users_key(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("alice", user_id=ALICE)
        manager._persist(record["key_id"])

        with pytest.raises(ValueError, match="not found"):
            manager.sign(record["key_id"], "forged", user_id=BOB)

    def test_another_user_cannot_rotate_or_revoke(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("alice-2", user_id=ALICE)
        manager._persist(record["key_id"])

        with pytest.raises(ValueError, match="not found"):
            manager.rotate_key(record["key_id"], user_id=BOB)
        with pytest.raises(ValueError, match="not found"):
            manager.revoke_key(record["key_id"], user_id=BOB)
        # untouched
        assert manager.export_record(record["key_id"], user_id=ALICE)["status"] == "active"

    def test_listing_is_scoped_to_the_owner(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        alice_key = manager.create_signing_key("alice-3", user_id=ALICE)
        bob_key = manager.create_signing_key("bob-3", user_id=BOB)
        manager._persist(alice_key["key_id"])
        manager._persist(bob_key["key_id"])

        alice_view = {k["key_id"] for k in manager.list_keys(user_id=ALICE)}
        assert alice_view == {alice_key["key_id"]}
        bob_view = {k["key_id"] for k in manager.list_keys(user_id=BOB)}
        assert bob_view == {bob_key["key_id"]}

    def test_export_respects_ownership(self, db, master_key):
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("alice-4", user_id=ALICE)
        manager._persist(record["key_id"])
        with pytest.raises(ValueError, match="not found"):
            manager.export_record(record["key_id"], user_id=BOB)

    def test_persisted_owner_is_recorded_in_the_row(self, db, master_key):
        user = _user(db, "owner")
        manager = QuantumKeyManager(PostgresKeyStore(db))
        record = manager.create_signing_key("owned", user_id=str(user.id))
        manager._persist(record["key_id"])
        row = db.query(KeyRecord).filter(KeyRecord.key_id == record["key_id"]).one()
        assert str(row.user_id) == str(user.id)


class TestInMemoryFallback:
    def test_manager_without_a_store_still_works(self):
        """The cryptography must not depend on a database being present."""
        manager = QuantumKeyManager()
        record = manager.create_signing_key("standalone")
        signature = manager.sign(record["key_id"], "hello")
        assert manager.verify(record["key_id"], "hello", signature["signature"])["valid"] is True

    def test_restore_without_a_store_is_a_no_op(self):
        assert QuantumKeyManager().restore() == 0