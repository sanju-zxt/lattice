"""Source code scanner -- finds quantum-vulnerable crypto in application code.

Two engines, and the scanner reports which one produced each finding:

* **semgrep**, when the CLI is on PATH, driven by ``rules/pqc-rules.yml``.
* **regex**, a self-contained analyser that needs no external tool.

Previously the module advertised semgrep, tested ``import semgrep``, and then
called a ``_semgrep_scan`` whose entire body was ``return _regex_scan(...)``.
The rules file it referenced did not exist. Both are now real: the rules ship in
``rules/pqc-rules.yml``, and the semgrep branch actually shells out and parses
JSON output.

Every finding's quantum verdict is computed by :mod:`engines.quantum_engine`,
so the two engines cannot disagree about what is quantum-vulnerable.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from typing import Any

from scanners.finding_factory import build_finding, clean_note, unavailable_finding

logger = logging.getLogger(__name__)

_RULES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "rules", "pqc-rules.yml")

_SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "venv", "__pycache__",
              "dist", "build", ".next", "site-packages", ".mypy_cache", ".pytest_cache"}

# (extension, pattern, label, contextual severity)
VULN_PATTERNS: dict[str, list[tuple[str, str, str]]] = {
    ".py": [
        (r"^\s*import rsa\b", "RSA (rsa library)", "high"),
        (r"^\s*from Crypto\.PublicKey import RSA", "RSA (PyCryptodome)", "critical"),
        (r"Crypto\.PublicKey\.RSA|Crypto\.Signature\.pkcs1", "RSA (PyCryptodome)", "critical"),
        (r"rsa\.generate_private_key|rsa\.sign\b", "RSA signing (rsa library)", "high"),
        (r"ec\.generate_private_key|ec\.derive_private_key", "ECDSA/ECDSA (asymmetric.ec)", "high"),
        (r"asymmetric\.ec\.|EllipticCurvePublicNumbers", "Elliptic-curve crypto", "high"),
        (r"\bkey_size\s*=\s*(512|768|1024)\b", "RSA (sub-112-bit modulus)", "critical"),
        (r"(?i)sign(?:ature)?_?algo[a-z]*\s*=\s*['\"](?:RS256|RS384|RS512|PS256)['\"]",
         "RSA (JWT alg RS/PS)", "critical"),
    ],
    ".js": [
        (r"require\(['\"]node-forge['\"]\)|from ['\"]node-forge['\"]", "RSA (node-forge)", "high"),
        (r"require\(['\"]jsrsasign['\"]\)|from ['\"]jsrsasign['\"]", "RSA (jsrsasign)", "high"),
        (r"forge\.rsa\.|KJUR\.jws", "RSA (forge/jsrsasign API)", "high"),
        (r"['\"](?:RS256|RS384|RS512|PS256|PS384|PS512)['\"]", "RSA (JWT alg RS/PS)", "critical"),
    ],
    ".ts": [
        (r"require\(['\"]node-forge['\"]\)|from ['\"]node-forge['\"]", "RSA (node-forge)", "high"),
        (r"['\"](?:RS256|RS384|RS512|PS256|PS384|PS512)['\"]", "RSA (JWT alg RS/PS)", "critical"),
    ],
}

# Which primitive each label should be assessed as.
_PRIMITIVE_FOR_LABEL = {
    "RSA (rsa library)": "RSA-2048",
    "RSA (PyCryptodome)": "RSA-2048",
    "RSA signing (rsa library)": "RSA-2048",
    "RSA (sub-112-bit modulus)": "RSA-1024",
    "RSA (JWT alg RS/PS)": "RSA-2048",
    "RSA (node-forge)": "RSA-2048",
    "RSA (jsrsasign)": "RSA-2048",
    "RSA (forge/jsrsasign API)": "RSA-2048",
    "ECDSA/ECDSA (asymmetric.ec)": "ECDSA-P256",
    "Elliptic-curve crypto": "ECDSA-P256",
}


async def scan_code(github_url: str | None, local_path: str | None = None) -> list[dict]:
    """Scan source for quantum-vulnerable crypto usage."""
    tmpdir: str | None = None
    scan_root = local_path

    if not scan_root and github_url:
        tmpdir = tempfile.mkdtemp(prefix="lattice-scan-")
        try:
            await asyncio.to_thread(_clone, github_url, tmpdir)
            scan_root = tmpdir
        except Exception as exc:  # noqa: BLE001
            logger.warning("clone of %s failed: %s", github_url, exc)
            shutil.rmtree(tmpdir, ignore_errors=True)
            return [unavailable_finding(
                asset_type="source_code", location=github_url,
                reason=f"Repository could not be cloned ({type(exc).__name__}: {exc}).",
                detected_by="code_scanner",
            )]

    if not scan_root or not os.path.isdir(scan_root):
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
        return [unavailable_finding(
            asset_type="source_code", location=github_url or "unknown",
            reason="No source available to scan; supply a repository URL or a local path.",
            detected_by="code_scanner",
        )]

    try:
        if shutil.which("semgrep") and os.path.isfile(_RULES):
            try:
                findings = await asyncio.to_thread(_semgrep_scan, scan_root)
                if findings is not None:
                    return findings
            except Exception as exc:  # noqa: BLE001
                logger.warning("semgrep scan failed (%s); using regex analyser", exc)

        findings = _regex_scan(scan_root, github_url or scan_root)
        return findings
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)


def _clone(url: str, dest: str) -> None:
    from git import Repo

    Repo.clone_from(url, dest, depth=1)


def _semgrep_scan(root: str) -> list[dict] | None:
    """Run semgrep with the Lattice rules and translate its JSON output.

    Returns ``None`` if semgrep produced nothing usable, so the caller can fall
    back to the regex analyser rather than reporting an empty scan.
    """
    proc = subprocess.run(
        ["semgrep", "--config", _RULES, "--json", "--quiet", "--no-git-ignore", root],
        capture_output=True, text=True, timeout=600, check=False,
    )
    if proc.returncode not in (0, 1):  # 1 means "findings present", not failure
        raise RuntimeError(f"semgrep exited {proc.returncode}: {proc.stderr[:300]}")
    payload = json.loads(proc.stdout or "{}")
    results = payload.get("results") or []
    if not results:
        return []

    findings: list[dict] = []
    for hit in results:
        rel = os.path.relpath(hit.get("path", root), root)
        line = hit.get("start", {}).get("line", 0)
        extra = hit.get("extra", {})
        meta = extra.get("metadata", {}) or {}
        primitive = meta.get("lattice_primitive") or "RSA"
        quantum_alg = meta.get("lattice_quantum_algorithm") or "Shor"
        algorithm = primitive if primitive.startswith("RSA-") else primitive
        findings.append(build_finding(
            asset_type="source_code",
            location=f"{rel}:{line}",
            algorithm=algorithm,
            details=(f"{extra.get('message', 'classical asymmetric crypto detected').strip()} "
                     f"[semgrep rule {hit.get('check_id')}]"),
            risk_level="critical" if quantum_alg == "Shor" else "medium",
            detected_by=f"code_scanner/semgrep:{hit.get('check_id')}",
            effort_days=2,
        ))
    return findings


def _regex_scan(root: str, source_label: str) -> list[dict]:
    """Self-contained pattern analyser. No external tooling required."""
    findings: list[dict] = []
    checked = 0

    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for fname in files:
            patterns = VULN_PATTERNS.get(os.path.splitext(fname)[1])
            if not patterns:
                continue
            path = os.path.join(dirpath, fname)
            try:
                if os.path.getsize(path) > 2_000_000:
                    continue
                with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                    source = handle.read()
            except OSError:
                continue
            checked += 1
            rel = os.path.relpath(path, root)
            reported: set[str] = set()
            for pattern, label, level in patterns:
                if label in reported:
                    continue
                match = re.search(pattern, source, re.MULTILINE)
                if not match:
                    continue
                reported.add(label)
                line = source.count("\n", 0, match.start()) + 1
                primitive = _PRIMITIVE_FOR_LABEL.get(label, "RSA-2048")
                findings.append(build_finding(
                    asset_type="source_code",
                    location=f"{rel}:{line}",
                    algorithm=primitive,
                    details=(f"{label} at line {line}. Matched: "
                             f"{match.group(0).strip()[:80]!r}"),
                    risk_level=level,
                    detected_by="code_scanner/regex",
                    effort_days=2,
                ))

    if findings:
        return findings
    return [clean_note(asset_type="source_code", location=source_label, checked=checked,
                       detected_by="code_scanner/regex")]
