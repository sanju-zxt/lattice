"""Tests for engines/risk_scorer.py.

The original scorer returned readiness, then labelled it risk, so a fully
post-quantum estate scored 100 and a single RSA key scored 0. These tests pin
the direction (0 = safe, 100 = critical) and the rule that one Shor-broken asset
is existential and cannot be diluted away by a pile of safe ones.
"""
from engines import risk_scorer as rs
from scanners.finding_factory import build_finding, clean_note


def rsa_finding():
    return build_finding(
        asset_type="certificate", location="example.com",
        algorithm="RSA-2048 server certificate", details="observed on the wire",
    )


def aes_finding():
    return build_finding(
        asset_type="network", location="example.com",
        algorithm="AES-256-GCM", details="observed on the wire",
    )


def test_direction_is_zero_for_safe_and_high_for_critical():
    assert rs.calculate_org_risk_score([clean_note(asset_type="network", location="a", checked=20)]) == 0
    assert rs.calculate_org_risk_score([rsa_finding()]) == 100


def test_score_is_bounded():
    many = [rsa_finding() for _ in range(50)]
    score = rs.calculate_org_risk_score(many)
    assert 0 <= score <= 100


def test_shor_broken_asset_is_existential():
    b = rs.score_breakdown([rsa_finding()])
    assert b["existential_findings"] == 1
    assert b["quantum_exposed"] == 1


def test_existential_finding_cannot_be_diluted():
    """One RSA key plus twenty safe ciphers must not score like a clean estate."""
    findings = [rsa_finding()] + [aes_finding() for _ in range(20)]
    b = rs.score_breakdown(findings)
    assert b["existential_floor_applied"] is True
    assert b["risk_score"] >= 75
    assert b["risk_score"] > rs.calculate_org_risk_score([aes_finding() for _ in range(20)])


def test_clean_estate_has_no_exposure():
    """AES-256 survives Grover at 128 bits, so it is low, not zero.

    It is still not an FIPS 203/204 algorithm, so the engine scores it "low"
    rather than "safe" -- which is the honest position: quantum-resistant, not
    post-quantum standardised.
    """
    findings = [clean_note(asset_type="network", location=f"h{i}", checked=10) for i in range(5)]
    findings += [aes_finding() for _ in range(5)]
    b = rs.score_breakdown(findings)
    assert b["existential_findings"] == 0
    assert b["risk_score"] < 25
    assert b["risk_level"] in {"safe", "low"}


def test_grover_only_exposure_does_not_hit_the_existential_floor():
    """AES-128 is weakened by Grover but not broken, so it must not be existential.

    It also must not be reported as quantum safe: 64 effective bits is below the
    128-bit floor, and calling it safe would be the same overstatement this
    project is meant to eliminate.
    """
    findings = [build_finding(asset_type="network", location="x", algorithm="AES-128-GCM", details="d")]
    b = rs.score_breakdown(findings)
    assert b["existential_findings"] == 0
    assert b["quantum_exposed"] == 0
    assert b["grover_degraded"] == 1
    assert b["quantum_safe"] == 0
    assert b["risk_score"] < 75


def test_aes_256_counts_as_quantum_resistant():
    b = rs.score_breakdown([aes_finding()])
    assert b["quantum_safe"] == 1
    assert b["grover_degraded"] == 0
    assert b["existential_findings"] == 0


def test_degraded_assets_are_named_in_the_explanation():
    findings = [build_finding(asset_type="network", location="x", algorithm="AES-128-GCM", details="d")]
    assert "Grover" in rs.score_breakdown(findings)["explanation"]


def test_breakdown_explains_itself():
    b = rs.score_breakdown([rsa_finding()])
    assert b["explanation"]
    assert "Shor" in b["explanation"]


def test_count_by_severity_covers_every_finding():
    findings = [rsa_finding(), aes_finding(), clean_note(asset_type="network", location="z", checked=1)]
    counts = rs.count_by_severity(findings)
    # count_by_severity also reports quantum counters, so the severity buckets
    # alone do not sum to the finding count.
    assert counts["total"] == len(findings)
    assert sum(counts[level] for level in rs.SEVERITY_WEIGHTS) == len(findings)
    assert counts["shor_broken"] == 1


def test_risk_level_thresholds_are_ordered():
    levels = [rs.risk_level_for(s) for s in (0, 10, 30, 60, 85, 100)]
    rank = {"safe": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
    ranks = [rank[l] for l in levels]
    assert ranks == sorted(ranks), levels


def test_empty_input_is_safe_not_an_error():
    assert rs.calculate_org_risk_score([]) == 0