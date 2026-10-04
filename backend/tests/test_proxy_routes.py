"""End-to-end HTTP verification of the proxy layer.

The registry unit tests cover the manager; these drive the actual routes through
FastAPI with two authenticated tenants, which is the only way to catch a route
that forgets to pass the owner id down to the manager.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from fastapi import Header

from database.connection import get_db
from database.models import ProxyRecord, User
from routers.auth import get_current_user
from security import proxy_manager as pm

try:
    from main import app
    _available = True
except Exception:  # pragma: no cover - import-time environment issue
    app = None
    _available = False

if not _available:  # pragma: no cover - environment dependent
    pytest.skip("FastAPI app could not be imported", allow_module_level=True)


@pytest.fixture
def session():
    from database.connection import SessionLocal
    db = SessionLocal()
    db.query(ProxyRecord).delete()
    db.commit()
    try:
        yield db
    finally:
        db.query(ProxyRecord).delete()
        db.commit()
        db.close()


def _user(db, label: str) -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"proxy-{label}-{uuid.uuid4().hex[:8]}@latticesecurity.io",
        password_hash="not-a-real-hash",
        plan="starter",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def client(session):
    """A TestClient whose identity is chosen by the X-Test-User header."""
    pm.proxy_manager._proxies.clear()

    def _who(user_id: uuid.UUID):
        def _dep():
            return session.query(User).filter(User.id == user_id).one()
        return _dep

    identities = {}

    def _get_current_user(x_test_user: str = Header(None)):
        return session.query(User).filter(User.id == identities[x_test_user]).one()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = _get_current_user
    try:
        with TestClient(app) as c:
            c.identities = identities
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
        pm.proxy_manager._proxies.clear()


class TestProxyRoutesOverHTTP:
    def test_add_then_list_round_trips(self, client, session):
        alice = _user(session, "alice")
        client.identities["alice"] = alice.id
        headers = {"X-Test-User": "alice"}

        added = client.post("/proxy/add", json={
            "domain": "alice.example.com", "origin_server": "10.0.0.5",
        }, headers=headers)
        assert added.status_code == 200, added.text
        assert added.json()["verified"] is False
        assert added.json()["tls_negotiated"] is None

        listed = client.get("/proxy/list", headers=headers)
        assert listed.status_code == 200
        assert listed.json()["proxies"] == ["alice.example.com"]
        assert [p["domain"] for p in listed.json()["proxy_configs"]] == ["alice.example.com"]

    def test_classical_kex_is_rejected_with_a_reason(self, client, session):
        alice = _user(session, "alice")
        client.identities["alice"] = alice.id
        r = client.post("/proxy/add", json={
            "domain": "weak.example.com", "origin_server": "10.0.0.5",
            "kex": "X25519",
        }, headers={"X-Test-User": "alice"})
        assert r.status_code == 400
        assert "ML-KEM" in r.json()["detail"]

    def test_invalid_domain_is_rejected(self, client, session):
        alice = _user(session, "alice")
        client.identities["alice"] = alice.id
        r = client.post("/proxy/add", json={
            "domain": "not a domain", "origin_server": "10.0.0.5",
        }, headers={"X-Test-User": "alice"})
        assert r.status_code == 400

    def test_list_does_not_leak_another_tenant(self, client, session):
        alice = _user(session, "alice")
        bob = _user(session, "bob")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id

        client.post("/proxy/add", json={
            "domain": "alice.example.com", "origin_server": "10.0.0.5",
        }, headers={"X-Test-User": "alice"})

        r = client.get("/proxy/list", headers={"X-Test-User": "bob"})
        assert r.status_code == 200
        assert r.json()["proxies"] == []
        assert r.json()["proxy_configs"] == []

    def test_status_of_another_tenants_domain_is_404(self, client, session):
        alice = _user(session, "alice")
        bob = _user(session, "bob")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id

        client.post("/proxy/add", json={
            "domain": "alice.example.com", "origin_server": "10.0.0.5",
        }, headers={"X-Test-User": "alice"})

        assert client.get("/proxy/alice.example.com",
                          headers={"X-Test-User": "bob"}).status_code == 404
        assert client.get("/proxy/alice.example.com",
                          headers={"X-Test-User": "alice"}).status_code == 200

    def test_delete_cannot_remove_another_tenants_proxy(self, client, session):
        alice = _user(session, "alice")
        bob = _user(session, "bob")
        client.identities["alice"] = alice.id
        client.identities["bob"] = bob.id

        client.post("/proxy/add", json={
            "domain": "alice.example.com", "origin_server": "10.0.0.5",
        }, headers={"X-Test-User": "alice"})

        assert client.delete("/proxy/alice.example.com",
                             headers={"X-Test-User": "bob"}).status_code == 404
        # Alice's proxy survived the attempt.
        assert client.get("/proxy/alice.example.com",
                          headers={"X-Test-User": "alice"}).status_code == 200

    def test_owner_can_delete(self, client, session):
        alice = _user(session, "alice")
        client.identities["alice"] = alice.id
        headers = {"X-Test-User": "alice"}
        client.post("/proxy/add", json={
            "domain": "alice.example.com", "origin_server": "10.0.0.5",
        }, headers=headers)

        r = client.delete("/proxy/alice.example.com", headers=headers)
        assert r.status_code == 200
        assert r.json()["status"] == "removed"
        assert client.get("/proxy/list", headers=headers).json()["proxies"] == []

    def test_repeat_registration_does_not_duplicate_the_row(self, client, session):
        alice = _user(session, "alice")
        client.identities["alice"] = alice.id
        headers = {"X-Test-User": "alice"}
        body = {"domain": "alice.example.com", "origin_server": "10.0.0.5"}
        client.post("/proxy/add", json=body, headers=headers)
        again = client.post("/proxy/add", json=body, headers=headers)
        assert again.json()["status"] == "already-registered"
        assert client.get("/proxy/list", headers=headers).json()["count"] == 1

    @pytest.mark.parametrize("headers", [
        {},                                    # no token
        {"Authorization": "Bearer not-a-jwt"},  # malformed token
        {"Authorization": "Basic dXNlcjpwdw=="},  # wrong scheme
    ])
    def test_real_auth_dependency_rejects_unauthenticated_calls(self, headers):
        """The override above bypasses auth, so check the genuine dependency."""
        saved = app.dependency_overrides.pop(get_current_user, None)
        try:
            with TestClient(app) as anon:
                for path in ("/proxy/list", "/proxy/example.com"):
                    r = anon.get(path, headers=headers)
                    assert r.status_code in (401, 403), f"{path} returned {r.status_code}"
                r = anon.post("/proxy/add", json={
                    "domain": "evil.example.com", "origin_server": "10.0.0.5",
                }, headers=headers)
                assert r.status_code in (401, 403)
                # Nothing may have been registered by an anonymous caller.
                assert "evil.example.com" not in [
                    p["domain"] for p in pm.proxy_manager.list_proxies()
                ]
        finally:
            if saved is not None:
                app.dependency_overrides[get_current_user] = saved