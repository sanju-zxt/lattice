"""Subscription billing — plan catalog, Stripe Checkout, portal, webhooks.

Design rules for this router:

* **Demo-safe.** Every Stripe-backed route checks its env vars at call time and
  returns ``503 Billing not configured`` when they are missing, so the app runs
  end-to-end with no Stripe account at all (that is how the test suite and the
  Q-Hack demo run).
* **No stripe.js.** Checkout is created server-side; the frontend only follows
  the returned URL. The backend needs ``stripe`` (Python), nothing else.
* **Webhook is the source of truth for plan changes.** Checkout only redirects;
  ``user.plan`` changes when a signed Stripe event says so, or not at all.
* **Honest copy.** Plan features come from ``security/plans.py`` and describe
  what the product does today — see README.md.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import BillingEvent, Scan, User
from routers.auth import get_current_user
from security.plans import (
    DEFAULT_PLAN, PLANS, catalog, get_plan, plan_rank, require_plan,
)

try:  # pragma: no cover - exercised by the 503 paths when the dep is absent
    import stripe
except ImportError:  # pragma: no cover
    stripe = None

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger(__name__)

# Env var names only — values live in backend/.env and are never read here
# beyond os.getenv at call time.
ENV_SECRET = "STRIPE_SECRET_KEY"
ENV_WEBHOOK_SECRET = "STRIPE_WEBHOOK_SECRET"
ENV_APP_URL = "LATTICE_APP_URL"  # where Checkout returns the browser

_BILLING_NOT_CONFIGURED = "Billing not configured"

# Subscription statuses that mean "paid and in good standing".
_ACTIVE_STATUSES = {"active", "trialing"}
# Statuses that mean the subscription is finished; the account falls back to
# the free tier. "past_due" deliberately keeps access (dunning window).
_ENDED_STATUSES = {"canceled", "incomplete_expired", "unpaid", "paused"}


class CheckoutRequest(BaseModel):
    plan: str


def _env(name: str) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else None


def _require_stripe() -> str:
    """Return the Stripe secret key or raise 503. Checked per call, never cached."""
    if stripe is None:
        raise HTTPException(
            status_code=503,
            detail=f"{_BILLING_NOT_CONFIGURED}: the 'stripe' package is not installed",
        )
    key = _env(ENV_SECRET)
    if not key:
        raise HTTPException(
            status_code=503,
            detail=f"{_BILLING_NOT_CONFIGURED}: set {ENV_SECRET} to enable checkout",
        )
    return key


def _require_webhook_secret() -> str:
    if stripe is None:
        raise HTTPException(
            status_code=503,
            detail=f"{_BILLING_NOT_CONFIGURED}: the 'stripe' package is not installed",
        )
    secret = _env(ENV_WEBHOOK_SECRET)
    if not secret:
        raise HTTPException(
            status_code=503,
            detail=f"{_BILLING_NOT_CONFIGURED}: set {ENV_WEBHOOK_SECRET} to accept events",
        )
    return secret


def _price_for(plan_id: str) -> str:
    plan = get_plan(plan_id)
    if plan is None or not plan.stripe_price_env:
        raise HTTPException(status_code=400, detail=f"Plan '{plan_id}' is not purchasable")
    price = _env(plan.stripe_price_env)
    if not price:
        raise HTTPException(
            status_code=503,
            detail=f"{_BILLING_NOT_CONFIGURED}: set {plan.stripe_price_env} for the {plan.name} plan",
        )
    return price


def _app_url() -> str:
    return (_env(ENV_APP_URL) or "http://localhost:3000").rstrip("/")


def _billing_enabled() -> bool:
    """Whether checkout could succeed right now (used by GET /billing/status)."""
    if stripe is None:
        return False
    if not _env(ENV_SECRET):
        return False
    return bool(_env("STRIPE_PRICE_PROFESSIONAL") or _env("STRIPE_PRICE_ENTERPRISE"))


def _plan_for_price(price_id: str | None) -> str | None:
    """Map a Stripe Price id back to a plan id via the env catalog."""
    if not price_id:
        return None
    for plan in PLANS.values():
        if plan.stripe_price_env and _env(plan.stripe_price_env) == price_id:
            return plan.id
    return None


def _find_user(db: Session, *, customer_id: str | None, email: str | None,
               user_id: str | None) -> User | None:
    """Map a Stripe object to a local account, most specific key first."""
    if customer_id:
        user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
        if user:
            return user
    if user_id:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            return user
    if email:
        return db.query(User).filter(User.email == email.lower().strip()).first()
    return None


def _record_event(db: Session, user: User | None, event_id: str | None,
                  event_type: str, plan: str | None, payload: dict) -> bool:
    """Append the audit row. Returns False if this event was already applied.

    Stripe redelivers events until it gets a 2xx, so idempotency matters: the
    unique-ish ``stripe_event_id`` lookup makes replay a no-op instead of a
    duplicate history entry.
    """
    if event_id:
        seen = db.query(BillingEvent).filter(BillingEvent.stripe_event_id == event_id).first()
        if seen:
            return False
    db.add(BillingEvent(
        user_id=user.id if user else None,
        stripe_event_id=event_id,
        event_type=event_type,
        plan=plan,
        payload=payload,
    ))
    return True


def _subscription_price_id(subscription) -> str | None:
    try:
        items = subscription.get("items", {}) if isinstance(subscription, dict) else None
        if items is None:
            items = subscription.items
        data = items.get("data") if isinstance(items, dict) else items.data
        if not data:
            return None
        first = data[0]
        price = first.get("price") if isinstance(first, dict) else first.price
        return price.get("id") if isinstance(price, dict) else price.id
    except Exception:  # noqa: BLE001 - a malformed event must not 500 the hook
        return None


# --------------------------------------------------------------------------
# Public catalog
# --------------------------------------------------------------------------

@router.get("/plans")
def list_plans():
    """Plan catalog. Public: pricing is read before anyone signs in."""
    return {
        "plans": catalog(),
        "currency": "usd",
        "interval": "month",
        "checkout_enabled": _billing_enabled(),
    }


# --------------------------------------------------------------------------
# Authenticated account state
# --------------------------------------------------------------------------

@router.get("/status")
def billing_status(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Everything the billing page needs in one call.

    ``checkout_enabled`` is false when Stripe is unconfigured so the frontend
    can show "billing coming online" instead of waiting for a 503.
    """
    plan = get_plan(user.plan) or get_plan(DEFAULT_PLAN)
    return {
        "plan": plan.to_public_dict(),
        "subscription_status": user.subscription_status,
        "has_customer": bool(user.stripe_customer_id),
        "checkout_enabled": _billing_enabled(),
    }


