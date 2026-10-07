"""HTTP-level tests for the Zero Trust product surface.

``test_security_layers.py`` proves the cryptography in-process and
``test_zerotrust_persistence.py`` proves sealing and tenant isolation at the
helper level. These drive the actual routes through FastAPI with two tenants,
covering what makes this sellable rather than merely correct:

* the lifecycle -- enroll, attest, revoke, reinstate -- enforced end to end;
* the access gate that actually denies a workload's proof and records why;
* the audit trail an operator can review, tenant-scoped and restart-proof;
* every route demanding the same JWT auth as the rest of the API.
"""
from __future__ import annotations

import base64
import uuid
from datetime import datetime, timedelta

import pytest
from fastapi import Header
from fastapi.testclient import TestClient
from sqlalchemy import text

from database.connection import SessionLocal, engine, get_db
from database.models import ServiceIdentity, User
from database.zt_models import ZTAuditEvent
from routers.auth import get_current_user
from routers.zerotrust import restore_identities
from security.zero_trust import zero_trust
from utils import crypto

try:
    from main import app
    _available = True
except Exception:  # pragma: no cover - import-time environment issue
    app = None
    _available = False

pytestmark = pytest.mark.integration


def _db_available() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


if not _available or not _db_available():  # pragma: no cover - environment dependent
    pytest.skip("FastAPI app or PostgreSQL unavailable", allow_module_level=True)


def _wipe(db) -> None:
    """Empty the tables this suite writes, so nothing leaks between tests."""
    db.rollback()
    db.query(ZTAuditEvent).delete()
    db.query(ServiceIdentity).delete()
    db.query(User).filter(User.email.like("zt-product-%")).delete(synchronize_session=False)
    db.commit()


@pytest.fixture
def session():
    db = SessionLocal()
    _wipe(db)
    try:
        yield db
    finally:
        _wipe(db)
        db.close()


@pytest.fixture(autouse=True)
def clean_registry():
    """The service singleton is module-level; keep tests independent of it."""
    zero_trust._identities.clear()
    yield
    zero_trust._identities.clear()


@pytest.fixture
def master_key(monkeypatch):
    """A known master key, so the routes can seal identity secrets at rest."""
    monkeypatch.setenv("LATTICE_MASTER_KEY", "lattice-test-master-key")


def _user(db, label: str) -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"zt-product-{label}-{uuid.uuid4().hex[:8]}@latticesecurity.io",
        password_hash="not-a-real-hash",
        plan="starter",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def client(session, master_key):
    """A TestClient whose identity is chosen by the X-Test-User header."""
    identities: dict[str, uuid.UUID] = {}

    def _get_current_user(x_test_user: str = Header(None)):
        return session.query(User).filter(User.id == identities[x_test_user]).one()

    def _override_get_db():
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _get_current_user
    try:
        with TestClient(app) as c:
            c.identities = identities
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
        zero_trust._identities.clear()


H = lambda who: {"X-Test-User": who}  # noqa: E731


def _enroll(client, name: str, who: str = "alice") -> dict:
    r = client.post("/zerotrust/enroll", json={"service_name": name}, headers=H(who))
    assert r.status_code == 200, r.text
    return r.json()


def _attest(client, name: str, who: str = "alice", audience: str = "lattice") -> dict:
    r = client.post(
        "/zerotrust/attest", json={"service_name": name, "audience": audience}, headers=H(who)
    )
    assert r.status_code == 200, r.text
    return r.json()


def _access(client, token: dict, *, who: str = "alice", resource: str = "payments.write",
            audience: str = "lattice", signature: str | None = None):
    return client.post("/zerotrust/access", json={
        "service_name": token["service_name"],
        "resource": resource,
        "payload": token["payload"],
        "signature": signature if signature is not None else token["signature"],
        "algorithm": token["algorithm"],
        "audience": audience,
    }, headers=H(who))


