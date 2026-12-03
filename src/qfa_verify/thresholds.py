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

    def compute_threshold(self, algo, metric_values, circuit=None, noise_estimate=None,
                          p_ideal: Optional[float] = None, n_shots: int = 1024):
        if circuit is None or noise_estimate is None or p_ideal is None:
            return 0.15
        n_2q = count_2q_gates(circuit)
        width = circuit.num_qubits
        effective_volume = n_2q + (width * 0.1)
        error_rate = max(0.001, noise_estimate)
        expected = p_ideal * ((1.0 - error_rate) ** effective_volume)

        # Wilson statistical margin on the expected success rate
        n = max(1, n_shots)
        z = self.z
        p = max(0.001, expected)
        denom = 1 + z**2 / n
        center = (p + z**2 / (2*n)) / denom
        margin = (z / denom) * np.sqrt(p*(1-p)/n + z**2/(4*n**2))
        threshold = expected - margin
        return max(self.min_floor, threshold)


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
}


def get_strategy(name: str, **kwargs) -> ThresholdStrategy:
    """Get a threshold strategy by name."""
    if name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {name}. Available: {list(STRATEGIES.keys())}")
    return STRATEGIES[name](**kwargs)
