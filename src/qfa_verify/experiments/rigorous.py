"""
Rigorous benchmark protocol for the 24-circuit suite.

Differences from SafetyOrchestrator.run_full_suite (kept for backwards
compatibility):

1. Targets come from the ideal (noiseless) statevector of each correct
   circuit, not from the top state of noisy runs, so no test data leaks into
   the oracle.
2. Each seed is simulated once and every strategy is scored on the same
   counts, so strategy comparisons are properly paired.
3. Transpiler and simulator are seeded per (seed, circuit, rep), so runs are
   reproducible and repetitions are independent.
4. Data-driven baselines (Hoeffding, Wilson, golden reference) are calibrated
   on separate, held-out calibration seeds, never on the runs they judge.
5. The derived anchor receives the actual shot count for its Wilson margin.
6. Each fault is labelled detectable / undetectable by the total-variation
   distance between its ideal output distribution and the correct one, so
   recall can be reported on the detectable subset as well.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .benchmarks import BenchmarkSuite
from ..thresholds import (AdaptiveZKC, DerivedAnchor, FixedThreshold, NoZKC,
                          count_2q_gates)

TVD_DETECTABLE = 1e-6


# --------------------------------------------------------------------------
# Ideal oracle
# --------------------------------------------------------------------------

def ideal_distribution(circuit) -> Dict[str, float]:
    """Exact outcome distribution, keyed like Qiskit counts (clbit 0 rightmost)."""
    from qiskit.quantum_info import Statevector

    measure_map: Dict[int, int] = {}
    for instr in circuit.data:
        if instr.operation.name == "measure":
            q = circuit.find_bit(instr.qubits[0]).index
            c = circuit.find_bit(instr.clbits[0]).index
            measure_map[c] = q
    clbits = sorted(measure_map)
    qargs = [measure_map[c] for c in clbits]
    sv = Statevector.from_instruction(circuit.remove_final_measurements(inplace=False))
    probs = sv.probabilities_dict(qargs=qargs)  # key: qargs[0] is rightmost
    width = circuit.num_clbits
    out: Dict[str, float] = {}
    for key, p in probs.items():
        if p < 1e-12:
            continue
        bits = ["0"] * width
        for i, c in enumerate(clbits):
            bits[width - 1 - c] = key[len(key) - 1 - i]
        k = "".join(bits)
        out[k] = out.get(k, 0.0) + float(p)
    return out


def select_targets(algo: str, dist: Dict[str, float]) -> List[str]:
    """Target states from the ideal distribution (deterministic tie-break)."""
    ranked = sorted(dist, key=lambda k: (-round(dist[k], 12), k))
    if algo == "ghz":
        n = len(ranked[0])
        return ["0" * n, "1" * n]
    if algo == "qaoa":
        return ranked[:2]
    return ranked[:1]


def tvd(p: Dict[str, float], q: Dict[str, float]) -> float:
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def build_suite():
    """Return (circuits, spec) where spec holds per-circuit oracle metadata."""
    circuits = BenchmarkSuite.generate_all()
    ideal = {name: ideal_distribution(qc) for name, qc in circuits.items()}
    spec = {}
    algos = sorted({n.split("_")[0] for n in circuits})
    targets = {}
    for a in algos:
        targets[a] = select_targets(a, ideal[f"{a}_correct"])
    for name, qc in circuits.items():
        a = name.split("_")[0]
        is_buggy = not name.endswith("_correct")
        t = targets[a]
        d = tvd(ideal[name], ideal[f"{a}_correct"])
        spec[name] = {
            "algo": a,
            "is_buggy": is_buggy,
            "targets": t,
            "p_ideal": sum(ideal[name].get(s, 0.0) for s in t),
            "tvd_from_correct": d,
            "detectable": (not is_buggy) or d > TVD_DETECTABLE,
            "n_2q": count_2q_gates(qc),
            "width": qc.num_qubits,
        }
    return circuits, spec


def metric(counts: Dict[str, int], targets: Sequence[str]) -> float:
    clean = {k.replace(" ", ""): v for k, v in counts.items()}
    total = sum(clean.values())
    return sum(clean.get(t, 0) for t in targets) / total if total else 0.0


# --------------------------------------------------------------------------
# Simulation (one seed)
# --------------------------------------------------------------------------

def _sub_seed(*parts: int) -> int:
    return int(np.random.SeedSequence([int(p) for p in parts]).generate_state(1)[0])


def _backend(name: str):
    from qiskit_ibm_runtime.fake_provider import FakeBrisbane, FakeSherbrooke
    return {"fake_brisbane": FakeBrisbane, "fake_sherbrooke": FakeSherbrooke}[name]()


def zkc_probe(sim, backend, seed: int, shots: int = 4096) -> float:
    """Bell-state ZKC probe on physical qubits (0, 1); returns eps = 1 - fidelity."""
    from qiskit import QuantumCircuit, transpile
    qc = QuantumCircuit(2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure_all()
    tq = transpile(qc, backend, initial_layout=[0, 1], seed_transpiler=_sub_seed(seed, 999, 0))
    counts = sim.run(tq, shots=shots, seed_simulator=_sub_seed(seed, 999, 1)).result().get_counts()
    clean = {k.replace(" ", ""): v for k, v in counts.items()}
    fid = (clean.get("00", 0) + clean.get("11", 0)) / shots
    return float(max(0.001, 1.0 - fid))


def simulate_seed(args) -> dict:
    """Worker: run every circuit `reps` times for each shot budget under one seed."""
    seed, shots_list, reps, backend_name, only_correct = args
    from qiskit import transpile
    from qiskit_aer import AerSimulator

    circuits, spec = build_suite()
    backend = _backend(backend_name)
    sim = AerSimulator.from_backend(backend)
    eps = zkc_probe(sim, backend, seed)
    runs = []
    for ci, (name, qc) in enumerate(sorted(circuits.items())):
        if only_correct and spec[name]["is_buggy"]:
            continue
        for rep in range(reps):
            tq = transpile(qc, sim, seed_transpiler=_sub_seed(seed, ci, rep, 0))
            for shots in shots_list:
                res = sim.run(tq, shots=shots,
                              seed_simulator=_sub_seed(seed, ci, rep, shots)).result()
                runs.append({"seed": seed, "circuit": name, "rep": rep, "shots": shots,
                             "metric": metric(res.get_counts(), spec[name]["targets"])})
    return {"seed": seed, "eps": eps, "runs": runs}


# --------------------------------------------------------------------------
# Threshold strategies
# --------------------------------------------------------------------------

def _wilson_lower(p: float, n: int, z: float = 1.96) -> float:
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return center - half


class _Circ:
    """Minimal stand-in exposing what volume-based strategies read."""

    def __init__(self, qc):
        self._ops = qc.count_ops()
        self.num_qubits = qc.num_qubits

    def count_ops(self):
        return self._ops


STRATEGIES = ["derived", "adaptive_zkc", "no_zkc", "fixed",
              "hoeffding", "wilson", "golden_pi"]
STRATEGY_LABELS = {
    "derived": "Derived anchor (ours)",
    "adaptive_zkc": "Heuristic anchor (CLI, legacy)",
    "no_zkc": "No-ZKC ablation",
    "fixed": "Fixed 0.15",
    "hoeffding": "Hoeffding (held-out cal.)",
    "wilson": "Wilson (held-out cal.)",
    "golden_pi": "Golden-reference PI (held-out cal.)",
}


def calibration_thresholds(cal_runs: List[dict], spec: dict, shots: int,
                           z: float = 1.96, delta: float = 0.05) -> Dict[str, Dict[str, float]]:
    """Data-driven baselines fit only on held-out calibration seeds.

    hoeffding / wilson reproduce the original definitions (n = number of
    calibration runs).  golden_pi is a stronger, statistically sound
    baseline: a normal prediction interval for one new run,
    mu - z * sqrt(s^2 (1 + 1/m)), with s floored by the binomial
    shot-noise SD sqrt(mu(1-mu)/shots).  It needs reference runs of the
    correct circuit on the device, which the derived anchor does not.
    """
    by_algo: Dict[str, List[float]] = {}
    for r in cal_runs:
        if r["shots"] != shots:
            continue
        by_algo.setdefault(spec[r["circuit"]]["algo"], []).append(r["metric"])
    out = {"hoeffding": {}, "wilson": {}, "golden_pi": {}}
    for algo, vals in by_algo.items():
        m = len(vals)
        mu = float(np.mean(vals))
        out["hoeffding"][algo] = max(0.05, mu - np.sqrt(np.log(1 / delta) / (2 * m)))
        out["wilson"][algo] = max(0.05, _wilson_lower(mu, m, z))
        s = float(np.std(vals, ddof=1)) if m > 1 else 0.0
        s = max(s, np.sqrt(max(mu * (1 - mu), 1e-9) / shots))
        out["golden_pi"][algo] = mu - z * s * np.sqrt(1 + 1 / m)
    return out


def model_thresholds(circuits: dict, spec: dict, eps: float, shots: int) -> Dict[str, Dict[str, float]]:
    """Model-based strategies: need only the ideal oracle and the ZKC probe."""
    out = {"derived": {}, "adaptive_zkc": {}, "no_zkc": {}, "fixed": {}}
    for name, qc in circuits.items():
        if not name.endswith("_correct"):
            continue
        a = spec[name]["algo"]
        c = _Circ(qc)
        out["derived"][a] = DerivedAnchor().compute_threshold(
            a, [], c, eps, p_ideal=spec[name]["p_ideal"], n_shots=shots)
        out["adaptive_zkc"][a] = AdaptiveZKC().compute_threshold(a, [], c, eps)
        out["no_zkc"][a] = NoZKC().compute_threshold(a, [], c)
        out["fixed"][a] = FixedThreshold().compute_threshold(a, [], c)
    return out


def score(test: List[dict], cal_runs: List[dict], circuits: dict, spec: dict,
          shots_list: Sequence[int]) -> List[dict]:
    """Attach a verdict for every (run, strategy). Pass iff metric > threshold."""
    cal = {s: calibration_thresholds(cal_runs, spec, s) for s in shots_list}
    records = []
    for seed_block in test:
        eps = seed_block["eps"]
        mt = {s: model_thresholds(circuits, spec, eps, s) for s in shots_list}
        for r in seed_block["runs"]:
            a = spec[r["circuit"]]["algo"]
            th_all = {**mt[r["shots"]], **cal[r["shots"]]}
            for strat in STRATEGIES:
                th = th_all[strat][a]
                records.append({
                    **r, "eps": eps, "strategy": strat, "threshold": float(th),
                    "failed": not (r["metric"] > th),
                    "is_buggy": spec[r["circuit"]]["is_buggy"],
                    "detectable": spec[r["circuit"]]["detectable"],
                })
    return records