def _events(db, **filters) -> list[dict]:
    query = db.query(ZTAuditEvent)
    for column, value in filters.items():
        query = query.filter(getattr(ZTAuditEvent, column) == value)
    return query.order_by(ZTAuditEvent.created_at.desc()).all()


class TestAuditTrail:
    def test_enroll_attest_and_verify_are_recorded(self, client, session):
        alice = _user(session, "audit")
        client.identities["alice"] = alice.id
        _enroll(client, "billing.internal")
        token = _attest(client, "billing.internal")
        client.post("/zerotrust/verify", json=token, headers=H("alice"))

        rows = _events(session, user_id=alice.id)
        pairs = {(row.event, row.outcome) for row in rows}
        assert ("enroll", "enrolled") in pairs
        assert ("attest", "issued") in pairs
        assert ("verify", "allowed") in pairs
        # Every entry names the operator who performed the action.
        assert all(row.actor == alice.email for row in rows)
        assert all(row.service_name == "billing.internal" for row in rows)
        # Newest first, timestamps never increasing down the page.
        stamps = [row.created_at for row in rows]
        assert stamps == sorted(stamps, reverse=True)

    def test_denied_verifications_are_recorded_too(self, client, session):
        alice = _user(session, "denied")
        client.identities["alice"] = alice.id
        _enroll(client, "billing.internal")
        token = _attest(client, "billing.internal")
        raw = bytearray(base64.b64decode(token["signature"]))
        raw[0] ^= 0xFF
        tampered = dict(token, signature=base64.b64encode(bytes(raw)).decode())

        r = client.post("/zerotrust/verify", json=tampered, headers=H("alice"))
        assert r.status_code == 200
        assert r.json()["allowed"] is False

        rows = _events(session, user_id=alice.id, event="verify")
        assert [row.outcome for row in rows] == ["denied"]
        assert "does not verify" in rows[0].detail

    def test_audit_trail_is_tenant_scoped(self, client, session):
        alice = _user(session, "owner")
        bob = _user(session, "stranger")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id
        _enroll(client, "alice-internal")
        _attest(client, "alice-internal")

        r = client.get("/zerotrust/audit", headers=H("bob"))
        assert r.status_code == 200
        assert r.json() == {"events": [], "count": 0}
        # Alice's trail is intact.
        assert client.get("/zerotrust/audit", headers=H("alice")).json()["count"] >= 2

    def test_audit_can_be_filtered_by_event_and_service(self, client, session):
        alice = _user(session, "filter")
        client.identities["alice"] = alice.id
        _enroll(client, "a.internal")
        _attest(client, "a.internal")
        _enroll(client, "b.internal")

        r = client.get("/zerotrust/audit", params={"event": "attest"}, headers=H("alice"))
        assert r.json()["count"] == 1
        assert r.json()["events"][0]["service_name"] == "a.internal"

        r = client.get(
            "/zerotrust/audit",
            params={"event": "enroll", "service_name": "b.internal"},
            headers=H("alice"),
        )
        assert r.json()["count"] == 1
        assert r.json()["events"][0]["service_name"] == "b.internal"

    def test_audit_rows_survive_a_restart(self, client, session):
        """The trail is read from the database, so a restart loses nothing."""
        alice = _user(session, "restart")
        client.identities["alice"] = alice.id
        _enroll(client, "search.internal")
        _attest(client, "search.internal")

        zero_trust._identities.clear()
        restore_identities(session)

        r = client.get("/zerotrust/audit", headers=H("alice"))
        assert r.status_code == 200
        assert r.json()["count"] >= 2
        assert {e["event"] for e in r.json()["events"]} >= {"enroll", "attest"}

    def test_audit_rejects_an_out_of_range_limit(self, client, session):
        alice = _user(session, "limit")
        client.identities["alice"] = alice.id
        assert client.get(
            "/zerotrust/audit", params={"limit": 5000}, headers=H("alice")
        ).status_code == 422


