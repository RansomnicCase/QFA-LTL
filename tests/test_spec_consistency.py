"""Ground-truth consistency of the benchmark suite (ideal statevector).

Every correct circuit must satisfy its own LTL spec; every faulty circuit
must violate it, unless the fault is measurement-invisible (TVD = 0 from
the correct circuit), in which case no computational-basis oracle can
detect it and the suite must declare it as such.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

from src.qfa_verify.experiments.benchmarks import BenchmarkSuite
from src.qfa_verify.experiments.ideal import (
    ideal_distribution, ideal_spec_holds, spec_targets, total_variation)

SUITE = BenchmarkSuite()
CORRECT = {c['name'].split('_')[0]: c['circuit'] for c in SUITE.circuits if c['type'] == 'correct'}


@pytest.mark.parametrize("item", SUITE.circuits, ids=lambda c: c['name'])
def test_spec_matches_label(item):
    name = item['name']
    holds = ideal_spec_holds(item['circuit'], item['ltl_spec'])
    if item['type'] == 'correct':
        assert holds, f"{name} violates its own spec {item['ltl_spec']}"
    elif name in BenchmarkSuite.MEASUREMENT_INVISIBLE:
        assert holds, f"{name} is declared invisible but its spec catches it"
    else:
        assert not holds, f"{name} is a fault but satisfies {item['ltl_spec']}"


@pytest.mark.parametrize("item", [c for c in SUITE.circuits if c['type'] == 'buggy'],
                         ids=lambda c: c['name'])
def test_invisible_set_is_exactly_tvd_zero(item):
    alg = item['name'].split('_')[0]
    tvd = total_variation(ideal_distribution(item['circuit']),
                          ideal_distribution(CORRECT[alg]))
    invisible = item['name'] in BenchmarkSuite.MEASUREMENT_INVISIBLE
    assert (tvd < 1e-9) == invisible, f"{item['name']}: TVD={tvd:.3f}"


@pytest.mark.parametrize("item", SUITE.circuits, ids=lambda c: c['name'])
def test_spec_bases_have_measured_width(item):
    width = len(next(iter(ideal_distribution(item['circuit']))))
    for b in spec_targets(item['ltl_spec'])['bases']:
        assert len(b) == width, f"{item['name']}: |{b}> vs {width} measured bits"
