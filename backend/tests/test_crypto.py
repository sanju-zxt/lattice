"""Tests for the post-quantum primitives in utils/crypto.py.

These assert real FIPS 203 / FIPS 204 behaviour, including the exact object
sizes the NIST standards specify. If a future change swaps in a simulation
(a digest standing in for a signature, say), the size assertions fail loudly,
which is the point.
"""
import pytest

from utils import crypto


class TestMLKEM:
    """FIPS 203: ML-KEM-768."""

    def test_keygen_matches_nist_sizes(self):
        kp = crypto.mlkem_keygen()
        assert kp["algorithm"] == "ML-KEM-768"
        assert len(crypto.key_bytes(kp["public_key"])) == 1184
        assert len(crypto.key_bytes(kp["secret_key"])) == 2400

    def test_encapsulation_round_trip(self):
        kp = crypto.mlkem_keygen()
        enc = crypto.mlkem_encapsulate(kp["public_key"])
        assert len(crypto.unb64u(enc["ciphertext"])) == 1088
        assert len(crypto.unb64u(enc["shared_secret"])) == 32
        dec = crypto.mlkem_decapsulate(kp["secret_key"], enc["ciphertext"])
        # The recovered secret must equal the encapsulated one exactly.
        assert crypto.constant_time_eq(dec, enc["shared_secret"])

    def test_encapsulation_is_randomised(self):
        kp = crypto.mlkem_keygen()
        a = crypto.mlkem_encapsulate(kp["public_key"])
        b = crypto.mlkem_encapsulate(kp["public_key"])
        assert a["ciphertext"] != b["ciphertext"]
        assert a["shared_secret"] != b["shared_secret"]

    def test_wrong_key_yields_a_different_secret(self):
        """FIPS 203 implicit rejection: no error, just a useless secret."""
        a = crypto.mlkem_keygen()
        b = crypto.mlkem_keygen()
        enc = crypto.mlkem_encapsulate(a["public_key"])
        wrong = crypto.mlkem_decapsulate(b["secret_key"], enc["ciphertext"])
        assert not crypto.constant_time_eq(wrong, enc["shared_secret"])

    def test_malformed_ciphertext_raises(self):
        kp = crypto.mlkem_keygen()
        with pytest.raises(Exception):
            crypto.mlkem_decapsulate(kp["secret_key"], "not-valid-base64!!")


class TestMLDSA:
    """FIPS 204: ML-DSA-65."""

    def test_keygen_matches_nist_sizes(self):
        kp = crypto.mldsa_keygen()
        assert kp["algorithm"] == "ML-DSA-65"
        assert len(crypto.key_bytes(kp["public_key"])) == 1952
        assert len(crypto.key_bytes(kp["secret_key"])) == 4032

    def test_sign_verify_round_trip(self):
        kp = crypto.mldsa_keygen()
        msg = "harvest-now-decrypt-later"
        sig = crypto.mldsa_sign(kp["secret_key"], msg)
        assert len(sig) == 3309
        assert crypto.mldsa_verify(kp["public_key"], msg, sig) is True

    def test_tampered_message_is_rejected(self):
        kp = crypto.mldsa_keygen()
        sig = crypto.mldsa_sign(kp["secret_key"], "authentic")
        assert crypto.mldsa_verify(kp["public_key"], "authentic!", sig) is False

    def test_wrong_public_key_is_rejected(self):
        a = crypto.mldsa_keygen()
        b = crypto.mldsa_keygen()
        sig = crypto.mldsa_sign(a["secret_key"], "payload")
        assert crypto.mldsa_verify(b["public_key"], "payload", sig) is False

    def test_signature_is_not_a_digest(self):
        """Guards against the old HMAC stand-in.

        A real ML-DSA-65 signature is 3309 bytes and varies with the message. The
        removed HMAC-SHA512 fallback produced a fixed 64-byte value, so a
        regression to it fails this test immediately.
        """
        kp = crypto.mldsa_keygen()
        s1 = crypto.mldsa_sign(kp["secret_key"], "message one")
        s2 = crypto.mldsa_sign(kp["secret_key"], "message two")
        assert len(s1) == 3309
        assert s1 != s2


class TestPayloadSealing:
    """AES-256-GCM under HKDF-SHA256(shared secret), NIST SP 800-56C."""

    def test_seal_open_round_trip(self):
        kp = crypto.mlkem_keygen()
        enc = crypto.mlkem_encapsulate(kp["public_key"])
        sealed = crypto.encrypt_data(enc["shared_secret"], "attack at dawn 0900")
        assert sealed["algorithm"] == "AES-256-GCM"
        assert sealed["key_derivation"] == "HKDF-SHA256"
        opened = crypto.decrypt_data(
            enc["shared_secret"], sealed["nonce"], sealed["ciphertext"], sealed["tag"]
        )
        assert opened == "attack at dawn 0900"

    def test_tampered_ciphertext_is_rejected(self):
        kp = crypto.mlkem_keygen()
        enc = crypto.mlkem_encapsulate(kp["public_key"])
        sealed = crypto.encrypt_data(enc["shared_secret"], "secret")
        raw = bytearray(crypto.unb64u(sealed["ciphertext"]))
        raw[0] ^= 0xFF
        with pytest.raises(Exception):
            crypto.decrypt_data(
                enc["shared_secret"],
                sealed["nonce"],
                crypto.b64u(bytes(raw)),
                sealed["tag"],
            )

    def test_nonce_is_unique_per_seal(self):
        kp = crypto.mlkem_keygen()
        enc = crypto.mlkem_encapsulate(kp["public_key"])
        nonces = {crypto.encrypt_data(enc["shared_secret"], "same text")["nonce"] for _ in range(20)}
        assert len(nonces) == 20


class TestBackendReporting:
    def test_backend_reports_real_implementation(self):
        info = crypto.backend_info()
        assert info["real_pqc"] is True
        assert "pure-python" in info["backend"] or "liboqs" in info["backend"]
        assert info["signature_algorithm"] == "ML-DSA-65"
        assert info["signature_standard"] == "FIPS 204"
        assert info["kem_algorithm"] == "ML-KEM-768"
        assert info["kem_standard"] == "FIPS 203"
        # Never report a digest as if it were a signature.
        assert info["backend"] != "hmac-fallback"

    def test_key_bytes_does_not_return_garbage(self):
        """Regression guard for base64-decoding a whole tagged key.

        ``lattice`` is itself valid base64, so decoding the tagged string
        without stripping the prefix returns plausible-looking wrong bytes.
        """
        kp = crypto.mlkem_keygen()
        raw = crypto.key_bytes(kp["public_key"])
        assert len(raw) == 1184
        assert crypto.key_kind(kp["public_key"]) == "mlkem-pub"

    def test_mldsa_and_mlkem_are_both_available(self):
        assert crypto.mldsa_keygen()["algorithm"] == "ML-DSA-65"
        assert crypto.mlkem_keygen()["algorithm"] == "ML-KEM-768"