class TestAuthenticationRequired:
    @pytest.mark.parametrize("method,path,body", [
        ("get", "/zerotrust/audit", None),
        ("get", "/zerotrust/services", None),
        ("get", "/zerotrust/policy", None),
        ("post", "/zerotrust/enroll", {"service_name": "evil.internal"}),
        ("post", "/zerotrust/attest", {"service_name": "evil.internal"}),
        ("post", "/zerotrust/policy/check", {"algorithm": "ML-DSA-65"}),
        ("post", "/zerotrust/access", {
            "service_name": "evil.internal", "resource": "r", "payload": "p",
            "signature": "s", "algorithm": "ML-DSA-65",
        }),
        ("post", "/zerotrust/services/evil.internal/revoke", None),
        ("post", "/zerotrust/services/evil.internal/reinstate", None),
        ("delete", "/zerotrust/services/evil.internal", None),
    ])
    def test_every_route_demands_a_token(self, client, session, method, path, body):
        """The auth override is bypassed for this check: the real dependency
        must reject anonymous callers, and nothing may be written while it does."""
        saved = app.dependency_overrides.pop(get_current_user, None)
        try:
            call = getattr(client, method)
            r = call(path, json=body) if body is not None else call(path)
            assert r.status_code in (401, 403), f"{method} {path} -> {r.status_code}"
        finally:
            if saved is not None:
                app.dependency_overrides[get_current_user] = saved
        assert session.query(ZTAuditEvent).count() == 0
        assert session.query(ServiceIdentity).count() == 0


class TestRevokeLifecycle:
    def test_revoke_denies_new_and_already_issued_proofs(self, client, session):
        alice = _user(session, "revoke")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")

        ok = client.post("/zerotrust/verify", json=token, headers=H("alice"))
        assert ok.json()["allowed"] is True

        r = client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))
        assert r.status_code == 200
        assert r.json()["status"] == "revoked"

        # A proof already in circulation stops opening anything at once.
        after = client.post("/zerotrust/verify", json=token, headers=H("alice"))
        assert after.status_code == 200
        assert after.json()["allowed"] is False
        assert after.json()["verdict"] == "denied"
        assert any("revoked" in reason for reason in after.json()["reasons"])

        # And no new proof may be minted.
        refused = client.post(
            "/zerotrust/attest", json={"service_name": "payments.internal"}, headers=H("alice")
        )
        assert refused.status_code == 403
        assert "revoked" in refused.json()["detail"]

        # The audit trail shows the revocation.
        revocations = _events(session, user_id=alice.id, event="revoke")
        assert [row.outcome for row in revocations] == ["revoked"]

    def test_revocation_survives_a_restart(self, client, session):
        alice = _user(session, "dead")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))

        zero_trust._identities.clear()
        assert restore_identities(session) == 0  # only row is revoked

        # The workload stays visible as revoked instead of vanishing.
        listed = client.get("/zerotrust/services", headers=H("alice")).json()
        assert listed["count"] == 1
        assert listed["service_details"][0]["status"] == "revoked"

        refused = client.post(
            "/zerotrust/attest", json={"service_name": "payments.internal"}, headers=H("alice")
        )
        assert refused.status_code == 403

    def test_reinstate_returns_the_identity_to_service(self, client, session):
        alice = _user(session, "reinstate")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")
        client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))

        r = client.post("/zerotrust/services/payments.internal/reinstate", headers=H("alice"))
        assert r.status_code == 200
        assert r.json()["status"] == "active"

        fresh = _attest(client, "payments.internal")
        assert fresh["attestation_count"] == 2
        assert client.post("/zerotrust/verify", json=fresh, headers=H("alice")).json()["allowed"] is True
        # The pre-revocation proof is valid again too: the identity and its
        # keys were never destroyed, only the status changed.
        assert client.post("/zerotrust/verify", json=token, headers=H("alice")).json()["allowed"] is True
        assert ("reinstate", "reinstated") in {
            (row.event, row.outcome) for row in _events(session, user_id=alice.id)
        }

    def test_reinstate_rehydrates_a_row_restored_after_restart(self, client, session):
        """Revoked rows are skipped at startup, so reinstate must unseal them."""
        alice = _user(session, "rehydrate")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))

        zero_trust._identities.clear()
        assert restore_identities(session) == 0

        r = client.post("/zerotrust/services/payments.internal/reinstate", headers=H("alice"))
        assert r.status_code == 200
        assert zero_trust.is_enrolled("payments.internal") is True
        assert _attest(client, "payments.internal")["service_name"] == "payments.internal"

    def test_a_revoked_identity_cannot_open_a_session(self, client, session):
        alice = _user(session, "session")
        client.identities["alice"] = alice.id
        for name in ("a.internal", "b.internal"):
            _enroll(client, name)
        client.post("/zerotrust/services/b.internal/revoke", headers=H("alice"))

        r = client.post(
            "/zerotrust/session", json={"caller": "a.internal", "callee": "b.internal"},
            headers=H("alice"),
        )
        assert r.status_code == 403
        assert "revoked" in r.json()["detail"]
        assert _events(session, user_id=alice.id, event="session")[0].outcome == "denied"

    def test_lifecycle_is_tenant_scoped(self, client, session):
        alice = _user(session, "victim")
        bob = _user(session, "attacker")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id
        _enroll(client, "alice.internal")

        assert client.post(
            "/zerotrust/services/alice.internal/revoke", headers=H("bob")
        ).status_code == 404
        assert client.post(
            "/zerotrust/services/alice.internal/reinstate", headers=H("bob")
        ).status_code == 404
        # Untouched: Alice can still attest.
        assert _attest(client, "alice.internal")["service_name"] == "alice.internal"
        # And Bob's attempted actions left no trace in Alice's trail.
        assert all(
            row.actor == alice.email for row in _events(session, user_id=alice.id)
        )

    def test_repeated_lifecycle_calls_conflict(self, client, session):
        alice = _user(session, "repeat")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")

        assert client.post(
            "/zerotrust/services/payments.internal/reinstate", headers=H("alice")
        ).status_code == 409  # never revoked
        client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))
        assert client.post(
            "/zerotrust/services/payments.internal/revoke", headers=H("alice")
        ).status_code == 409  # already revoked


