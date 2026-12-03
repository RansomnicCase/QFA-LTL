"""The noise-adapted cut-point preserves the spec predicate under the
global depolarizing model and moves on the side that protects correct runs."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pytest

from src.qfa_verify.thresholds import noise_adapted_cutpoint, probe_fidelity


def observed(p, f, n_targets, n_bits):
    return f * p + (1 - f) * n_targets / 2 ** n_bits


@pytest.mark.parametrize("f", [1.0, 0.9, 0.5, 0.1])
@pytest.mark.parametrize("t", [0.05, 0.4, 0.9])
def test_predicate_preserved_without_sampling_noise(f, t):
    # With infinite shots (margin -> 0) the cut-point is exactly q_t.
    cut = noise_adapted_cutpoint(t, '>', f, 2, 4, n_shots=10**12, z=0.0)
    for p in np.linspace(0, 1, 101):
        assert (p > t) == (observed(p, f, 2, 4) > cut + 1e-12) or abs(p - t) < 1e-9


def test_margin_side_protects_correct_runs():
    up = noise_adapted_cutpoint(0.1, '<', 0.9, 1, 2, 512)
    down = noise_adapted_cutpoint(0.1, '>', 0.9, 1, 2, 512)
    q_t = 0.9 * 0.1 + 0.1 * 0.25
    assert down < q_t < up


def test_uniform_backflow_matters_for_uniform_circuits():
    # QFT on |0000>: ideal mass 1/16 on any single target. At f = 0.5 the
    # observed mass is still 1/16, so a spec t = 0.05 must keep passing.
    cut = noise_adapted_cutpoint(0.05, '>', 0.5, 1, 4, n_shots=10**12, z=0.0)
    assert observed(1 / 16, 0.5, 1, 4) > cut


def test_probe_fidelity_monotone():
    assert probe_fidelity(10, 4, 0.01, 0.02) < probe_fidelity(5, 4, 0.01, 0.02)
    assert probe_fidelity(0, 0, 0.5, 0.5) == 1.0
