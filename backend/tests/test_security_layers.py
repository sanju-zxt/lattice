"""Tests for the security layers: KMS, certificate authority, Zero Trust."""
import base64

import pytest

from security.cert_authority import LatticeCertificateAuthority
from security.key_manager import QuantumKeyManager
from security.zero_trust import ZeroTrustService, evaluate_credential
from utils import crypto


class TestKMS:
    def test_sign_verify_round_trip(self):
        km = QuantumKeyManager()
        key = km.create_signing_key("jwt")
        assert key["algorithm"] == "ML-DSA-65"
        assert "secret_key" not in key
        signed = km.sign(key["key_id"], "payload")
        assert km.verify(key["key_id"], "payload", signed["signature"])["valid"] is True
        assert km.verify(key["key_id"], "payloaD", signed["signature"])["valid"] is False

    def test_encrypt_decrypt_round_trip(self):
        """The KMS previously sealed with one KEM secret and opened with another."""
        km = QuantumKeyManager()
        key = km.create_kem_key()
        env = km.encrypt_with_key(key["key_id"], "attack at dawn 0900")
        out = km.decrypt_with_key(
            key["key_id"], env["kem_ciphertext"], env["nonce"], env["ciphertext"], env["tag"]
        )
        assert out["plaintext"] == "attack at dawn 0900"

    def test_shared_secret_is_never_returned(self):
        km = QuantumKeyManager()
        key = km.create_kem_key()
        env = km.encrypt_with_key(key["key_id"], "secret")
        assert "shared_secret" not in env
        assert "shared_secret" not in km.encapsulate(key["key_id"])

    def test_wrong_key_cannot_decrypt(self):
        km = QuantumKeyManager()
        a, b = km.create_kem_key(), km.create_kem_key()
        env = km.encrypt_with_key(a["key_id"], "secret")
        with pytest.raises(Exception):
            km.decrypt_with_key(b["key_id"], env["kem_ciphertext"], env["nonce"], env["ciphertext"], env["tag"])

    def test_tampered_payload_cannot_be_opened(self):
        km = QuantumKeyManager()
        key = km.create_kem_key()
        env = km.encrypt_with_key(key["key_id"], "secret")
        raw = bytearray(base64.urlsafe_b64decode(env["ciphertext"].encode()))
        raw[0] ^= 0xFF
        with pytest.raises(Exception):
            km.decrypt_with_key(
                key["key_id"], env["kem_ciphertext"], env["nonce"],
                base64.urlsafe_b64encode(bytes(raw)).decode(), env["tag"],
            )

    def test_rotate_retires_the_old_key(self):
        km = QuantumKeyManager()
        key = km.create_signing_key()
        result = km.rotate_key(key["key_id"])
        assert result["status"] == "rotated"
        with pytest.raises(ValueError, match="rotated"):
            km.sign(key["key_id"], "x")
        km.sign(result["new_key"], "x")   # the new key works

    def test_revoked_key_is_unusable(self):
        km = QuantumKeyManager()
        key = km.create_signing_key()
        km.revoke_key(key["key_id"])
        with pytest.raises(ValueError, match="revoked"):
            km.sign(key["key_id"], "x")

    def test_key_type_is_enforced(self):
        km = QuantumKeyManager()
        key = km.create_signing_key()
        with pytest.raises(ValueError, match="Expected"):
            km.encapsulate(key["key_id"])

    def test_list_never_exposes_secrets(self):
        km = QuantumKeyManager()
        km.create_signing_key()
        km.create_kem_key()
        assert km.list_keys()
        assert all("secret_key" not in k for k in km.list_keys())