class TestGatedAccess:
    def test_valid_proof_grants_access_and_is_recorded(self, client, session):
        alice = _user(session, "grant")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")

        r = _access(client, token, resource="ledger.write")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["access"] == "granted"
        assert body["allowed"] is True
        assert body["resource"] == "ledger.write"
        assert body["signature_valid"] is True

        rows = _events(session, user_id=alice.id, event="access")
        assert [row.outcome for row in rows] == ["allowed"]
        assert rows[0].resource == "ledger.write"

    def test_tampered_proof_is_denied_and_recorded(self, client, session):
        alice = _user(session, "tamper")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")

        raw = bytearray(base64.b64decode(token["signature"]))
        raw[0] ^= 0xFF
        forged = base64.b64encode(bytes(raw)).decode()

        body = _access(client, token, signature=forged).json()
        assert body["access"] == "denied"
        assert body["signature_valid"] is False
        assert any("does not verify" in reason for reason in body["reasons"])

        rows = _events(session, user_id=alice.id, event="access")
        assert rows[0].outcome == "denied"
        assert "does not verify" in rows[0].detail

    def test_expired_proof_is_denied_and_recorded(self, client, session):
        alice = _user(session, "expired")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")

        # A genuinely signed token whose validity window has passed: signed
        # with the workload's own key, so only the expiry check can reject it.
        secrets = zero_trust.server_secrets("payments.internal")
        payload = "|".join([
            "payments.internal", "lattice",
            (datetime.utcnow() - timedelta(seconds=5)).isoformat(), "ML-DSA-65",
        ])
        signature = base64.b64encode(
            crypto.mldsa_sign(secrets["identity_secret_key"], payload)
        ).decode()
        stale = dict(token, payload=payload, signature=signature)

        body = _access(client, stale).json()
        assert body["access"] == "denied"
        assert "Token has expired." in body["reasons"]
        assert _events(session, user_id=alice.id, event="access")[0].outcome == "denied"

    def test_audience_is_enforced_at_the_gate(self, client, session):
        alice = _user(session, "audience")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal", audience="partner-portal")

        wrong = _access(client, token, audience="lattice").json()
        assert wrong["access"] == "denied"
        assert any("audience" in reason for reason in wrong["reasons"])

        right = _access(client, token, audience="partner-portal").json()
        assert right["access"] == "granted"

    def test_unenrolled_service_is_denied_and_the_probing_is_visible(self, client, session):
        alice = _user(session, "ghost")
        client.identities["alice"] = alice.id
        ghost = {
            "service_name": "ghost.internal", "resource": "ledger.write",
            "payload": "x", "signature": "y", "algorithm": "ML-DSA-65",
        }
        r = client.post("/zerotrust/access", json=ghost, headers=H("alice"))
        assert r.status_code == 404

        rows = _events(session, user_id=alice.id, event="access")
        assert rows[0].outcome == "denied"
        assert rows[0].service_name == "ghost.internal"
        assert "not enrolled" in rows[0].detail

    def test_another_tenants_proof_cannot_open_the_gate(self, client, session):
        alice = _user(session, "alice-t")
        bob = _user(session, "bob-t")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")

        # Bob does not own the workload: the gate hides it behind a 404...
        assert _access(client, token, who="bob").status_code == 404
        # ...but still records that he tried.
        assert _events(session, user_id=bob.id, event="access")[0].outcome == "denied"
        # Alice, the owner, is unaffected.
        assert _access(client, token, who="alice").json()["access"] == "granted"

    def test_a_revoked_workloads_proof_is_denied_at_the_gate(self, client, session):
        alice = _user(session, "revoked-gate")
        client.identities["alice"] = alice.id
        _enroll(client, "payments.internal")
        token = _attest(client, "payments.internal")
        client.post("/zerotrust/services/payments.internal/revoke", headers=H("alice"))

        body = _access(client, token).json()
        assert body["access"] == "denied"
        assert any("revoked" in reason for reason in body["reasons"])