@router.get("/usage")
def billing_usage(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Scans used this calendar month against the plan's declared limit."""
    plan = get_plan(user.plan) or get_plan(DEFAULT_PLAN)
    now = datetime.now(timezone.utc)
    month_start = datetime(now.year, now.month, 1)
    used = (
        db.query(Scan)
        .filter(Scan.user_id == user.id, Scan.started_at >= month_start)
        .count()
    )
    return {
        "plan": plan.id,
        "scans_used": used,
        "scans_per_month": plan.scans_per_month,
        "remaining": max(plan.scans_per_month - used, 0),
    }


@router.get("/history")
def billing_history(
    db: Session = Depends(get_db),
    user: User = Depends(require_plan("professional")),
):
    """Billing audit trail (plan changes, subscription events).

    Gated to Professional and above — a brand-new endpoint on a brand-new
    router, so nothing that exists today (all starter) is affected.
    """
    rows = (
        db.query(BillingEvent)
        .filter(BillingEvent.user_id == user.id)
        .order_by(BillingEvent.created_at.desc())
        .limit(200)
        .all()
    )
    return {
        "plan": user.plan,
        "events": [
            {
                "event_type": e.event_type,
                "plan": e.plan,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in rows
        ],
        "count": len(rows),
    }


@router.get("/history/export")
def billing_history_csv(
    db: Session = Depends(get_db),
    user: User = Depends(require_plan("professional")),
):
    """Billing history as CSV (the export line item on the Professional plan)."""
    rows = (
        db.query(BillingEvent)
        .filter(BillingEvent.user_id == user.id)
        .order_by(BillingEvent.created_at.desc())
        .limit(1000)
        .all()
    )
    lines = ["created_at,event_type,plan"]
    for e in rows:
        created = e.created_at.isoformat() if e.created_at else ""
        lines.append(f"{created},{e.event_type},{e.plan or ''}")
    return PlainTextResponse(
        "\n".join(lines) + "\n",
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="lattice-billing-history.csv"'},
    )


# --------------------------------------------------------------------------
# Stripe Checkout / portal (server-side only, no stripe.js)
# --------------------------------------------------------------------------

@router.post("/checkout")
def create_checkout(
    req: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a Stripe Checkout Session for a paid plan; returns its URL."""
    plan = get_plan(req.plan)
    if plan is None:
        raise HTTPException(status_code=400, detail=f"Unknown plan '{req.plan}'")
    if not plan.stripe_price_env:
        raise HTTPException(status_code=400, detail="Starter is free — no checkout needed")
    if plan_rank(user.plan) >= plan.tier:
        raise HTTPException(status_code=400, detail=f"Already on the {plan.name} plan")

    key = _require_stripe()
    price = _price_for(plan.id)  # raises 503 if this plan's price id is unset
    stripe.api_key = key

    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[{"price": price, "quantity": 1}],
        customer_email=user.email,
        client_reference_id=str(user.id),
        metadata={"user_id": str(user.id), "plan": plan.id},
        subscription_data={"metadata": {"user_id": str(user.id), "plan": plan.id}},
        success_url=f"{_app_url()}/billing?checkout=success",
        cancel_url=f"{_app_url()}/billing?checkout=cancelled",
    )
    logger.info("Checkout session created for %s (%s)", user.email, plan.id)
    return {"url": session.url, "plan": plan.id}


@router.post("/portal")
def create_portal(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Stripe customer portal URL: card, cancellation, invoices."""
    _require_stripe()
    if not user.stripe_customer_id:
        raise HTTPException(
            status_code=400,
            detail="No billing customer yet — run checkout first",
        )
    stripe.api_key = _env(ENV_SECRET)
    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url=f"{_app_url()}/billing",
    )
    return {"url": session.url}


# --------------------------------------------------------------------------
# Webhook — signed, idempotent, plan-changing
# --------------------------------------------------------------------------

def _apply_event(db: Session, event: dict) -> str:
    """Apply one verified Stripe event to the local account. Returns a note."""
    event_type = event.get("type", "")
    event_id = event.get("id")
    obj = (event.get("data") or {}).get("object") or {}

    if event_type == "checkout.session.completed":
        user = _find_user(
            db,
            customer_id=obj.get("customer"),
            email=obj.get("customer_details", {}).get("email") or obj.get("customer_email"),
            user_id=(obj.get("metadata") or {}).get("user_id") or obj.get("client_reference_id"),
        )
        plan_id = (obj.get("metadata") or {}).get("plan") or DEFAULT_PLAN
        if user is None:
            return "no matching user"
        if not _record_event(db, user, event_id, event_type, plan_id, {"status": obj.get("status")}):
            return "already applied"
        user.plan = plan_id if get_plan(plan_id) else user.plan
        if obj.get("customer"):
            user.stripe_customer_id = obj["customer"]
        if obj.get("subscription"):
            user.subscription_id = obj["subscription"]
        user.subscription_status = "active" if obj.get("status") == "complete" else (obj.get("status") or "active")
        db.commit()
        return f"plan set to {user.plan}"

    if event_type in ("customer.subscription.updated", "customer.subscription.deleted"):
        user = _find_user(
            db,
            customer_id=obj.get("customer"),
            email=None,
            user_id=(obj.get("metadata") or {}).get("user_id"),
        )
        if user is None:
            return "no matching user"
        status = obj.get("status") or ("canceled" if event_type.endswith("deleted") else "")
        plan_id = _plan_for_price(_subscription_price_id(obj))
        if event_type == "customer.subscription.deleted" or status in _ENDED_STATUSES:
            new_plan = DEFAULT_PLAN
        elif status in _ACTIVE_STATUSES and plan_id:
            new_plan = plan_id
        else:
            # past_due / incomplete: keep access during dunning, just record it.
            new_plan = user.plan
        if not _record_event(db, user, event_id, event_type, new_plan, {"status": status}):
            return "already applied"
        user.plan = new_plan
        user.subscription_status = status or user.subscription_status
        db.commit()
        return f"plan={user.plan} status={status}"

    # Unhandled event types are acknowledged (200) so Stripe stops retrying,
    # but nothing is written: silence is not a plan change.
    _record_event(db, None, event_id, event_type, None, {})
    db.commit()
    return f"ignored {event_type}"


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Stripe webhook: verify signature, then apply the event."""
    secret = _require_webhook_secret()  # 503 when unset — demo-safe
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, signature, secret)
    except stripe.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid webhook payload")

    # stripe.Event is an object, not a mapping (stripe >= 6): flatten once.
    if isinstance(event, dict):
        event_dict = event
    elif hasattr(event, "to_dict"):
        event_dict = event.to_dict()
    else:  # pragma: no cover - defensive, older/newer stripe shapes
        event_dict = dict(event)
    note = _apply_event(db, event_dict)
    logger.info("Webhook %s: %s", event_dict.get("type"), note)
    return {"received": True, "result": note}
