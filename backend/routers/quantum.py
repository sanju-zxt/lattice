"""Quantum analysis endpoints.

These expose the quantum engine directly so the circuits, the measurements and
the post-quantum verdicts can be inspected rather than taken on trust. They are
also what the demo video records against.

Nothing here fabricates: ``/quantum/circuits`` executes real circuits on the
Qiskit Aer simulator and returns what it measured, and ``/health``'s companion
``/quantum/backend`` reports which post-quantum primitives are genuinely loaded.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from engines import quantum_engine as qe
from utils import crypto

router = APIRouter(prefix="/quantum", tags=["quantum"])
logger = logging.getLogger(__name__)


class AssessRequest(BaseModel):
    algorithm: str = Field(..., examples=["ECDHE-RSA-AES128-GCM-SHA256", "AES-128-GCM"])
    include_circuit_evidence: bool = Field(
        False,
        description="Attach live Grover calibration. Executes circuits, so it is slower.",
    )


class AssessManyRequest(BaseModel):
    algorithms: list[str] = Field(..., min_length=1, max_length=100)


class FactorRequest(BaseModel):
    number: int = Field(..., ge=4, le=10_000,
                        description="Small modulus only. Truth-table modular "
                                    "exponentiation makes this a mechanism demo, "
                                    "not a cryptanalysis tool.")
    shots: int = Field(4096, ge=256, le=65536)


@router.get("/backend")
def backend():
    """Which post-quantum primitives are actually loaded right now.

    This exists because the previous build advertised ML-DSA-65 while an HMAC
    fallback did the work. The backend name is reported from the module that
    performs the operations, not from configuration.
    """
    return {
        **crypto.backend_info(),
        "simulator": "qiskit-aer",
        "quantum_engine": "lattice.engines.quantum_engine",
        "algorithms_under_test": ["Shor (period finding)", "Grover (amplitude amplification)"],
    }


@router.post("/assess")
def assess(req: AssessRequest):
    """Post-quantum verdict for a single algorithm string."""
    result = qe.assess(req.algorithm, use_quantum_circuit_evidence=req.include_circuit_evidence)
    return result.to_dict()


@router.post("/assess/batch")
def assess_batch(req: AssessManyRequest):
    """Post-quantum verdicts for a list of algorithm strings."""
    return {alg: qe.assess(alg).to_dict() for alg in dict.fromkeys(req.algorithms)}


@router.get("/circuits")
def circuits(shots: int = 2048):
    """Execute Grover and Shor circuits and return what they measured.

    Slow by design -- it runs real simulations. This is the endpoint the demo
    records.
    """
    try:
        return qe.run_circuit_report(shots=shots)
    except Exception as exc:  # noqa: BLE001
        logger.exception("circuit report failed")
        raise HTTPException(status_code=500, detail=f"Circuit execution failed: {exc}") from exc


@router.get("/grover")
def grover(shots: int = 2048):
    """Grover scaling calibration only (cached after the first call)."""
    return qe.calibrate_grover(shots=shots)


@router.post("/shor/factor")
def shor_factor(req: FactorRequest):
    """Factor a small modulus by running Shor's period-finding circuit."""
    if req.number % 2 == 0:
        return {
            "number": req.number,
            "factored": True,
            "factors": [2, req.number // 2],
            "method": "even number short-circuit",
            "circuit_executed": False,
        }
    try:
        return qe.shor_factor(req.number, shots=req.shots)
    except Exception as exc:  # noqa: BLE001
        logger.exception("shor_factor failed for %s", req.number)
        raise HTTPException(status_code=500, detail=f"Shor execution failed: {exc}") from exc


@router.get("/threshold")
def threshold():
    """The policy thresholds the engine scores against."""
    return {
        "post_quantum_target_bits": qe.NIST_PQ_TARGET_BITS,
        "absolute_floor_bits": qe.NIST_PQ_FLOOR_BITS,
        "asymmetric_effective_bits": 0,
        "sources": [
            "NIST SP 800-57 Part 1 Rev. 5 (symmetric strength, quantum-adjusted)",
            "NIST IR 8547 (PQC security categories)",
            "FIPS 203 (ML-KEM), FIPS 204 (ML-DSA)",
        ],
    }
