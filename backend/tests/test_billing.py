"""Subscription billing — plan catalog, plan gating, Stripe routes.

These tests never touch the network. Stripe is either unconfigured (which the
routes must survive: the app is demo-safe with no keys at all) or replaced by a
stub, and webhook signatures are computed locally with HMAC the same way
Stripe's own tooling does.
"""
import hashlib
import hmac
import json
import time
import uuid

import pytest
from fastapi import Header, HTTPException
from fastapi.testclient import TestClient

from database.connection import get_db
from database.models import BillingEvent, User
from routers.auth import get_current_user
from security.plans import catalog, require_plan

try:
    import stripe
except ImportError:  # pragma: no cover - dep is in requirements.txt
    stripe = None

try:
    from main import app
    _available = True
except Exception:  # pragma: no cover - import-time environment issue
    app = None
    _available = False

if not _available or stripe is None:  # pragma: no cover - environment dependent
    pytest.skip("FastAPI app (or stripe) could not be imported", allow_module_level=True)


# --------------------------------------------------------------------------
# Fixtures — same shape as tests/test_proxy_routes.py: a real session, identity
# chosen per-request by an X-Test-User header, and rows cleaned up afterwards.
# --------------------------------------------------------------------------

@pytest.fixture
def session():
    from database.connection import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        bill_ids = [
            uid for (uid,) in db.query(User.id).filter(User.email.like("billtest-%")).all()
        ]
        if bill_ids:
            db.query(BillingEvent).filter(BillingEvent.user_id.in_(bill_ids)) \
                .delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(bill_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()


def _user(db, plan: str = "starter") -> User:
    user = User(
        id=uuid.uuid4(),
        email=f"billtest-{uuid.uuid4().hex[:10]}@latticesecurity.io",
        password_hash="not-a-real-hash",
        plan=plan,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def client(session):
    def _get_current_user(x_test_user: str = Header(None)):
        return session.query(User).filter(User.id == x_test_user).one()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = _get_current_user
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def _auth(user: User) -> dict:
    return {"X-Test-User": str(user.id)}


def _sign(payload: bytes, secret: str, ts: int | None = None) -> str:
    """Stripe's webhook signature scheme, computed locally. No network."""
    ts = ts if ts is not None else int(time.time())
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def _post_webhook(client, event: dict, secret: str):
    payload = json.dumps(event).encode()
    return client.post(
        "/billing/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "stripe-signature": _sign(payload, secret),
        },
    )


class _FakeSession:
    url = "https://checkout.stripe.com/c/pay/cs_test_123"


# --------------------------------------------------------------------------
# Plan catalog
# --------------------------------------------------------------------------

class TestPlanCatalog:
    def test_catalog_lists_all_three_plans_in_tier_order(self):
        ids = [p["id"] for p in catalog()]
        assert ids == ["starter", "professional", "enterprise"]

    def test_every_plan_has_price_tagline_features_and_limits(self):
        for index, plan in enumerate(catalog()):
            assert set(plan) >= {
                "id", "name", "price_monthly_usd", "tagline",
                "features", "scans_per_month", "tier", "paid",
            }
            assert isinstance(plan["price_monthly_usd"], int)
            assert plan["price_monthly_usd"] >= 0
            assert plan["features"], f"{plan['id']} must describe what it includes"
            assert plan["scans_per_month"] > 0
            assert plan["tier"] == index

    def test_starter_is_free_and_paid_plans_cost_money(self):
        by_id = {p["id"]: p for p in catalog()}
        assert by_id["starter"]["price_monthly_usd"] == 0
        assert by_id["starter"]["paid"] is False
        for pid in ("professional", "enterprise"):
            assert by_id[pid]["price_monthly_usd"] > 0
            assert by_id[pid]["paid"] is True

    def test_paid_limits_are_strictly_larger_than_the_tier_below(self):
        limits = [p["scans_per_month"] for p in catalog()]
        assert limits == sorted(limits) and len(set(limits)) == len(limits)

    def test_unknown_tier_is_rejected_at_wiring_time(self):
        with pytest.raises(ValueError):
            require_plan("platinum")

    def test_plans_endpoint_is_public_and_reports_checkout_state(self, client):
        r = client.get("/billing/plans")  # no auth header
        assert r.status_code == 200, r.text
        body = r.json()
        assert [p["id"] for p in body["plans"]] == ["starter", "professional", "enterprise"]
        assert body["currency"] == "usd"
        assert body["interval"] == "month"
        assert isinstance(body["checkout_enabled"], bool)


# --------------------------------------------------------------------------
# require_plan gating
# --------------------------------------------------------------------------

class TestRequirePlan:
    def test_starter_passes_the_starter_gate(self, session):
        user = _user(session, plan="starter")
        assert require_plan("starter")(user) is user

    def test_higher_plan_passes_a_lower_gate(self, session):
        user = _user(session, plan="enterprise")
        assert require_plan("starter")(user) is user
        assert require_plan("professional")(user) is user

    def test_lower_plan_is_denied_with_a_clear_detail(self, session):
        user = _user(session, plan="starter")
        with pytest.raises(HTTPException) as exc:
            require_plan("professional")(user)
        assert exc.value.status_code == 403
        assert "professional" in exc.value.detail.lower()
        assert "starter" in exc.value.detail

    def test_unknown_plan_string_is_never_treated_as_a_high_tier(self, session):
        user = _user(session, plan="corporate-gold")
        with pytest.raises(HTTPException) as exc:
            require_plan("starter")(user)
        assert exc.value.status_code == 403

    def test_gated_endpoint_denies_starter_and_allows_professional(self, client, session):
        starter = _user(session, plan="starter")
        pro = _user(session, plan="professional")

        denied = client.get("/billing/history", headers=_auth(starter))
        assert denied.status_code == 403
        assert "professional" in denied.json()["detail"].lower()

        allowed = client.get("/billing/history", headers=_auth(pro))
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["events"] == []

    def test_starter_keeps_full_access_to_the_ungated_surfaces(self, client, session):
        """The free plan must behave exactly as it does today."""
        starter = _user(session, plan="starter")
        for path in ("/billing/status", "/billing/usage"):
            r = client.get(path, headers=_auth(starter))
            assert r.status_code == 200, f"{path} -> {r.status_code}: {r.text}"
        status = client.get("/billing/status", headers=_auth(starter)).json()
        assert status["plan"]["id"] == "starter"


# --------------------------------------------------------------------------
# Checkout / portal — configured and unconfigured
# --------------------------------------------------------------------------

class TestCheckout:
    def test_checkout_is_503_when_stripe_is_unconfigured(self, client, session, monkeypatch):
        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        user = _user(session)
        r = client.post("/billing/checkout", json={"plan": "professional"}, headers=_auth(user))
        assert r.status_code == 503
        assert "billing not configured" in r.json()["detail"].lower()
        assert "STRIPE_SECRET_KEY" in r.json()["detail"]

    def test_portal_is_503_when_stripe_is_unconfigured(self, client, session, monkeypatch):
        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        user = _user(session)
        r = client.post("/billing/portal", headers=_auth(user))
        assert r.status_code == 503
        assert "billing not configured" in r.json()["detail"].lower()

    def test_checkout_is_503_when_the_plans_price_id_is_missing(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_dummy")
        monkeypatch.delenv("STRIPE_PRICE_PROFESSIONAL", raising=False)
        user = _user(session)
        r = client.post("/billing/checkout", json={"plan": "professional"}, headers=_auth(user))
        assert r.status_code == 503
        assert "STRIPE_PRICE_PROFESSIONAL" in r.json()["detail"]

    def test_checkout_returns_the_session_url_when_configured(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_dummy")
        monkeypatch.setenv("STRIPE_PRICE_PROFESSIONAL", "price_pro_test")
        monkeypatch.setattr(stripe, "api_key", None)

        captured = {}

        def fake_create(**kwargs):
            captured.update(kwargs)
            return _FakeSession()

        monkeypatch.setattr(stripe.checkout.Session, "create", fake_create)
        user = _user(session)
        r = client.post("/billing/checkout", json={"plan": "professional"}, headers=_auth(user))
        assert r.status_code == 200, r.text
        assert r.json() == {"url": _FakeSession.url, "plan": "professional"}
        assert captured["mode"] == "subscription"
        assert captured["line_items"] == [{"price": "price_pro_test", "quantity": 1}]
        assert captured["metadata"]["plan"] == "professional"
        assert captured["customer_email"] == user.email

    def test_free_and_unknown_plans_are_rejected_before_any_stripe_call(self, client, session):
        user = _user(session)
        for plan in ("starter", "does-not-exist"):
            r = client.post("/billing/checkout", json={"plan": plan}, headers=_auth(user))
            assert r.status_code == 400, f"{plan}: {r.text}"

    def test_cannot_buy_a_plan_at_or_below_the_current_tier(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_dummy")
        monkeypatch.setenv("STRIPE_PRICE_PROFESSIONAL", "price_pro_test")
        user = _user(session, plan="professional")
        r = client.post("/billing/checkout", json={"plan": "professional"}, headers=_auth(user))
        assert r.status_code == 400
        assert "already" in r.json()["detail"].lower()


# --------------------------------------------------------------------------
# Webhook
# --------------------------------------------------------------------------

class TestWebhook:
    SECRET = "whsec_test_secret"

    def test_webhook_is_503_when_the_webhook_secret_is_unset(self, client, monkeypatch):
        monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
        r = client.post("/billing/webhook", content=b"{}", headers={
            "Content-Type": "application/json", "stripe-signature": "t=1,v1=bad",
        })
        assert r.status_code == 503
        assert "STRIPE_WEBHOOK_SECRET" in r.json()["detail"]

    def test_signature_failure_is_rejected(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session)
        payload = json.dumps({
            "id": "evt_bad_sig", "type": "checkout.session.completed",
            "data": {"object": {"metadata": {"user_id": str(user.id), "plan": "professional"}}},
        }).encode()
        # A well-formed header whose MAC does not match the body.
        forged = f"t={int(time.time())},v1={'0' * 64}"
        r = client.post("/billing/webhook", content=payload, headers={
            "Content-Type": "application/json", "stripe-signature": forged,
        })
        assert r.status_code == 400
        assert "signature" in r.json()["detail"].lower()
        # The forged event changed nothing.
        session.refresh(user)
        assert user.plan == "starter"

    def test_tampered_payload_under_a_valid_prefix_is_rejected(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session)
        original = json.dumps({
            "id": "evt_tamper", "type": "checkout.session.completed",
            "data": {"object": {"metadata": {"user_id": str(user.id), "plan": "starter"}}},
        }).encode()
        signature = _sign(original, self.SECRET)
        tampered = original.replace(b'"starter"', b'"professional"')
        r = client.post("/billing/webhook", content=tampered, headers={
            "Content-Type": "application/json", "stripe-signature": signature,
        })
        assert r.status_code == 400
        session.refresh(user)
        assert user.plan == "starter"

    def test_checkout_completed_sets_the_plan_and_customer(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session)
        event = {
            "id": "evt_checkout_done", "object": "event",
            "type": "checkout.session.completed",
            "data": {"object": {
                "object": "checkout.session",
                "status": "complete",
                "customer": "cus_test_1",
                "subscription": "sub_test_1",
                "client_reference_id": str(user.id),
                "metadata": {"user_id": str(user.id), "plan": "professional"},
                "customer_details": {"email": user.email},
            }},
        }
        r = _post_webhook(client, event, self.SECRET)
        assert r.status_code == 200, r.text
        assert r.json()["received"] is True

        session.refresh(user)
        assert user.plan == "professional"
        assert user.stripe_customer_id == "cus_test_1"
        assert user.subscription_id == "sub_test_1"
        assert user.subscription_status == "active"

        row = session.query(BillingEvent).filter(
            BillingEvent.stripe_event_id == "evt_checkout_done"
        ).one()
        assert row.plan == "professional"
        assert row.user_id == user.id

    def test_replayed_event_is_idempotent(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session)
        event = {
            "id": "evt_replay", "object": "event",
            "type": "checkout.session.completed",
            "data": {"object": {
                "status": "complete", "customer": "cus_replay",
                "metadata": {"user_id": str(user.id), "plan": "professional"},
            }},
        }
        first = _post_webhook(client, event, self.SECRET)
        second = _post_webhook(client, event, self.SECRET)
        assert first.status_code == 200 and second.status_code == 200
        assert second.json()["result"] == "already applied"
        count = session.query(BillingEvent).filter(
            BillingEvent.stripe_event_id == "evt_replay"
        ).count()
        assert count == 1

    def test_subscription_updated_moves_plan_by_price_id(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        monkeypatch.setenv("STRIPE_PRICE_PROFESSIONAL", "price_pro_live")
        user = _user(session)
        user.stripe_customer_id = "cus_sub_1"
        session.commit()

        event = {
            "id": "evt_sub_updated", "object": "event",
            "type": "customer.subscription.updated",
            "data": {"object": {
                "object": "subscription",
                "status": "active",
                "customer": "cus_sub_1",
                "metadata": {"user_id": str(user.id)},
                "items": {"data": [{"price": {"id": "price_pro_live"}}]},
            }},
        }
        r = _post_webhook(client, event, self.SECRET)
        assert r.status_code == 200, r.text
        session.refresh(user)
        assert user.plan == "professional"
        assert user.subscription_status == "active"

    def test_subscription_deleted_falls_back_to_starter(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session, plan="professional")
        user.stripe_customer_id = "cus_gone"
        session.commit()

        event = {
            "id": "evt_sub_deleted", "object": "event",
            "type": "customer.subscription.deleted",
            "data": {"object": {
                "object": "subscription",
                "status": "canceled",
                "customer": "cus_gone",
                "items": {"data": [{"price": {"id": "price_pro_live"}}]},
            }},
        }
        r = _post_webhook(client, event, self.SECRET)
        assert r.status_code == 200, r.text
        session.refresh(user)
        assert user.plan == "starter"
        assert user.subscription_status == "canceled"

    def test_event_for_an_unknown_customer_is_acknowledged_but_changes_nothing(
        self, client, session, monkeypatch
    ):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session)
        event = {
            "id": "evt_orphan", "object": "event",
            "type": "checkout.session.completed",
            "data": {"object": {
                "status": "complete", "customer": "cus_nobody",
                "metadata": {"plan": "enterprise"},
            }},
        }
        r = _post_webhook(client, event, self.SECRET)
        assert r.status_code == 200
        assert r.json()["result"] == "no matching user"
        session.refresh(user)
        assert user.plan == "starter"

    def test_unhandled_event_type_is_acked_without_a_plan_change(
        self, client, session, monkeypatch
    ):
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", self.SECRET)
        user = _user(session, plan="professional")
        event = {"id": "evt_invoice", "object": "event",
                 "type": "invoice.paid", "data": {"object": {}}}
        r = _post_webhook(client, event, self.SECRET)
        assert r.status_code == 200
        session.refresh(user)
        assert user.plan == "professional"


# --------------------------------------------------------------------------
# Status / usage (demo-safe reads)
# --------------------------------------------------------------------------

class TestStatusAndUsage:
    def test_status_reports_plan_and_unconfigured_checkout(self, client, session, monkeypatch):
        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        user = _user(session)
        body = client.get("/billing/status", headers=_auth(user)).json()
        assert body["plan"]["id"] == "starter"
        assert body["checkout_enabled"] is False
        assert body["has_customer"] is False
        assert body["subscription_status"] is None

    def test_status_reports_checkout_enabled_when_prices_are_set(self, client, session, monkeypatch):
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_dummy")
        monkeypatch.setenv("STRIPE_PRICE_ENTERPRISE", "price_ent_test")
        user = _user(session)
        body = client.get("/billing/status", headers=_auth(user)).json()
        assert body["checkout_enabled"] is True

    def test_usage_counts_only_this_month_and_reports_the_cap(self, client, session):
        user = _user(session)
        body = client.get("/billing/usage", headers=_auth(user)).json()
        assert body["plan"] == "starter"
        assert body["scans_per_month"] == 5
        assert body["scans_used"] >= 0
        assert body["remaining"] == max(5 - body["scans_used"], 0)

    def test_endpoints_require_authentication(self):
        saved = app.dependency_overrides.pop(get_current_user, None)
        try:
            with TestClient(app) as anon:
                for path in ("/billing/status", "/billing/usage", "/billing/history"):
                    r = anon.get(path)
                    assert r.status_code in (401, 403), f"{path} -> {r.status_code}"
                r = anon.post("/billing/checkout", json={"plan": "professional"})
                assert r.status_code in (401, 403)
                r = anon.post("/billing/portal")
                assert r.status_code in (401, 403)
        finally:
            if saved is not None:
                app.dependency_overrides[get_current_user] = saved
