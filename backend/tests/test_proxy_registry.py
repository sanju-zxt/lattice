"""Regression tests for three honesty defects.

1. An unrecognised algorithm reported 0 post-quantum effective bits. Zero is the
   sentinel the scorer reads as "broken by Shor", so every unknown primitive was
   escalated to an existential, >=75/100 finding while the rationale claimed it
   had been "reported as unassessed". It now reports None.
2. Named elliptic curve aliases (P-256, curve25519, prime256v1) were not in the
   catalogue, so curves with a well-established quantum status fell through to
   unknown.
3. The proxy registry reported a configured algorithm as though it had been
   negotiated, exposed every tenant's domains, and accepted any kex name.
"""
import pytest

from engines import quantum_engine as qe
from engines import risk_scorer as rs
from scanners.finding_factory import build_finding
from security.proxy_manager import DEFAULT_KEX, LatticeProxyManager

CURVE_ALIASES = [
    "P-256", "P-384", "P-521", "curve25519", "secp256r1", "prime256v1",
    "secp256k1", "brainpoolP256r1", "X25519", "Ed25519",
]

NOT_A_CURVE = ["TLS1.3", "SOMETHING-NOBODY-HAS-HEARD-OF", "", "   "]


class TestUnknownIsNotBroken:
    @pytest.mark.parametrize("name", NOT_A_CURVE)
    def test_unknown_algorithm_reports_no_bit_count(self, name):
        a = qe.assess(name)
        assert a.post_quantum_effective_bits is None
        assert a.severity == "unknown"
        assert a.primitive_family == "unknown"

    @pytest.mark.parametrize("name", NOT_A_CURVE)
    def test_unknown_algorithm_is_not_existential(self, name):
        """The defect: None must never be coerced into the 0 = Shor sentinel."""
        finding = build_finding(
            asset_type="certificate", location="example.com",
            algorithm=name or "unlabelled", details="observed on the wire",
        )
        assert finding["post_quantum_effective_bits"] is None
        assert rs._effective_bits(finding) is None
        assert not rs._is_existential(finding)

    def test_unknown_algorithm_is_not_scored_as_critical(self):
        finding = build_finding(
            asset_type="certificate", location="example.com",
            algorithm="TLS1.3", details="observed on the wire",
        )
        score = rs.calculate_org_risk_score([finding])
        assert score < 75, f"unassessed primitive escalated to {score}/100"

    def test_empty_string_is_not_a_critical_finding(self):
        """An empty algorithm name must not become a 100/100 existential."""
        finding = build_finding(
            asset_type="certificate", location="example.com",
            algorithm="", details="no algorithm advertised",
        )
        assert rs.calculate_org_risk_score([finding]) < 75


class TestNamedCurvesAreAssessed:
    @pytest.mark.parametrize("name", CURVE_ALIASES)
    def test_curve_aliases_are_reported_shor_broken(self, name):
        a = qe.assess(name)
        assert a.primitive_family == "asymmetric", f"{name} fell through to unknown"
        assert a.post_quantum_effective_bits == 0
        assert a.quantum_algorithm == "Shor"
        assert a.quantum_vulnerable is True
        assert a.severity == "critical"

    @pytest.mark.parametrize("name", CURVE_ALIASES)
    def test_curve_in_a_certificate_is_existential(self, name):
        finding = build_finding(
            asset_type="certificate", location="example.com",
            algorithm=f"{name} key exchange", details="observed on the wire",
        )
        assert rs._is_existential(finding)

    def test_secp256r1_is_preferred_over_the_p256_substring(self):
        """Full curve name must outrank the bare P256 substring."""
        assert qe.assess("secp256r1").key_size_bits == 256

    def test_hybrid_kex_is_still_post_quantum(self):
        """Adding curve aliases must not disturb the hybrid verdict."""
        a = qe.assess(DEFAULT_KEX)
        assert a.primitive_family == "post-quantum"
        assert a.quantum_vulnerable is False
        assert a.severity == "safe"


