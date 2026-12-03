"""Unit tests for the evaluation statistics and the rigorous protocol's oracle."""
import numpy as np
import pytest

from qfa_verify.experiments import statistics as S
from qfa_verify.experiments.rigorous import build_suite, ideal_distribution, metric


def test_wilson_known_values():
    lo, hi = S.wilson_ci(12, 18)
    assert lo == pytest.approx(0.4375, abs=1e-3)
    assert hi == pytest.approx(0.8372, abs=1e-3)
    assert S.wilson_ci(0, 6)[0] == 0.0


def test_clopper_pearson_zero_events():
    lo, hi = S.clopper_pearson_ci(0, 6)
    assert lo == 0.0
    assert hi == pytest.approx(1 - 0.025 ** (1 / 6), abs=1e-9)  # rule of 3 cousin


def test_metrics_from_confusion():
    m = S.metrics_from_confusion({"tp": 12, "fp": 0, "fn": 6, "tn": 6})
    assert m["recall"] == pytest.approx(2 / 3)
    assert m["precision"] == 1.0
    assert m["false_failure_rate"] == 0.0
    assert m["f1"] == pytest.approx(0.8)


def _table(fail_rates, buggy, runs=10):
    names = [f"c{i}" for i in range(len(fail_rates))]
    nf = np.array([int(round(r * runs)) for r in fail_rates])
    return S.CircuitTable(names, np.array(buggy), nf, np.full(len(names), runs))


def test_cluster_bootstrap_contains_point_and_is_wide_for_few_circuits():
    t = _table([1, 1, 1, 0, 0, 0, 0, 0], [True] * 6 + [False] * 2)
    res = S.cluster_bootstrap(t, B=2000, seed=1)
    lo, hi = res["recall"]["ci"]
    assert lo <= 0.5 <= hi
    assert hi - lo > 0.3  # 6 buggy circuits cannot give a tight interval


def test_more_runs_do_not_shrink_circuit_level_interval():
    a = S.circuit_level_summary(_table([1] * 12 + [0] * 6 + [0] * 6, [True] * 18 + [False] * 6, runs=10))
    b = S.circuit_level_summary(_table([1] * 12 + [0] * 6 + [0] * 6, [True] * 18 + [False] * 6, runs=1000))
    assert a["recall"]["exact"] == b["recall"]["exact"]


def test_exact_mcnemar_and_paired_diff():
    buggy = [True] * 6 + [False] * 2
    a = _table([1, 1, 1, 1, 1, 1, 0, 0], buggy)
    b = _table([0, 0, 0, 0, 0, 0, 0, 0], buggy)
    m = S.exact_mcnemar(a, b)
    assert m["a_only_correct"] == 6 and m["b_only_correct"] == 0
    assert m["p_value"] == pytest.approx(2 * 0.5 ** 6)
    d = S.paired_bootstrap_diff(a, b, B=500)
    assert d["recall"]["estimate"] == 1.0
    assert d["recall"]["ci"][0] == 1.0


def test_holm():
    adj = S.holm_adjust({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj["a"] == pytest.approx(0.03)
    assert adj["c"] == pytest.approx(0.06)
    assert adj["b"] == pytest.approx(0.06)


def test_ideal_oracle_matches_known_outputs():
    circuits, spec = build_suite()
    assert spec["grover_correct"]["targets"] == ["11"]
    assert spec["grover_correct"]["p_ideal"] == pytest.approx(1.0)
    assert spec["dj_correct"]["targets"] == ["11"]          # balanced oracle
    assert spec["ghz_correct"]["targets"] == ["000000", "111111"]
    # BV measures the 4 data qubits into 4 classical bits (ancilla unmeasured)
    assert spec["bv_correct"]["targets"] == ["0101"]
    assert spec["bv_correct"]["p_ideal"] == pytest.approx(1.0)
    undetectable = sorted(k for k, v in spec.items() if not v["detectable"])
    assert undetectable == ["ghz_decoherence", "qft_missing_swap", "qft_wrong_phase"]
    # chain-CNOT GHZ prepares the same state: an equivalent mutant, not a bug
    assert spec["ghz_wrong_entanglement"]["mutant_class"] == "equivalent"
    assert not spec["ghz_wrong_entanglement"]["is_buggy"]


def test_ideal_distribution_sums_to_one():
    circuits, _ = build_suite()
    for name, qc in circuits.items():
        assert sum(ideal_distribution(qc).values()) == pytest.approx(1.0), name


def test_metric_ignores_register_spaces():
    assert metric({"0 11": 30, "0 00": 70}, ["011"]) == pytest.approx(0.3)
