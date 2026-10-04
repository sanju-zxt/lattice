"""Lattice Crypto Agility Layer — central algorithm policy store.

The core idea: organizations flip algorithms from one control plane instead
of chasing every SDK. This module tracks per-app crypto policies, the current
algorithm, and the estimated migration benefit of PQC adoption.
"""
from datetime import datetime

# FIPS 203/204/205 approved suites with quant-safe strength
APPROVED_SUITES = {
    "X25519MLKEM768": {"kex": "ML-KEM-768", "sign": "ML-DSA-65", "level": "quantum-safe"},
    "MLKEM768_MLDSA87": {"kex": "ML-KEM-768", "sign": "ML-DSA-87", "level": "quantum-safe"},
    "HYBRID_ECDHE_P256_MLKEM768": {"kex": "ECDHE-P256 + ML-KEM-768", "sign": "ML-DSA-65", "level": "hybrid"},
    "HYBRID_ECDSA_P256_MLDSA65": {"kex": "ML-KEM-768", "sign": "ECDSA-P256 + ML-DSA-65", "level": "hybrid"},
}


class CryptoAgilityLayer:
    def __init__(self):
        self._apps: dict[str, dict] = {}

    def register_app(self, app_name: str) -> dict:
        if app_name in self._apps:
            return self._apps[app_name]
        app = {
            "app_id": self._slug(app_name),
            "name": app_name,
            "current_algorithm": "X25519MLKEM768",
            "algorithm_family": APPROVED_SUITES["X25519MLKEM768"],
            "migration_stage": "analysing",
            "registered_at": datetime.utcnow().isoformat(),
            "benefit_estimate": None,
        }
        self._apps[app_name] = app
        return app

    def _slug(self, name: str) -> str:
        return "".join(c.lower() for c in name if c.isalnum() or c in "._-")[:32] or "app"

    def get_current_algorithm(self, app_name: str) -> dict:
        if app_name not in self._apps:
            raise ValueError("App is not registered")
        app = self._apps[app_name]
        return {
            "app_id": app["app_id"],
            "current_algorithm": app["current_algorithm"],
            "algorithm_family": app["algorithm_family"],
        }

    def update_algorithm(self, app_name: str, new_algorithm: str) -> dict:
        if app_name not in self._apps:
            raise ValueError("App is not registered")
        if new_algorithm not in APPROVED_SUITES:
            raise ValueError(
                f"Algorithm '{new_algorithm}' is not in the approved suite. "
                f"Choose from: {', '.join(APPROVED_SUITES)}"
            )
        app = self._apps[app_name]
        app["old_algorithm"] = app["current_algorithm"]
        app["current_algorithm"] = new_algorithm
        app["algorithm_family"] = APPROVED_SUITES[new_algorithm]
        app["updated_at"] = datetime.utcnow().isoformat()
        return self._public(app)

    def get_migration_benefit(self, app_name: str) -> dict:
        if app_name not in self._apps:
            raise ValueError("App is not registered")
        app = self._apps[app_name]
        alg = app["current_algorithm"]
        lvl = APPROVED_SUITES[alg]["level"]
        # rough benefit model: quantum-safe clears the break window entirely
        benefit = {
            "quantum-safe": {"breach_risk_reduction_pct": 100, "break_year": "never"},
            "hybrid": {"breach_risk_reduction_pct": 80, "break_year": "2030+"},
        }.get(lvl, {"breach_risk_reduction_pct": 0, "break_year": "unknown"})
        app["benefit_estimate"] = benefit
        return {"app_id": app["app_id"], "algorithm": alg, **benefit}

    def list_apps(self) -> list[dict]:
        return [self._public(app) for app in self._apps.values()]

    def _public(self, app: dict) -> dict:
        return {k: v for k, v in app.items()}


# module-level singleton
agility_layer = CryptoAgilityLayer()