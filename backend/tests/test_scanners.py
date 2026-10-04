"""Tests for the scanners and the finding factory.

The point of these tests is the honesty contract: a scanner that could not see
anything must report ``unavailable`` or ``clean``, never manufacture findings.
Three of the four scanners used to fabricate results when a live scan came back
empty.
"""
import os

import pytest

from engines import quantum_engine as qe
from scanners import code_scanner, container_scanner
from scanners.finding_factory import build_finding, clean_note, unavailable_finding


class TestFindingFactory:
    def test_quantum_verdict_is_computed_not_asserted(self):
        f = build_finding(asset_type="network", location="h", algorithm="RSA-2048", details="d")
        assert f["quantum_vulnerable"] is True
        assert f["quantum_algorithm"] == "Shor"
        assert f["post_quantum_effective_bits"] == 0

    def test_post_quantum_algorithm_is_not_flagged(self):
        f = build_finding(asset_type="network", location="h", algorithm="ML-KEM-768", details="d")
        assert f["quantum_vulnerable"] is False

    def test_verdict_agrees_with_the_quantum_engine(self):
        for alg in ("RSA-2048", "ECDSA-P256", "AES-128-GCM", "AES-256-GCM", "ML-DSA-65"):
            f = build_finding(asset_type="network", location="h", algorithm=alg, details="d")
            expected = qe.assess(alg)
            assert f["post_quantum_effective_bits"] == expected.post_quantum_effective_bits
            assert f["quantum_vulnerable"] == expected.quantum_vulnerable

    def test_composite_is_decomposed_into_components(self):
        f = build_finding(
            asset_type="network", location="h",
            algorithm="ECDHE-RSA-AES128-GCM-SHA256", details="d",
        )
        assert len(f["components"]) >= 3
        families = {c["primitive_family"] for c in f["components"]}
        assert families >= {"asymmetric", "symmetric", "hash"}
        assert f["primitive_family"] == "asymmetric"
        # a composite is dominated by its worst component, here RSA
        assert f["post_quantum_effective_bits"] == 0
        assert f["quantum_vulnerable"] is True

    def test_fix_is_specific_not_generic(self):
        f = build_finding(asset_type="network", location="h", algorithm="RSA-2048", details="d")
        assert "ML-DSA" in f["recommended_fix"]
        assert f["fix_standard"]

    def test_every_finding_carries_provenance(self):
        for f in (build_finding(asset_type="network", location="h", algorithm="RSA-2048", details="d"),
                  clean_note(asset_type="network", location="h", checked=3),
                  unavailable_finding(asset_type="network", location="h", reason="dns failure")):
            assert f["detected_by"]
            assert f["scan_status"] in {"scanned", "clean", "unavailable"}

    def test_clean_note_is_not_a_vulnerability(self):
        f = clean_note(asset_type="network", location="h", checked=7)
        assert f["scan_status"] == "clean"
        assert f["quantum_vulnerable"] is False
        assert f["risk_level"] in {"safe", "none", "info"}

    def test_unavailable_is_distinct_from_clean(self):
        f = unavailable_finding(asset_type="network", location="h", reason="timeout")
        assert f["scan_status"] == "unavailable"
        assert f["quantum_vulnerable"] is False


@pytest.fixture
def vulnerable_repo(tmp_path):
    """A tiny project with known classical-crypto usage."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "auth.py").write_text(
        "import rsa\n"
        "from cryptography.hazmat.primitives.asymmetric import ec\n"
        "def weak():\n"
        "    return rsa.generate_private_key(key_size=1024)\n"
    )
    (tmp_path / "src" / "jwt.js").write_text(
        'const header = { algorithm: "RS256" };\n'
    )
    (tmp_path / "Dockerfile").write_text("FROM ubuntu:20.04\n")
    (tmp_path / "package.json").write_text('{"dependencies":{"node-forge":"1.3.1"}}')
    (tmp_path / "requirements.txt").write_text("pycryptodome==3.19.0\nfastapi==0.111.0\n")
    return tmp_path


class TestCodeScanner:
    @pytest.mark.asyncio
    async def test_detects_classical_crypto_with_line_numbers(self, vulnerable_repo):
        results = await code_scanner.scan_code(None, local_path=str(vulnerable_repo))
        open_findings = [r for r in results if r["status"] == "open"]
        assert open_findings
        for r in open_findings:
            assert r["post_quantum_effective_bits"] == 0
            assert r["quantum_algorithm"] == "Shor"
            assert ":" in r["location"]          # file:line
            assert r["detected_by"]

    @pytest.mark.asyncio
    async def test_detects_sub_112_bit_rsa_separately(self, vulnerable_repo):
        results = await code_scanner.scan_code(None, local_path=str(vulnerable_repo))
        assert any("RSA-1024" in r["algorithm"] for r in results)

    @pytest.mark.asyncio
    async def test_clean_repo_reports_clean_not_empty(self, tmp_path):
        (tmp_path / "ok.py").write_text("import json\nprint(json.dumps({}))\n")
        results = await code_scanner.scan_code(None, local_path=str(tmp_path))
        assert results
        assert all(r["status"] in {"clean", "open"} for r in results)
        assert not any(r["status"] == "open" for r in results)

    @pytest.mark.asyncio
    async def test_unavailable_when_no_checkout(self):
        results = await code_scanner.scan_code(None, local_path=None)
        assert results
        assert all(r["scan_status"] == "unavailable" for r in results)
        assert all(r["quantum_vulnerable"] is False for r in results)


class TestContainerScanner:
    @pytest.mark.asyncio
    async def test_reads_real_manifests(self, vulnerable_repo):
        results = await container_scanner.scan_containers("fixture", local_path=str(vulnerable_repo))
        assert results
        locations = " ".join(r["location"] for r in results)
        assert "Dockerfile" in locations
        assert "package.json" in locations
        assert "requirements.txt" in locations

    @pytest.mark.asyncio
    async def test_base_image_inference_is_flagged(self, vulnerable_repo):
        results = await container_scanner.scan_containers("fixture", local_path=str(vulnerable_repo))
        dockerfile = [r for r in results if "Dockerfile" in r["location"]]
        assert dockerfile
        assert dockerfile[0]["inferred"] is True
        assert "infer" in dockerfile[0]["details"].lower()

    @pytest.mark.asyncio
    async def test_pinned_dependency_is_not_inferred(self, vulnerable_repo):
        results = await container_scanner.scan_containers("fixture", local_path=str(vulnerable_repo))
        pinned = [r for r in results if "requirements.txt" in r["location"]]
        assert pinned
        assert pinned[0]["inferred"] is False

    @pytest.mark.asyncio
    async def test_clean_repo_is_clean(self, tmp_path):
        (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\n")
        (tmp_path / "requirements.txt").write_text("fastapi==0.111.0\n")
        results = await container_scanner.scan_containers("clean", local_path=str(tmp_path))
        assert all(r["scan_status"] in {"clean", "scanned"} for r in results)
        assert not any(r["status"] == "open" for r in results if "status" in r)

    @pytest.mark.asyncio
    async def test_unavailable_when_no_checkout(self):
        results = await container_scanner.scan_containers("x", local_path=None)
        assert results[0]["scan_status"] == "unavailable"
        assert results[0]["quantum_vulnerable"] is False