class TestProxyRegistryIsHonest:
    def test_configuration_is_not_reported_as_negotiated(self):
        m = LatticeProxyManager()
        rec = m.add_domain("example.com", "10.0.0.5")
        assert rec["requested_kex"] == DEFAULT_KEX
        assert rec["tls_negotiated"] is None
        assert rec["verified"] is False
        assert rec["status"] == "configured"
        assert "does not terminate TLS" in rec["limitation"]
        assert "openssl s_client" in rec["verification_instructions"]

    def test_registry_does_not_claim_to_observe_anything(self):
        m = LatticeProxyManager()
        rec = m.add_domain("example.com", "10.0.0.5")
        # Nothing in the payload may assert an observed handshake.
        for key in ("kex", "negotiated_kex", "observed_kex", "handshake"):
            assert key not in rec

    def test_requested_kex_is_assessed_by_the_quantum_engine(self):
        m = LatticeProxyManager()
        rec = m.add_domain("example.com", "10.0.0.5")
        assert rec["post_quantum_protection"] == "hybrid"
        assert rec["post_quantum_effective_bits"] == 192
        assert rec["quantum_algorithm"] == "none (post-quantum)"

    def test_changing_the_request_invalidates_any_prior_observation(self):
        m = LatticeProxyManager()
        m.add_domain("example.com", "10.0.0.5")
        rec = m.set_algorithm("example.com", "X25519MLKEM1024")
        assert rec["verified"] is False
        assert rec["tls_negotiated"] is None

    def test_classical_only_kex_is_refused(self):
        """Registering 'X25519' as quantum safe would be the whole lie."""
        m = LatticeProxyManager()
        for classical in ("X25519", "P-256", "ECDHE-RSA", "DHE"):
            with pytest.raises(ValueError, match="ML-KEM"):
                m.add_domain("example.com", "10.0.0.5", kex=classical)

    @pytest.mark.parametrize("bad", ["not a domain", "example", "", "  ",
                                     "exa mple.com", "-bad.com", "bad-.com",
                                     "http://"])
    def test_invalid_domains_are_rejected(self, bad):
        m = LatticeProxyManager()
        with pytest.raises(ValueError):
            m.add_domain(bad, "10.0.0.5")

    def test_scheme_and_port_are_normalised(self):
        m = LatticeProxyManager()
        rec = m.add_domain("https://Example.COM:8443/path", "10.0.0.5")
        assert rec["domain"] == "example.com"

    def test_origin_server_is_required(self):
        m = LatticeProxyManager()
        with pytest.raises(ValueError, match="origin_server"):
            m.add_domain("example.com", "  ")


class TestProxyTenancy:
    def test_list_is_scoped_to_the_owner(self):
        m = LatticeProxyManager()
        m.add_domain("alice.com", "10.0.0.1", user_id="alice")
        m.add_domain("bob.com", "10.0.0.2", user_id="bob")
        assert [p["domain"] for p in m.list_proxies(user_id="alice")] == ["alice.com"]
        assert [p["domain"] for p in m.list_proxies(user_id="bob")] == ["bob.com"]

    def test_status_does_not_leak_another_tenants_domain(self):
        m = LatticeProxyManager()
        m.add_domain("alice.com", "10.0.0.1", user_id="alice")
        assert m.get_proxy_status("alice.com", user_id="bob")["status"] == "not-configured"
        assert m.get_proxy_status("alice.com", user_id="alice")["status"] == "configured"

    def test_remove_cannot_delete_another_tenants_domain(self):
        m = LatticeProxyManager()
        m.add_domain("alice.com", "10.0.0.1", user_id="alice")
        assert m.remove_domain("alice.com", user_id="bob")["status"] == "not-found"
        assert m.get_proxy_status("alice.com", user_id="alice")["status"] == "configured"
        assert m.remove_domain("alice.com", user_id="alice")["status"] == "removed"

    def test_owner_id_is_not_leaked_in_payloads(self):
        m = LatticeProxyManager()
        m.add_domain("alice.com", "10.0.0.1", user_id="alice")
        assert "user_id" not in m.get_proxy_status("alice.com", user_id="alice")

    def test_duplicate_registration_is_idempotent(self):
        m = LatticeProxyManager()
        first = m.add_domain("example.com", "10.0.0.1", user_id="alice")
        again = m.add_domain("example.com", "10.0.0.9", user_id="alice")
        assert again["status"] == "already-registered"
        assert again["origin_server"] == first["origin_server"]