class TestInventoryMetadata:
    def test_attestation_metadata_is_persisted_not_just_in_process(self, client, session):
        alice = _user(session, "meta")
        client.identities["alice"] = alice.id
        _enroll(client, "billing.internal")
        _attest(client, "billing.internal")
        second = _attest(client, "billing.internal")

        assert second["attestation_count"] == 2

        listed = client.get("/zerotrust/services", headers=H("alice")).json()
        detail = listed["service_details"][0]
        assert detail["status"] == "active"
        assert detail["attestation_count"] == 2
        assert detail["last_attested_at"] is not None
        assert detail["enrolled_at"] is not None
        before = detail["last_attested_at"]

        # Restart: the counts and timestamps come back from the row, not memory.
        zero_trust._identities.clear()
        restore_identities(session)
        detail = client.get("/zerotrust/services", headers=H("alice")).json()[
            "service_details"
        ][0]
        assert detail["attestation_count"] == 2
        assert detail["last_attested_at"] == before

    def test_inventory_reports_the_real_algorithms_from_the_key_material(self, client, session):
        alice = _user(session, "algs")
        client.identities["alice"] = alice.id
        _enroll(client, "billing.internal")
        detail = client.get("/zerotrust/services", headers=H("alice")).json()[
            "service_details"
        ][0]
        assert detail["identity_algorithm"] == "ML-DSA-65"
        assert detail["session_algorithm"] == "ML-KEM-768"
        assert detail["post_quantum_effective_bits"] == 192

    def test_inventory_is_tenant_scoped(self, client, session):
        alice = _user(session, "inv-a")
        bob = _user(session, "inv-b")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id
        _enroll(client, "alice.internal")

        listed = client.get("/zerotrust/services", headers=H("bob")).json()
        assert listed["count"] == 0
        assert listed["services"] == []
        assert listed["service_details"] == []