class TestCertificateAuthority:
    def test_issued_certificate_is_real_x509(self):
        ca = LatticeCertificateAuthority()
        cert = ca.issue_certificate("lattice.security")
        from cryptography import x509
        parsed = x509.load_pem_x509_certificate(cert["certificate_pem"].encode())
        # rfc4514 renders attributes most-specific first: CN=...,O=...
        assert "CN=lattice.security" in parsed.subject.rfc4514_string()
        san = parsed.extensions.get_extension_for_class(x509.SubjectAlternativeName)
        assert san.value.get_values_for_type(x509.DNSName) == ["lattice.security"]

    def test_honest_about_which_layer_is_quantum_safe(self):
        ca = LatticeCertificateAuthority()
        info = ca.get_ca_info()
        # cryptography 41.x cannot emit an ML-DSA-signed X.509, and the module
        # says so rather than implying the whole certificate is post-quantum.
        assert info["x509_quantum_safe"] is False
        assert info["attestation_quantum_safe"] is True
        assert info["attestation_algorithm"] == "ML-DSA-65"

    def test_genuine_certificate_verifies(self):
        ca = LatticeCertificateAuthority()
        cert = ca.issue_certificate("lattice.security")
        v = ca.verify_certificate(cert)
        assert v["valid"] is True
        assert v["x509_signature_valid"] is True
        assert v["ml_dsa_attestation_valid"] is True
        assert v["quantum_safe"] is True

    def test_forged_attestation_is_not_quantum_safe(self):
        ca = LatticeCertificateAuthority()
        cert = ca.issue_certificate("lattice.security")
        forged = bytearray(base64.b64decode(cert["ml_dsa_attestation"]))
        forged[0] ^= 0xFF
        v = ca.verify_certificate({**cert, "ml_dsa_attestation": base64.b64encode(bytes(forged)).decode()})
        assert v["ml_dsa_attestation_valid"] is False
        assert v["quantum_safe"] is False
        assert v["valid"] is False

    def test_certificate_from_another_ca_fails_chain_check(self):
        ca, rogue = LatticeCertificateAuthority(), LatticeCertificateAuthority()
        v = ca.verify_certificate(rogue.issue_certificate("evil.example"))
        assert v["x509_signature_valid"] is False
        assert v["valid"] is False

    def test_certificate_without_attestation_is_not_quantum_safe(self):
        ca = LatticeCertificateAuthority()
        cert = ca.issue_certificate("lattice.security")
        v = ca.verify_certificate({"certificate_pem": cert["certificate_pem"]})
        assert v["valid"] is False
        assert v["quantum_safe"] is False

    def test_garbage_is_rejected_without_raising(self):
        ca = LatticeCertificateAuthority()
        assert ca.verify_certificate({"certificate_pem": "not a certificate"})["valid"] is False
        assert ca.verify_certificate({})["valid"] is False

    def test_list_hides_secret_keys(self):
        ca = LatticeCertificateAuthority()
        ca.issue_certificate("lattice.security")
        assert all("secret_key" not in c for c in ca.list_certificates())


class TestZeroTrustPolicy:
    @pytest.mark.parametrize(
        "algorithm,allowed",
        [("ML-DSA-65", True), ("RSA", False), ("ECDSA", False), ("EdDSA", False),
         ("DH", False), ("ECDHE", False), ("DHE", False), ("ML-KEM-768", False)],
    )
    def test_only_mldsa_is_accepted(self, algorithm, allowed):
        decision = evaluate_credential(algorithm)
        assert decision["allowed"] is allowed
        if not allowed:
            assert decision["reasons"]

    def test_refusal_explains_why(self):
        assert "Shor" in evaluate_credential("RSA")["reasons"][0]

    def test_suffixed_algorithms_are_recognised_by_family(self):
        """'RSA-2048' must be explained as RSA, not dismissed as unrecognised."""
        decision = evaluate_credential("RSA-2048")
        assert decision["allowed"] is False
        assert "RSA is refused" in decision["reasons"][0]
        assert "Shor" in decision["reasons"][0]

    def test_real_cipher_suite_names_are_recognised(self):
        for suite in ("TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256", "ECDHE-RSA-AES128-GCM"):
            decision = evaluate_credential(suite)
            assert decision["allowed"] is False
            assert "Shor" in decision["reasons"][0], suite

    def test_dhe_inside_ecdhe_is_not_matched_on_its_own(self):
        """Word boundaries: 'ECDHE' must not be reported as bare 'DHE'."""
        from security.zero_trust import _refused_family
        assert _refused_family("ECDHE-RSA-AES128-GCM") == "ECDHE"
        assert _refused_family("DHE") == "DHE"
        assert _refused_family("DH") == "DH"
        # a name containing neither must not be forced into a family
        assert _refused_family("AES-256-GCM") is None


