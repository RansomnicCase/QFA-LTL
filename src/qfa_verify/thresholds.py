"""
Pluggable threshold strategies for Phase 1.

Each strategy computes a pass/fail threshold for a given algorithm class.
The verdict is uniform: pass iff metric_value > threshold (higher-is-better).

Strategies:
- AdaptiveZKC: volume-based anchor from ZKC probe (the proposed method)
- FixedThreshold: static 0.15 (naive baseline)
- HoeffdingBound: classical concentration inequality
- WilsonBound: Wilson score interval (statistical baseline)
- NoZKC: ablation — adaptive anchor with fixed ε=0.005 (no probe benefit)
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import numpy as np
from collections import defaultdict

# All two-qubit gate names that contribute to circuit volume.
TWO_QUBIT_GATES = ['cx', 'cz', 'ecr', 'ccx', 'cp', 'rzz', 'swap', 'iswap', 'csx', 'ch']


def count_2q_gates(circuit) -> int:
    """Count two-qubit gates in a circuit (handles count_ops dict or circuit)."""
    if hasattr(circuit, 'count_ops'):
        ops = circuit.count_ops()
    else:
        ops = circuit
    return sum(ops.get(g, 0) for g in TWO_QUBIT_GATES)


class ThresholdStrategy(ABC):
    """Base class for threshold computation strategies."""

    name: str = "base"

    @abstractmethod
    def compute_threshold(self, algo: str, metric_values: List[float],
                          circuit=None, noise_estimate: Optional[float] = None) -> float:
        """Compute threshold for an algorithm class.

        Args:
            algo: algorithm name (e.g., 'ghz')
            metric_values: list of metric values from correct circuits in calibration set
            circuit: a representative circuit (for volume-based strategies)
            noise_estimate: ZKC probe loss ε (for probe-based strategies)
        Returns:
            float: the threshold
        """
        pass


class AdaptiveZKC(ThresholdStrategy):
    """Volume-based adaptive anchor from ZKC probe (proposed method)."""

    name = "adaptive_zkc"

    def __init__(self, floor: float = 0.10, scale: float = 0.98):
        self.floor = floor
        self.scale = scale

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None):
        if circuit is None or noise_estimate is None:
            return 0.15  # fallback
        n_2q = count_2q_gates(circuit)
        width = circuit.num_qubits
        effective_volume = n_2q + (width * 0.1)
        error_rate = max(0.001, noise_estimate)
        anchor = ((1.0 - error_rate) ** effective_volume) * self.scale
        return max(self.floor, anchor)


class FixedThreshold(ThresholdStrategy):
    """Static threshold baseline."""

    name = "fixed"

    def __init__(self, threshold: float = 0.15):
        self.threshold = threshold

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None):
        return self.threshold


class HoeffdingBound(ThresholdStrategy):
    """Hoeffding concentration inequality threshold.

    With probability >= 1-delta, the true mean is within epsilon of the sample mean.
    Threshold = mean - epsilon, where epsilon = sqrt(ln(1/delta) / (2n)).
    """

    name = "hoeffding"

    def __init__(self, delta: float = 0.05):
        self.delta = delta

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None):
        if not metric_values:
            return 0.15
        n = len(metric_values)
        mean = np.mean(metric_values)
        epsilon = np.sqrt(np.log(1.0 / self.delta) / (2.0 * n))
        return max(0.05, mean - epsilon)


class WilsonBound(ThresholdStrategy):
    """Wilson score interval lower bound.

    Conservative binomial confidence bound on the success probability.
    """

    name = "wilson"

    def __init__(self, z: float = 1.96):
        self.z = z

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None):
        if not metric_values:
            return 0.15
        n = len(metric_values)
        p_hat = np.mean(metric_values)
        z = self.z
        denom = 1 + z**2 / n
        center = (p_hat + z**2 / (2*n)) / denom
        margin = (z / denom) * np.sqrt(p_hat*(1-p_hat)/n + z**2/(4*n**2))
        return max(0.05, center - margin)


class NoZKC(ThresholdStrategy):
    """Ablation: adaptive anchor with fixed ε=0.005 (no probe benefit).

    Tests whether the ZKC probe itself adds value beyond blind volume scaling.
    """

    name = "no_zkc"

    def __init__(self, floor: float = 0.10, scale: float = 0.98, fixed_epsilon: float = 0.005):
        self.floor = floor
        self.scale = scale
        self.fixed_epsilon = fixed_epsilon

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None):
        if circuit is None:
            return 0.15
        n_2q = count_2q_gates(circuit)
        width = circuit.num_qubits
        effective_volume = n_2q + (width * 0.1)
        error_rate = self.fixed_epsilon
        anchor = ((1.0 - error_rate) ** effective_volume) * self.scale
        return max(self.floor, anchor)


class DerivedAnchor(ThresholdStrategy):
    """Principled anchor derived from the noise model (WS-1).

    threshold = p_ideal x (1 - epsilon)^V - Wilson_margin

    - p_ideal: ideal probability of the target state(s), computed by the
      exact circuit compiler (no peeking at noisy runs)
    - epsilon: ZKC probe loss on the mapped qubits
    - V: gate volume (n_2q + 0.1 x width)
    - Wilson margin: lower bound of the 95% CI on observing the expected
      success rate, given the shot budget

    This is the honest form of the old heuristic: the old formula assumed
    p_ideal = 1, which is why it false-failed uniform-output circuits
    (QFT, QAOA). Derivation: under a per-gate depolarizing model, the
    target probability decays as (1-eps)^V; the observed success rate is a
    binomial sample of q = p_ideal x (1-eps)^V; a run whose measured rate
    falls below the Wilson lower bound of q is statistically suspicious.
    """

    name = "derived"

    def __init__(self, z: float = 1.96, min_floor: float = 0.01):
        self.z = z
        self.min_floor = min_floor

    def _wilson_margin(self, expected: float, n_shots: int) -> float:
        """Wilson half-width for a binomial rate `expected` over `n_shots`."""
        n = max(1, n_shots)
        z = self.z
        p = max(0.001, expected)
        denom = 1 + z**2 / n
        return float((z / denom) * np.sqrt(p*(1-p)/n + z**2/(4*n**2)))

    def bounds(self, circuit, noise_estimate: float, p_ideal: float, n_shots: int = 1024,
               p_uniform: Optional[float] = None) -> Dict[str, float]:
        """All intermediate quantities of the anchor, for reporting.

        Returns survival f = (1-eps)^V, expected = p_ideal * f, the Wilson
        margin, the lower threshold (used for '>' predicates; identical to
        compute_threshold) and an upper threshold for '<' predicates.

        The upper threshold bounds a quantity that noise pushes *up* (e.g.
        a forbidden state's probability). Under the same depolarizing model
        the outcome distribution is f * P_ideal + (1-f) * Uniform, so the
        noisy expected value is p_ideal * f + p_uniform * (1-f), where
        p_uniform is the metric's value on the fully depolarized
        distribution. A run above its Wilson upper bound is suspicious.
        """
        n_2q = count_2q_gates(circuit)
        width = circuit.num_qubits
        effective_volume = n_2q + (width * 0.1)
        error_rate = max(0.001, noise_estimate)
        survival = (1.0 - error_rate) ** effective_volume
        expected = p_ideal * survival
        margin = self._wilson_margin(expected, n_shots)
        lower = max(self.min_floor, expected - margin)

        out = {
            "n_2q": int(n_2q),
            "width": int(width),
            "effective_volume": float(effective_volume),
            "error_rate": float(error_rate),
            "survival": float(survival),
            "p_ideal": float(p_ideal),
            "expected": float(expected),
            "margin": float(margin),
            "n_shots": int(n_shots),
            "z": float(self.z),
            "lower": float(lower),
        }
        if p_uniform is not None:
            expected_upper = p_ideal * survival + p_uniform * (1.0 - survival)
            margin_upper = self._wilson_margin(expected_upper, n_shots)
            out.update({
                "p_uniform": float(p_uniform),
                "expected_upper": float(expected_upper),
                "margin_upper": float(margin_upper),
                "upper": float(min(1.0, expected_upper + margin_upper)),
            })
        return out

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None,
                          p_ideal: Optional[float] = None, n_shots: int = 1024):
        if circuit is None or noise_estimate is None or p_ideal is None:
            return 0.15
        return self.bounds(circuit, noise_estimate, p_ideal, n_shots)["lower"]


# ---------------------------------------------------------------------------
# Spec-driven, noise-adapted cut-point
# ---------------------------------------------------------------------------

def depolarized_fidelity(circuit, noise_estimate: float) -> float:
    """Survival fraction f = (1 - eps)^V under the per-gate depolarizing model,
    with V = #2q gates + 0.1 * width (same volume as the other anchors)."""
    n_2q = count_2q_gates(circuit)
    width = circuit.num_qubits
    volume = n_2q + 0.1 * width
    eps = min(0.999, max(0.0, float(noise_estimate)))
    return (1.0 - eps) ** volume


def probe_fidelity(n_2q: int, n_bits: int, gate_error: float, readout_error: float) -> float:
    """Survival fraction from a differential probe: f = (1-e_g)^{#2q} * (1-r)^{n_bits}.

    Unlike depolarized_fidelity, the probe loss is NOT treated as a per-gate
    error. A single Bell probe's loss bundles one 2q gate with two readouts;
    on IBM devices readout dominates, so (1-eps)^V with eps = Bell loss is far
    too pessimistic and makes '>' cut-points too lenient. The differential
    probe (1 vs 3 CNOTs) separates the two: see SpecDrivenEvaluator.probe.
    """
    e_g = min(0.999, max(0.0, gate_error))
    r = min(0.999, max(0.0, readout_error))
    return (1.0 - e_g) ** n_2q * (1.0 - r) ** n_bits


def noise_adapted_cutpoint(spec_threshold: float, comparison: str, fidelity: float,
                           n_targets: int, n_bits: int, n_shots: int,
                           z: float = 1.645) -> float:
    """Map an ideal-world spec cut-point t to the cut-point an observed
    frequency must clear on a noisy device.

    Model (global depolarizing channel with survival fraction f): the
    observed target mass is q = f * p + (1 - f) * u, where p is the ideal
    target mass and u = |T| / 2^n is the mass the maximally mixed state puts
    on the target set T. Because q is strictly increasing in p for f > 0,

        p > t  <=>  q > q_t,   with  q_t = f * t + (1 - f) * u,

    so the spec's predicate is preserved exactly under the model, for both
    directions of comparison. A one-sided normal margin z * sqrt(q_t(1-q_t)/n)
    (plus a 1/(2n) continuity term) is then applied on the side that protects
    correct circuits: for '>' / '>=' the cut-point moves down, for '<' / '<='
    it moves up. With z = 1.645 a circuit sitting exactly on the boundary is
    false-failed with probability at most about 5% per decision.
    """
    f = min(1.0, max(0.0, float(fidelity)))
    u = n_targets / float(2 ** n_bits)
    q_t = f * spec_threshold + (1.0 - f) * u
    n = max(1, int(n_shots))
    p = min(1.0 - 1e-9, max(1e-9, q_t))
    margin = z * np.sqrt(p * (1.0 - p) / n) + 0.5 / n
    if comparison in ('>', '>='):
        return max(0.0, q_t - margin)
    if comparison in ('<', '<='):
        return min(1.0, q_t + margin)
    raise ValueError(f"Unsupported comparison for a cut-point: {comparison}")


class SpecCutpoint(ThresholdStrategy):
    """Spec-driven cut-point (uses the spec's own threshold, not p_ideal).

    Needs the spec threshold, comparison, number of target bases, number of
    measured bits and the shot count of the window being decided.
    """

    name = "spec_cutpoint"

    def __init__(self, z: float = 1.645):
        self.z = z

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None,
                          spec_threshold: Optional[float] = None, comparison: str = '>',
                          n_targets: int = 1, n_bits: Optional[int] = None,
                          n_shots: int = 1024, **_):
        if circuit is None or noise_estimate is None or spec_threshold is None:
            raise ValueError("SpecCutpoint needs circuit, noise_estimate and spec_threshold")
        bits = n_bits if n_bits is not None else circuit.num_clbits or circuit.num_qubits
        f = depolarized_fidelity(circuit, noise_estimate)
        return noise_adapted_cutpoint(spec_threshold, comparison, f, n_targets, bits,
                                      n_shots, self.z)


