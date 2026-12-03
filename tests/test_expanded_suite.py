"""Ground-truth checks for the expanded benchmark suite."""
import pytest

from qfa_verify.experiments.expanded_suite import (_adder2, _qpe, apply_mutation,
                                                   build_expanded_circuits, classify,
                                                   generated_programs)
from qfa_verify.experiments.rigorous import build_suite, ideal_distribution, tvd


@pytest.fixture(scope="module")
def suite():
    return build_expanded_circuits()


def test_suite_size_and_classes(suite):
    circuits, meta = suite
    classes = [m["mutant_class"] for m in meta.values()]
    assert classes.count("correct") == 37
    assert len(circuits) == 37 + 18 + 5 * 31
    assert classes.count("logic") >= 100


def test_program_ids_have_no_underscore():
    for pid in generated_programs():
        assert "_" not in pid


@pytest.mark.parametrize("pid,expected", [
    ("qpe3-k1", "001"), ("qpe3-k6", "110"), ("qpe4-k11", "1011"),
    ("add-1p2", "11"), ("add-2p3", "01"), ("add-3p1", "00"),
    ("bv-s110101", "110101"), ("dj3-bal101", "101"), ("dj3-const1", "000"),
    ("dj4-const0", "0000"), ("grover2q-m01", "01"),
])
def test_correct_programs_are_deterministic(pid, expected):
    _, qc = generated_programs()[pid]
    d = ideal_distribution(qc)
    assert d.get(expected, 0) == pytest.approx(1.0, abs=1e-9)


def test_grover3q_success():
    _, qc = generated_programs()["grover3q-m110"]
    assert ideal_distribution(qc)["110"] == pytest.approx(0.9453, abs=1e-3)


def test_labels_match_exact_tvd(suite):
    circuits, meta = suite
    for name, m in meta.items():
        if m["origin"] != "generated" or m["mutant_class"] == "correct":
            continue
        ref = circuits[f"{m['program']}_correct"]
        d = tvd(ideal_distribution(circuits[name]), ideal_distribution(ref))
        assert classify(circuits[name], ref, d) == m["mutant_class"], name


def test_swapping_cz_is_equivalent():
    import numpy as np
    _, qc = generated_programs()["grover2q-m00"]
    rng = np.random.default_rng(0)
    for _ in range(50):
        res = apply_mutation(qc, "swap_ct", rng)
        mqc, desc = res
        if "cz" in desc:
            assert classify(mqc, qc, 0.0) == "equivalent"
            return
    pytest.fail("no cz swap drawn")


def test_spec_excludes_equivalent_from_bugs():
    _, spec = build_suite("expanded")
    for v in spec.values():
        if v["mutant_class"] == "equivalent":
            assert not v["is_buggy"] and not v["is_correct"]
        if v["mutant_class"] == "logic":
            assert v["is_buggy"] and v["detectable"]
        if v["mutant_class"] == "invisible":
            assert v["is_buggy"] and not v["detectable"]


def test_generation_is_reproducible():
    a, ma = build_expanded_circuits()
    b, mb = build_expanded_circuits()
    assert [m["mutation"] for m in ma.values()] == [m["mutation"] for m in mb.values()]
