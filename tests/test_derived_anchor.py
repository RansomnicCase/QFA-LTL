"""
Tests for the derived anchor in the CLI path (engine.UniversalVerifier).

Covers the exact ideal-distribution helper, the DerivedAnchor bounds, and
the end-to-end verifier wiring (method, upper bound for '<' specs, target
validation, seeded reproducibility).
"""
import sys
from pathlib import Path

import pytest
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.qfa_verify.ideal import (IdealDistributionError, ideal_distribution,
                                  uniform_distribution)
from src.qfa_verify.thresholds import DerivedAnchor


# ---------------------------------------------------------------- ideal.py

def test_bell_distribution():
    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])
    d = ideal_distribution(qc)
    assert d.keys() == {"00", "11"}
    assert d["00"] == pytest.approx(0.5)
    assert d["11"] == pytest.approx(0.5)


def test_clbit_order_matches_qiskit_counts():
    # q0 = |1>, measured into clbit 2: Qiskit counts key is '100'.
    qc = QuantumCircuit(3, 3)
    qc.x(0)
    qc.measure(0, 2)
    qc.measure(1, 0)
    qc.measure(2, 1)
    assert ideal_distribution(qc) == pytest.approx({"100": 1.0})


def test_partial_measurement_marginalizes_aux_qubit():
    # BV-style: aux qubit 2 in |->, only qubits 0..1 measured.
    qc = QuantumCircuit(3, 2)
    qc.x(2)
    qc.h(2)
    qc.h([0, 1])
    qc.cx(0, 2)  # secret '01'
    qc.h([0, 1])
    qc.measure([0, 1], [0, 1])
    assert ideal_distribution(qc) == pytest.approx({"01": 1.0})


def test_measure_all_and_no_measurement_agree():
    qc = QuantumCircuit(3)
    qc.h(0)
    qc.ry(0.7, 1)
    qc.cx(0, 2)
    expected = Statevector.from_instruction(qc).probabilities_dict()
    assert ideal_distribution(qc) == pytest.approx(expected)
    qm = qc.copy()
    qm.measure_all()
    assert ideal_distribution(qm) == pytest.approx(expected)


def test_mid_circuit_measurement_rejected():
    qc = QuantumCircuit(1, 1)
    qc.h(0)
    qc.measure(0, 0)
    qc.h(0)
    with pytest.raises(IdealDistributionError):
        ideal_distribution(qc)


def test_uniform_distribution_only_over_measured_bits():
    qc = QuantumCircuit(3, 3)
    qc.measure(0, 0)
    qc.measure(2, 2)
    u = uniform_distribution(qc)
    assert len(u) == 4
    assert all(k[1] == "0" for k in u)  # clbit 1 never measured
    assert sum(u.values()) == pytest.approx(1.0)


# ---------------------------------------------------------- DerivedAnchor

def _ghz(n=3):
    qc = QuantumCircuit(n)
    qc.h(0)
    for i in range(1, n):
        qc.cx(0, i)
    return qc


def test_bounds_lower_matches_compute_threshold():
    qc = _ghz(5)
    a = DerivedAnchor()
    for eps in (0.001, 0.02, 0.1):
        for p in (0.05, 0.5, 1.0):
            for n in (100, 1024, 8192):
                b = a.bounds(qc, eps, p, n_shots=n)
                assert b["lower"] == a.compute_threshold("x", [], qc, eps, p_ideal=p, n_shots=n)


def test_bounds_formula():
    qc = _ghz(3)  # 2 cx, width 3 -> V = 2.3
    b = DerivedAnchor().bounds(qc, 0.02, 0.8, n_shots=1024, p_uniform=0.25)
    f = 0.98 ** 2.3
    assert b["effective_volume"] == pytest.approx(2.3)
    assert b["survival"] == pytest.approx(f)
    assert b["expected"] == pytest.approx(0.8 * f)
    assert b["lower"] == pytest.approx(0.8 * f - b["margin"])
    assert b["expected_upper"] == pytest.approx(0.8 * f + 0.25 * (1 - f))
    assert b["upper"] == pytest.approx(b["expected_upper"] + b["margin_upper"])


def test_more_shots_tighten_the_margin():
    qc = _ghz(3)
    a = DerivedAnchor()
    low = a.bounds(qc, 0.02, 0.9, n_shots=256)["lower"]
    high = a.bounds(qc, 0.02, 0.9, n_shots=8192)["lower"]
    assert high > low


