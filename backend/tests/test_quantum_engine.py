"""Tests for engines/quantum_engine.py -- the part that actually runs circuits.

The circuit-execution tests are marked ``slow`` because they submit jobs to the
qiskit-aer simulator. Run just those with::

    pytest -m slow

They are still part of the default run on purpose: a quantum relevance claim
that is not executed is exactly the kind of claim this project is trying to stop
making.
"""
import math

import pytest

from engines import quantum_engine as qe


class TestClassification:
    @pytest.mark.parametrize(
        "algorithm,expected_family",
        [
            ("RSA-2048", "asymmetric"),
            ("ECDSA-P256", "asymmetric"),
            ("Ed25519", "asymmetric"),
            ("AES-128-GCM", "symmetric"),
            ("AES-256-GCM", "symmetric"),
            ("SHA-256", "hash"),
            ("ML-KEM-768", "post-quantum"),
            ("ML-DSA-65", "post-quantum"),
        ],
    )
    def test_family_is_correct(self, algorithm, expected_family):
        assert qe.classify(algorithm).family == expected_family

    def test_asymmetric_is_broken_by_shor(self):
        for alg in ("RSA-2048", "RSA-4096", "ECDSA-P256", "Ed25519"):
            p = qe.classify(alg)
            assert p.quantum_algorithm == "Shor"
            assert p.quantum_effective_bits == 0

    def test_symmetric_is_halved_by_grover(self):
        p = qe.classify("AES-128-GCM")
        assert p.quantum_algorithm == "Grover"
        assert p.quantum_effective_bits == 64

    def test_post_quantum_is_not_vulnerable(self):
        for alg in ("ML-KEM-768", "ML-DSA-65"):
            a = qe.assess(alg)
            assert a.quantum_vulnerable is False
            assert a.post_quantum_effective_bits >= 128

    def test_composite_tls_suite_is_decomposed(self):
        p = qe.classify("ECDHE-RSA-AES128-GCM-SHA256")
        families = {c.family for c in p.components}
        assert "asymmetric" in families and "symmetric" in families and "hash" in families

    def test_composite_is_dominated_by_its_worst_component(self):
        """An ECDHE-RSA handshake is Shor-broken even though AES-128 is not.

        Reporting the symmetric component's 64 bits as the effective strength of
        the whole suite would understate a total compromise.
        """
        a = qe.assess("ECDHE-RSA-AES128-GCM-SHA256")
        assert a.quantum_algorithm == "Shor"
        assert a.post_quantum_effective_bits == 0
        assert a.quantum_vulnerable is True
        # Every component is still reported, not just the worst one.
        assert len(a.components) >= 3

    def test_unknown_algorithm_is_not_claimed_safe_or_broken(self):
        p = qe.classify("some-unknown-thing")
        assert p.family == "unknown"


class TestStrengths:
    def test_rsa_2048_is_112_classical_bits(self):
        """NIST SP 800-57 Part 1, table 2. Not 2048."""
        assert qe.classify("RSA-2048").security_bits == 112

    def test_aes_128_is_128_classical_bits(self):
        assert qe.classify("AES-128-GCM").security_bits == 128

    def test_mldsa_65_is_nist_category_3(self):
        """IR 8547 rates ML-DSA-65 at category 3, i.e. ~192 bits.

        Not 65. Quoting the name's number would badly understate it.
        """
        p = qe.classify("ML-DSA-65")
        assert p.security_bits == 192
        assert p.quantum_effective_bits == 192

    def test_mlkem_768_is_nist_category_3(self):
        assert qe.classify("ML-KEM-768").security_bits == 192


class TestGroverCircuits:
    @pytest.mark.slow
    @pytest.mark.parametrize("n,target", [(4, 0), (4, 5), (5, 0), (5, 31), (6, 1)])
    def test_grover_amplifies_every_target(self, n, target):
        """The oracle must amplify the state it is actually pointed at.

        An inverted qubit-to-bit mapping in the oracle still works for targets
        whose bit pattern is symmetric under the wrong mapping, so it has to be
        checked against targets that are not.
        """
        best = max(
            qe._success_probability(n, target=target, iterations=it, shots=2048)
            for it in range(0, int(qe.pi / 4 * (2 ** n) ** 0.5) + 3)
        )
        assert best > 0.85, f"n={n} target={target} only reached {best:.3f}"

    @pytest.mark.slow
    def test_optimal_iterations_match_theory(self):
        for n in (4, 5, 6):
            theory = qe.pi / 4 * (2 ** n) ** 0.5
            probs = [
                qe._success_probability(n, target=0, iterations=it, shots=2048)
                for it in range(0, int(theory) + 3)
            ]
            optimum = probs.index(max(probs))
            assert abs(optimum - theory) <= 1.0, f"n={n}: {optimum} vs {theory:.2f}"

    @pytest.mark.slow
    def test_calibration_measures_the_pi_over_4_coefficient(self):
        """The coefficient must come from executed circuits, not a constant.

        calibrate_grover used to fall back to the theoretical pi/4 whenever no
        width amplified, reporting an unearned number.
        """
        report = qe.calibrate_grover(shots=1024)
        assert report["coefficient_error_pct"] < 15.0
        assert report["coefficient"] == pytest.approx(qe.pi / 4, abs=0.12)
        assert len(report["measurements"]) == 5
        for row in report["measurements"]:
            assert row["grover_iterations_measured"] is not None
            assert row["measured_success"] > 0.85
            # Grover must beat brute force by roughly sqrt(N).
            assert row["speedup"] > 0.25 * (2 ** row["qubits"]) ** 0.5


class TestShorCircuits:
    @pytest.mark.slow
    @pytest.mark.parametrize("n", [15, 21, 33, 35, 39, 55])
    def test_period_finding_recovers_real_factors(self, n):
        """shor_factor returns the prime factorisation, e.g. 35 -> [5, 7]."""
        result = qe.shor_factor(n, shots=2048)
        assert result["factored"] is True
        factors = result["factors"]
        assert math.prod(factors) == n, f"{n} -> {factors}"
        for f in factors:
            assert n % f == 0
            assert f > 1

    @pytest.mark.slow
    def test_shor_finds_both_prime_factors(self):
        result = qe.shor_factor(15, shots=2048)
        assert 3 in result["factors"] and 5 in result["factors"]

    def test_prime_is_reported_as_unfactored(self):
        """A prime has no non-trivial factor; say so rather than inventing one."""
        result = qe.shor_factor(97, shots=512)
        assert result["factored"] is False
        assert "error" in result


class TestReport:
    @pytest.mark.slow
    def test_circuit_report_executes(self):
        report = qe.run_circuit_report(shots=512)
        assert report["grover"]["coefficient"] > 0
        assert report["shor"]["factors"]

    def test_assess_many_handles_a_batch(self):
        out = qe.assess_many(["RSA-2048", "ML-DSA-65", "AES-256-GCM"])
        assert set(out) == {"RSA-2048", "ML-DSA-65", "AES-256-GCM"}
        assert out["RSA-2048"].quantum_vulnerable is True
        assert out["ML-DSA-65"].quantum_vulnerable is False

    def test_assess_with_circuit_evidence_includes_measurements(self):
        a = qe.assess("AES-128-GCM", use_quantum_circuit_evidence=True)
        assert "classical_search_space" in a.evidence
        assert "quantum_search_space" in a.evidence
        assert a.post_quantum_effective_bits == 64