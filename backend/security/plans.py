"""Plan catalog and plan-gating dependency.

One place defines what each Lattice plan costs, what it includes and what it
limits, so the API (``GET /billing/plans``), the frontend pricing page and the
``require_plan`` dependency all read the same numbers instead of drifting apart.

``starter`` is the plan every account is created on and it must keep behaving
exactly as it does today: nothing that currently exists is moved behind a paid
tier. Paid plans add volume and billing history on top of it.

Feature copy is deliberately limited to what the product actually does today
(see README.md): scanning, scoring with retained reasoning, CBOM/PDF output and
the six Layer products. Nothing here claims a capability the code cannot show.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, HTTPException

from database.models import User
from routers.auth import get_current_user


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    # Monthly price in USD. 0 for the free tier -- there is no trial clock on
    # starter, it simply is the free tier.
    price_monthly_usd: int
    tagline: str
    features: tuple[str, ...]
    # Usage limits. Declared here as the single source of truth; enforcement
    # lives on the surface that owns the resource (scans are owned by
    # routers/scan.py).
    scans_per_month: int
    # Env var holding the Stripe Price id for this plan (None for free tiers).
    stripe_price_env: str | None = None

    @property
    def tier(self) -> int:
        """Position in the ordering; higher tiers include lower ones."""
        return PLAN_ORDER.index(self.id)

    def to_public_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "price_monthly_usd": self.price_monthly_usd,
            "tagline": self.tagline,
            "features": list(self.features),
            "scans_per_month": self.scans_per_month,
            "tier": self.tier,
            "paid": self.price_monthly_usd > 0,
        }


# Ordering is the contract behind require_plan(): an id earlier in this tuple
# is a lower tier. Adding a plan means adding it here too.
PLAN_ORDER: tuple[str, ...] = ("starter", "professional", "enterprise")
DEFAULT_PLAN = "starter"

PLANS: dict[str, Plan] = {
    "starter": Plan(
        id="starter",
        name="Starter",
        price_monthly_usd=0,
        tagline="PQC readiness scanning for one team, free.",
        features=(
            "Scans for certificates, network, code and containers",
            "0–100 risk score with per-finding reasoning and provenance",
            "CycloneDX CBOM and PDF report per scan",
            "All six Layer products (SDK, KMS, Proxy, CA, Zero Trust, Agility)",
            "5 scans per month",
        ),
        scans_per_month=5,
    ),
    "professional": Plan(
        id="professional",
        name="Professional",
        price_monthly_usd=49,
        tagline="Continuous assessment across a growing estate.",
        features=(
            "Everything in Starter",
            "100 scans per month",
            "Billing history with the plan-change audit trail",
            "Billing record export (CSV)",
        ),
        scans_per_month=100,
        stripe_price_env="STRIPE_PRICE_PROFESSIONAL",
    ),
    "enterprise": Plan(
        id="enterprise",
        name="Enterprise",
        price_monthly_usd=199,
        tagline="Estate-wide scanning, self-managed where you need it.",
        features=(
            "Everything in Professional",
            "1,000 scans per month",
            "Self-managed deployment: backend, PostgreSQL and the nginx "
            "hybrid-TLS proxy config ship in the repository",
        ),
        scans_per_month=1000,
        stripe_price_env="STRIPE_PRICE_ENTERPRISE",
    ),
}


def get_plan(plan_id: str | None) -> Plan | None:
    if not plan_id:
        return None
    return PLANS.get(plan_id)


def plan_rank(plan_id: str | None) -> int:
    """Tier position, or -1 for an unknown/absent plan.

    Unknown ranks below every real plan, so a corrupt or missing plan string
    is never mistaken for a higher tier.
    """
    if plan_id in PLANS:
        return PLANS[plan_id].tier
    return -1


def catalog() -> list[dict]:
    """The public plan catalog, cheapest first."""
    return [PLANS[pid].to_public_dict() for pid in PLAN_ORDER]


def require_plan(minimum: str) -> Callable[..., User]:
    """FastAPI dependency factory: caller must be on ``minimum`` or higher.

    Usage on a route::

        @router.get("/history")
        def history(user: User = Depends(require_plan("professional"))): ...

    Returns the authenticated user on success so the route can use it directly;
    raises 403 with the caller's current plan when the tier is too low.
    """
    if minimum not in PLANS:
        # A typo in code, not a runtime condition -- fail at wiring time.
        raise ValueError(f"unknown plan tier: {minimum!r}")

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if plan_rank(user.plan) < plan_rank(minimum):
            required = PLANS[minimum].name
            raise HTTPException(
                status_code=403,
                detail=(
                    f"The {required} plan is required for this. "
                    f"Your plan is '{user.plan or 'unknown'}' — "
                    f"see /pricing to upgrade."
                ),
            )
        return user

    return _dependency