# ------------------------------------------------------ UniversalVerifier

@pytest.fixture(scope="module")
def verifier():
    from src.qfa_verify.engine import UniversalVerifier
    return UniversalVerifier(backend_name="fake_brisbane", seed=7)


def _ghz_measured():
    qc = QuantumCircuit(3, 3)
    qc.h(0)
    qc.cx(0, 1)
    qc.cx(1, 2)
    qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def test_ideal_metric_uses_spec_target(verifier):
    qc = _ghz_measured()
    p, u = verifier._ideal_metric(qc, "parity", ["000", "111"])
    assert p == pytest.approx(1.0)
    assert u == pytest.approx(2 / 8)
    p, _ = verifier._ideal_metric(qc, "probability", "111")
    assert p == pytest.approx(0.5)


def test_target_width_is_validated(verifier):
    with pytest.raises(ValueError):
        verifier.verify(_ghz_measured(), "F(prob(|11>) > 0.5)")


def _ghz_missing_cx():
    # GHZ with the second CNOT dropped: noiseless parity mass on 000/111 is 0.5.
    qc = QuantumCircuit(3, 3)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1, 2], [0, 1, 2])
    return qc


GHZ_SPEC = "F(prob(|000>) + prob(|111>) > 0.9)"


def test_verify_takes_p_ideal_from_spec_by_default(verifier):
    r = verifier.verify(_ghz_measured(), GHZ_SPEC, metric_type="parity")
    d = r["anchor_details"]
    assert r["anchor_method"] == "derived"
    assert d["p_ideal_source"] == "spec"
    assert d["p_ideal"] == pytest.approx(0.9)
    assert d["bound"] == "lower"
    assert r["threshold"] == pytest.approx(d["lower"])
    assert d["ideal_check"]["satisfies_spec"] is True
    assert r["verdict"] == "pass"


def test_anchor_does_not_adapt_to_the_bug(verifier):
    # The anchor must be the same whether the circuit is correct or faulty:
    # p_ideal never comes from the circuit under test.
    good = verifier.verify(_ghz_measured(), GHZ_SPEC, metric_type="parity")
    bad = verifier.verify(_ghz_missing_cx(), GHZ_SPEC, metric_type="parity")
    assert bad["anchor_details"]["p_ideal"] == good["anchor_details"]["p_ideal"]
    assert bad["anchor_details"]["ideal_check"]["satisfies_spec"] is False
    assert bad["anchor_details"]["ideal_check"]["p_ideal_self"] == pytest.approx(0.5)
    assert bad["verdict"] == "fail"


def test_reference_circuit_sets_p_ideal(verifier):
    r = verifier.verify(_ghz_missing_cx(), GHZ_SPEC, metric_type="parity",
                        reference_circuit=_ghz_measured())
    d = r["anchor_details"]
    assert d["p_ideal_source"] == "reference"
    assert d["p_ideal"] == pytest.approx(1.0)
    assert r["verdict"] == "fail"


def test_less_than_spec_uses_upper_bound(verifier):
    r = verifier.verify(_ghz_measured(), "G(prob(|010>) < 0.05)")
    d = r["anchor_details"]
    assert d["bound"] == "upper"
    assert d["p_ideal"] == pytest.approx(0.05)
    assert d["p_uniform"] == pytest.approx(1 / 8)
    assert r["threshold"] == pytest.approx(d["upper"])
    assert r["threshold"] > d["expected_upper"]
    assert d["ideal_check"]["p_ideal_self"] == pytest.approx(0.0)
    assert r["verdict"] == "pass"


def test_seeded_runs_are_reproducible():
    from src.qfa_verify.engine import UniversalVerifier
    spec = GHZ_SPEC
    a = UniversalVerifier(seed=11).verify(_ghz_measured(), spec, metric_type="parity")
    b = UniversalVerifier(seed=11).verify(_ghz_measured(), spec, metric_type="parity")
    assert a["calibration_loss"] == b["calibration_loss"]
    assert a["threshold"] == b["threshold"]
    assert a["metric_value"] == b["metric_value"]


def test_legacy_anchor_still_available():
    from src.qfa_verify.engine import UniversalVerifier
    r = UniversalVerifier(seed=3, anchor="legacy").verify(
        _ghz_measured(), GHZ_SPEC, metric_type="parity")
    assert r["anchor_method"] == "legacy"
    assert r["threshold"] >= 0.10