class DerivedAnchorRobust(DerivedAnchor):
    """Derived anchor with an explicit false-FAIL guarantee.

    DerivedAnchor treats the probe loss eps as exact, but eps is itself a
    binomial estimate (4096 probe shots). Raised to the power V, its sampling
    error moves the expected success rate by about V * SE(eps) * p_ideal,
    which for V ~ 15 is as large as the shot margin itself. This strategy
    accounts for both sources of randomness and splits the error budget:

      1. eps_U  = one-sided (1 - alpha/2) Wilson upper bound on eps from the
                  probe's n_probe shots.
      2. q_L    = p_ideal * (1 - eps_U)^V, a lower bound on the success rate
                  of a correct circuit under the anchor's noise model.
      3. k      = smallest count with P[Binom(n, q_L) < k] <= alpha/2
                  (exact binomial quantile, no normal approximation).
      4. threshold = (k - 0.5) / n, so "pass iff metric > threshold" and
                  "pass iff metric >= threshold" give the same verdict.

    Guarantee (union bound): if the circuit is correct and its true success
    rate is at least p_ideal * (1 - eps)^V, then P(false FAIL) <= alpha.
    The guarantee is conditional on that noise model; it says nothing about
    how good the model is (see the ε-per-gate caveat in the paper).
    """

    name = "derived_robust"

    def __init__(self, alpha: float = 0.05, probe_shots: int = 4096, min_floor: float = 0.0):
        from scipy.stats import norm
        super().__init__(z=float(norm.ppf(1 - alpha / 2)), min_floor=min_floor)
        self.alpha = alpha
        self.probe_shots = probe_shots

    @staticmethod
    def _wilson_upper(p_hat: float, n: int, z: float) -> float:
        denom = 1 + z**2 / n
        center = (p_hat + z**2 / (2 * n)) / denom
        half = (z / denom) * np.sqrt(p_hat * (1 - p_hat) / n + z**2 / (4 * n**2))
        return float(min(1.0, center + half))

    def explain(self, circuit, noise_estimate: float, p_ideal: float, n_shots: int = 1024) -> Dict:
        from scipy.stats import binom
        n_2q = count_2q_gates(circuit)
        volume = n_2q + 0.1 * circuit.num_qubits
        eps_hat = float(min(1.0, max(0.0, noise_estimate)))
        eps_u = self._wilson_upper(eps_hat, self.probe_shots, self.z)
        q_point = p_ideal * (1.0 - eps_hat) ** volume
        q_low = p_ideal * (1.0 - eps_u) ** volume
        n = max(1, int(n_shots))
        a_run = self.alpha / 2
        # Smallest k with P[X <= k-1] <= a_run, i.e. reject (FAIL) iff X < k.
        k = int(binom.ppf(a_run, n, q_low))
        if binom.cdf(k, n, q_low) <= a_run:  # ppf returns the first k with cdf >= a
            k += 1
        threshold = (k - 0.5) / n  # k = 0 -> never FAIL
        if self.min_floor > 0:
            threshold = max(self.min_floor, threshold)
        return {
            "effective_volume": float(volume), "eps_hat": eps_hat, "eps_upper": eps_u,
            "expected_point": float(q_point), "expected_lower": float(q_low),
            "n_shots": n, "alpha": self.alpha, "alpha_probe": self.alpha / 2,
            "alpha_run": a_run, "fail_below_count": k, "threshold": float(threshold),
        }

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None,
                          p_ideal: Optional[float] = None, n_shots: int = 1024):
        if circuit is None or noise_estimate is None or p_ideal is None:
            return 0.15
        return self.explain(circuit, noise_estimate, p_ideal, n_shots)["threshold"]


# Registry
STRATEGIES = {
    "adaptive_zkc": AdaptiveZKC,
    "derived": DerivedAnchor,
    "derived_robust": DerivedAnchorRobust,
    "fixed": FixedThreshold,
    "hoeffding": HoeffdingBound,
    "wilson": WilsonBound,
    "no_zkc": NoZKC,
    "spec_cutpoint": SpecCutpoint,
}


def get_strategy(name: str, **kwargs) -> ThresholdStrategy:
    """Get a threshold strategy by name."""
    if name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {name}. Available: {list(STRATEGIES.keys())}")
    return STRATEGIES[name](**kwargs)
