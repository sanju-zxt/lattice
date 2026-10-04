"""Container scanner -- finds quantum-vulnerable crypto in Dockerfiles and manifests.

The previous implementation ignored its input entirely: ``scan_containers``
called ``_simulate(source)`` unconditionally and returned two hardcoded findings
citing a ``Dockerfile`` and ``requirements.txt`` that were never opened. A real
``scan_github_docker`` existed but nothing called it.

This version analyses files that are actually present:

* ``Dockerfile`` / ``*.Dockerfile`` -- ``FROM`` base images, unpinned tags, and
  explicit TLS cipher configuration.
* ``requirements.txt`` / ``pyproject.toml`` -- Python crypto dependencies below
  the version that changed the defaults.
* ``package.json`` -- JavaScript crypto libraries with no post-quantum support.
* ``go.mod`` -- classical crypto modules.

Findings about base images are marked ``inferred``: a base image does not itself
contain an RSA key, it ships a TLS stack whose *defaults* are RSA. The primitive
is deduced from the OpenSSL version the tag implies, and the finding says so.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any

from scanners.finding_factory import build_finding, clean_note, unavailable_finding
from utils.pqc_algorithms import VULNERABLE_LIBRARIES

logger = logging.getLogger(__name__)

# Base image -> (reason, quantum-relevant primitive that its TLS stack defaults to)
BASE_IMAGE_RISK: list[tuple[str, str, str]] = [
    (r"FROM\s+.*ubuntu[:\-]?20\.04", "Ubuntu 20.04 ships OpenSSL 1.1.1, whose TLS defaults are RSA-based", "RSA"),
    (r"FROM\s+.*(?:node)[:\-]?(?:12|14|16)\b", "End-of-life Node image; node-forge defaults to RSA and has no ML-DSA/ML-KEM support", "RSA"),
    (r"FROM\s+.*openjdk[:\-]?11\b", "JDK 11 crypto providers default to RSA/ECDSA (SunEC provider)", "RSA-2048"),
    (r"FROM\s+.*python[:\-]?3\.(?:[0-9]|1[01])[\.\-]?(?:slim|alpine)?\s*$", "CPython image predating the cryptography 41 defaults review", "RSA"),
    (r"FROM\s+.*debian[:\-]?(?:9|10|11)\b", "Debian base with OpenSSL 1.1.1 RSA-based TLS defaults", "RSA"),
]

_WEAK_CIPHER_DIRECTIVE = re.compile(
    r"(ssl_ciphers|ciphersuites|ssl_ecdh_curve|ciphers)\s*[=:]?\s*([^\n#]+)", re.IGNORECASE
)
_RSA_CIPHER = re.compile(r"(ECDHE-RSA|RSA|AES128-SHA|3DES|DES-CBC)", re.IGNORECASE)
_UNPINNED_FROM = re.compile(r"^\s*FROM\s+(\S+)(?:\s+AS\s+\S+)?\s*$", re.IGNORECASE | re.MULTILINE)

_MANIFESTS = ("requirements.txt", "pyproject.toml", "setup.py", "package.json", "go.mod")


async def scan_containers(source: str | None, local_path: str | None = None) -> list[dict]:
    """Scan a checkout for container-level crypto risk.

    ``local_path`` must point at a real directory. Without it there is nothing to
    read, so the honest result is a coverage gap, not an invented finding.
    """
    if not local_path or not os.path.isdir(local_path):
        return [unavailable_finding(
            asset_type="container",
            location=source or "unknown",
            reason=("No container context available. Lattice inspects Dockerfiles and "
                    "dependency manifests on disk; supply a repository checkout path."),
            detected_by="container_scanner",
        )]
    try:
        return await asyncio.to_thread(_scan_tree, local_path, source or local_path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("container scan failed for %s: %s", local_path, exc)
        return [unavailable_finding(
            asset_type="container", location=source or local_path,
            reason=f"Container scan failed ({type(exc).__name__}: {exc}).",
            detected_by="container_scanner",
        )]


def _scan_tree(root: str, source_label: str) -> list[dict]:
    findings: list[dict] = []
    checked = 0

    for dirpath, dirs, files in os.walk(root):
        # Skip vendored and build directories: they are not the customer's code.
        dirs[:] = [d for d in dirs if d not in {
            ".git", "node_modules", "vendor", ".venv", "venv", "__pycache__",
            "dist", "build", ".next", "site-packages",
        }]
        for fname in files:
            path = os.path.join(dirpath, fname)
            rel = os.path.relpath(path, root)
            if fname == "Dockerfile" or fname.endswith(".Dockerfile"):
                checked += 1
                findings.extend(_scan_dockerfile(path, rel, source_label))
            elif fname in _MANIFESTS:
                checked += 1
                findings.extend(_scan_manifest(path, rel, fname, source_label))

    if findings:
        return findings
    return [clean_note(asset_type="container", location=source_label, checked=checked,
                       detected_by="container_scanner")]


def _scan_dockerfile(path: str, rel: str, source_label: str) -> list[dict]:
    findings: list[dict] = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            content = handle.read()
    except OSError:
        return findings

    for pattern, reason, primitive in BASE_IMAGE_RISK:
        if re.search(pattern, content, re.IGNORECASE | re.MULTILINE):
            findings.append(build_finding(
                asset_type="container",
                location=f"{source_label}/{rel}",
                algorithm=primitive,
                details=f"{reason}. Inferred from the base image declared in this Dockerfile.",
                risk_level="medium",
                detected_by="container_scanner/dockerfile",
                inferred=True,
            ))
            break

    # Explicit TLS configuration naming a classical cipher is a direct observation.
    for match in _WEAK_CIPHER_DIRECTIVE.finditer(content):
        directive, value = match.group(1), match.group(2).strip()
        if _RSA_CIPHER.search(value):
            cipher = value.split()[0].strip('"\'')
            findings.append(build_finding(
                asset_type="container",
                location=f"{source_label}/{rel}",
                algorithm=cipher,
                details=(f"{directive} explicitly configures {value.strip()}, a classical "
                         f"cipher suite observed directly in this Dockerfile."),
                risk_level="critical",
                detected_by="container_scanner/dockerfile",
            ))

    for match in _UNPINNED_FROM.finditer(content):
        image = match.group(1)
        if image.endswith((":latest", ":stable")) or ":" not in image:
            findings.append(build_finding(
                asset_type="container",
                location=f"{source_label}/{rel}",
                algorithm="Unpinned base image tag",
                details=(f"FROM {image} is unpinned, so the TLS/crypto stack it delivers "
                         f"cannot be determined at build time and can change without review."),
                risk_level="low",
                detected_by="container_scanner/dockerfile",
            ))
    return findings


def _scan_manifest(path: str, rel: str, fname: str, source_label: str) -> list[dict]:
    findings: list[dict] = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            content = handle.read()
    except OSError:
        return findings

    if fname == "package.json":
        try:
            declared = json.loads(content)
        except json.JSONDecodeError:
            return findings
        deps = {**declared.get("dependencies", {}), **declared.get("devDependencies", {})}
        for lib, spec in deps.items():
            entry = VULNERABLE_LIBRARIES["javascript"].get(lib)
            if entry:
                findings.append(build_finding(
                    asset_type="container",
                    location=f"{source_label}/{rel}",
                    algorithm="RSA (via node-forge/jsrsasign)",
                    details=(f"Dependency {lib}@{spec} provides only classical RSA primitives. "
                             f"{entry['fix']}."),
                    risk_level="high",
                    detected_by="container_scanner/package.json",
                ))
        return findings

    if fname == "go.mod":
        for module in re.findall(r"^\s*([\w./-]+(/v\d+)?)\s+v[\d.]+", content, re.MULTILINE):
            name = module[0]
            if any(token in name for token in ("rsa", "ecdsa", "crypto/tls")):
                findings.append(build_finding(
                    asset_type="container",
                    location=f"{source_label}/{rel}",
                    algorithm="RSA/ECDSA (Go crypto)",
                    details=(f"Module {name} is part of Go's classical asymmetric crypto and "
                             f"is Shor-vulnerable."),
                    risk_level="medium",
                    detected_by="container_scanner/go.mod",
                ))
        return findings

    # requirements.txt / pyproject.toml / setup.py
    for lib, spec in re.findall(r"^\s*([A-Za-z0-9_.\-]+)\s*([<>=!~][^;\n#]*)?", content, re.MULTILINE):
        entry = VULNERABLE_LIBRARIES["python"].get(lib.lower())
        if not entry:
            continue
        floor = entry.get("vulnerable_below")
        if floor and spec and "<" in spec:
            findings.append(build_finding(
                asset_type="container",
                location=f"{source_label}/{rel}",
                algorithm="RSA (via cryptography <41 defaults)",
                details=(f"Pins {lib}{spec.strip()}, below {floor}. {entry['fix']}."),
                risk_level="medium",
                detected_by="container_scanner/manifest",
            ))
        elif entry.get("all_versions"):
            findings.append(build_finding(
                asset_type="container",
                location=f"{source_label}/{rel}",
                algorithm="RSA (via rsa/pycryptodome)",
                details=(f"Dependency {lib}{spec or ''} implements classical RSA only. "
                         f"{entry['fix']}."),
                risk_level="high",
                detected_by="container_scanner/manifest",
            ))
    return findings
