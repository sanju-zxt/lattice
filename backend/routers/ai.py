"""Lightweight AI assistant (Gemini) grounded on scan context."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Finding, Scan, User
from routers.auth import get_current_user
from engines.crypto_classifier import enrich_findings

router = APIRouter(prefix="/ai", tags=["ai"])


class ChatRequest(BaseModel):
    scan_id: Optional[str] = None
    message: str
    history: Optional[List[Dict[str, str]]] = None  # [{role, content}] optional


# Only this model is allowed (per request). Do not use any other model.
GEMINI_MODEL = "gemini-3.5-flash"


@router.post("/chat")
def chat(
    body: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="AI not configured: set GEMINI_API_KEY (or GOOGLE_API_KEY) on the server.",
        )

    context_parts: List[str] = []
    if body.scan_id:
        scan = db.query(Scan).filter(Scan.id == body.scan_id).first()
        if not scan or str(scan.user_id) != str(user.id):
            raise HTTPException(status_code=404, detail="Scan not found")
        findings = db.query(Finding).filter(Finding.scan_id == scan.id).all()
        base_findings = [
            {
                "algorithm": f.algorithm,
                "asset_type": f.asset_type,
                "location": f.location,
                "risk_level": f.risk_level,
                "quantum_vulnerable": f.quantum_vulnerable,
                "recommended_fix": f.recommended_fix,
                "details": f.details,
            }
            for f in findings
        ]
        enriched = enrich_findings(base_findings)
        context_parts.append(
            f"Scan context (ground truth from database, do not invent findings):\n"
            f"Domain: {scan.domain}, status: {scan.status}, risk_score: {scan.risk_score}.\n"
            f"Findings JSON (enriched): {json.dumps(enriched[:80], default=str)}"
        )
    else:
        context_parts.append(
            "No scan selected. Answer general post-quantum cryptography questions. "
            "Do not claim you analyzed a specific scan."
        )

    system = (
        "You are Lattice AI, a concise assistant for post-quantum cryptography readiness. "
        "Use only the provided scan context when a scan is given; if something is not in context, say so. "
        "Give actionable recommendations (NIST ML-KEM/ML-DSA/SLH-DSA, hybrids, timelines). "
        "Be clear about uncertainty."
    )
    user_msg = body.message.strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="message required")

    prompt = system + "\n\n" + "\n\n".join(context_parts) + f"\n\nUser question: {user_msg}"

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1024},
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, json=payload)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Gemini request failed: {e!s}")

    if r.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Gemini error {r.status_code}: {r.text[:500]}")

    data = r.json()
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        text = "No response text from model."
    return {"reply": text}