class TestZeroTrustService:
    def test_enrolment_generates_real_keys(self):
        zt = ZeroTrustService()
        rec = zt.enroll("billing.internal")
        assert rec["identity_algorithm"] == "ML-DSA-65"
        assert rec["session_algorithm"] == "ML-KEM-768"
        assert rec["post_quantum_effective_bits"] == 192
        assert rec["quantum_vulnerable"] is False
        assert "identity_secret_key" not in rec
        assert "kem_secret_key" not in rec

    def test_attestation_is_a_real_signature(self):
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        token = zt.attest("billing.internal")
        assert token["signature_bytes"] == 3309
        assert token["payload"].startswith("billing.internal|lattice|")
        assert zt.verify_attestation(token)["allowed"] is True

    def test_tampered_signature_is_denied(self):
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        token = zt.attest("billing.internal")
        sig = bytearray(base64.b64decode(token["signature"]))
        sig[0] ^= 0xFF
        token["signature"] = base64.b64encode(bytes(sig)).decode()
        assert zt.verify_attestation(token)["allowed"] is False

    def test_swapped_payload_is_denied(self):
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        token = zt.attest("billing.internal")
        token["payload"] = token["payload"].replace("billing", "attacker")
        assert zt.verify_attestation(token)["allowed"] is False

    def test_unenrolled_service_is_denied(self):
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        token = zt.attest("billing.internal")
        token["service_name"] = "ghost.internal"
        assert zt.verify_attestation(token)["allowed"] is False

    def test_session_derives_a_shared_secret(self):
        zt = ZeroTrustService()
        zt.enroll("a.internal")
        zt.enroll("b.internal")
        session = zt.negotiate_session("a.internal", "b.internal")
        assert session["kem_algorithm"] == "ML-KEM-768"
        assert session["classical_fallback"] == "disabled"

        # The caller encapsulated to the callee's key, so the callee is the party
        # that can open the ciphertext and derive the session secret.
        assert session["decapsulated_by"] == "b.internal"
        secret = crypto.mlkem_decapsulate(
            zt.server_secrets("b.internal")["kem_secret_key"], session["kem_ciphertext"]
        )
        opened = crypto.decrypt_data(
            secret,
            session["session_sealed"]["nonce"],
            session["session_sealed"]["ciphertext"],
            session["session_sealed"]["tag"],
        )
        assert opened == "session:a.internal->b.internal"

    def test_caller_cannot_reproduce_the_session_secret(self):
        """ML-KEM rejects implicitly, so a misdirected key fails silently.

        Decapsulating the callee's ciphertext with the caller's key returns a
        different secret instead of raising, which is how the original bug
        produced a session key neither side could reproduce. Pin the property.
        """
        zt = ZeroTrustService()
        zt.enroll("a.internal")
        zt.enroll("b.internal")
        session = zt.negotiate_session("a.internal", "b.internal")

        callee_secret = crypto.mlkem_decapsulate(
            zt.server_secrets("b.internal")["kem_secret_key"], session["kem_ciphertext"]
        )
        caller_secret = crypto.mlkem_decapsulate(
            zt.server_secrets("a.internal")["kem_secret_key"], session["kem_ciphertext"]
        )
        assert caller_secret != callee_secret
        assert session["caller_cannot_derive_secret"] is True

        import hashlib
        assert session["session_key_fingerprint"] == hashlib.sha256(
            crypto.unb64u(callee_secret)
        ).hexdigest()

    def test_token_for_another_audience_is_denied(self):
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        token = zt.attest("billing.internal", audience="partner-portal")
        assert zt.verify_attestation(token, expected_audience="lattice")["allowed"] is False
        assert zt.verify_attestation(token, expected_audience="partner-portal")["allowed"] is True

    def test_relabelling_a_valid_token_is_denied(self):
        """A genuine signature for one service must not be replayed as another."""
        zt = ZeroTrustService()
        zt.enroll("billing.internal")
        zt.enroll("search.internal")
        token = zt.attest("billing.internal")
        # signature and payload untouched, only the unsigned envelope is rewritten
        token["service_name"] = "search.internal"
        result = zt.verify_attestation(token)
        assert result["allowed"] is False

    def test_session_with_unenrolled_party_fails(self):
        zt = ZeroTrustService()
        zt.enroll("a.internal")
        with pytest.raises(ValueError):
            zt.negotiate_session("a.internal", "ghost.internal")

    def test_unenroll_removes_the_identity(self):
        zt = ZeroTrustService()
        zt.enroll("a.internal")
        zt.unenroll("a.internal")
        assert zt.is_enrolled("a.internal") is False
        with pytest.raises(ValueError):
            zt.attest("a.internal")