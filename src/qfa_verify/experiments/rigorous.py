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


def select_targets_ties(dist: Dict[str, float], rel: float = 0.5) -> List[str]:
    """All states within `rel` of the modal probability (GHZ poles, QAOA cuts)."""
    pmax = max(dist.values())
    return sorted(k for k, v in dist.items() if v >= rel * pmax - 1e-12)


def build_suite(suite: str = "original"):
    """Return (circuits, spec) where spec holds per-circuit oracle metadata.

    suite='original': the 24 hand-written circuits (as in PR #4).
    suite='expanded': see expanded_suite.py (37 correct programs, 173 mutants).
    """
    if suite == "expanded":
        from .expanded_suite import build_expanded_circuits
        circuits, meta = build_expanded_circuits()
    elif suite == "original":
        from .benchmarks import mutant_class
        circuits = BenchmarkSuite.generate_all()
        meta = {n: {"program": n.split("_")[0], "family": n.split("_")[0],
                    "origin": "handwritten", "mutant_class": mutant_class(n), "mutation": None}
                for n in circuits}
    else:
        raise ValueError(suite)
    ideal = {name: ideal_distribution(qc) for name, qc in circuits.items()}
    spec = {}
    programs = sorted({n.split("_")[0] for n in circuits})
    targets = {}
    for a in programs:
        d = ideal[f"{a}_correct"]
        targets[a] = select_targets(a, d) if suite == "original" else select_targets_ties(d)
    for name, qc in circuits.items():
        a = name.split("_")[0]
        cls = meta[name]["mutant_class"]
        # 'equivalent' mutants are not bugs; they are scored separately.
        is_buggy = cls not in ("correct", "equivalent")
        t = targets[a]
        d = tvd(ideal[name], ideal[f"{a}_correct"])
        n_bits = len(next(iter(ideal[name])))
        spec[name] = {
            "algo": a,
            "family": meta[name]["family"],
            "origin": meta[name]["origin"],
            "mutant_class": cls,
            "mutation": meta[name]["mutation"],
            "is_correct": cls == "correct",
            "is_buggy": is_buggy,
            "targets": t,
            "n_bits": n_bits,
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


def _coupled_pair(backend, mapped: List[int]) -> List[int]:
    edges = list(backend.coupling_map.get_edges())
    ms = set(mapped)
    for a, b in edges:
        if a in ms and b in ms:
            return [a, b]
    for a, b in edges:
        if a == mapped[0] or b == mapped[0]:
            return [a, b]
    return list(edges[0])


def differential_probe(sim, backend, pair: List[int], seed: int, shots: int = 4096) -> dict:
    """Bell loss with 1 and 3 CNOTs on a coupled physical pair.
    L1 ~ e_g + 2r, L3 ~ 3e_g + 2r  =>  e_g = (L3-L1)/2, r = (L1-e_g)/2."""
    from qiskit import QuantumCircuit, transpile
    loss = {}
    for n_cx in (1, 3):
        qc = QuantumCircuit(2)
        qc.h(0)
        for _ in range(n_cx):
            qc.cx(0, 1)
            qc.barrier()
        qc.measure_all()
        tq = transpile(qc, backend, initial_layout=list(pair), optimization_level=0,
                       seed_transpiler=_sub_seed(seed, pair[0], pair[1], n_cx))
        c = sim.run(tq, shots=shots, seed_simulator=_sub_seed(seed, pair[0], pair[1], n_cx, 1)
                    ).result().get_counts()
        c = {k.replace(" ", ""): v for k, v in c.items()}
        loss[n_cx] = 1.0 - (c.get("00", 0) + c.get("11", 0)) / shots
    e_g = max(0.0, (loss[3] - loss[1]) / 2)
    r = max(0.0, (loss[1] - e_g) / 2)
    return {"L1": loss[1], "gate_error": e_g, "readout_error": r}


def simulate_seed(args) -> dict:
    """Worker: run every circuit `reps` times for each shot budget under one seed."""
    seed, shots_list, reps, backend_name, only_correct = args[:5]
    suite = args[5] if len(args) > 5 else "original"
    from qiskit import transpile
    from qiskit_aer import AerSimulator

    circuits, spec = build_suite(suite)
    backend = _backend(backend_name)
    sim = AerSimulator.from_backend(backend)
    eps = zkc_probe(sim, backend, seed)
    probes: Dict[tuple, dict] = {}
    runs = []
    for ci, (name, qc) in enumerate(sorted(circuits.items())):
        if only_correct and not spec[name]["is_correct"]:
            continue
        for rep in range(reps):
            tq = transpile(qc, sim, seed_transpiler=_sub_seed(seed, ci, rep, 0))
            layout = tq.layout.final_index_layout() if tq.layout else list(range(qc.num_qubits))
            pair = tuple(_coupled_pair(backend, list(layout[:qc.num_qubits])))
            if pair not in probes:
                probes[pair] = differential_probe(sim, backend, list(pair), seed)
            pr = probes[pair]
            n2q_t = count_2q_gates(tq)
            for shots in shots_list:
                res = sim.run(tq, shots=shots,
                              seed_simulator=_sub_seed(seed, ci, rep, shots)).result()
                runs.append({"seed": seed, "circuit": name, "rep": rep, "shots": shots,
                             "metric": metric(res.get_counts(), spec[name]["targets"]),
                             "n_2q_transpiled": n2q_t, "gate_error": pr["gate_error"],
                             "readout_error": pr["readout_error"]})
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


STRATEGIES = ["derived", "calibrated", "derived_t", "derived_diff", "adaptive_zkc", "no_zkc", "fixed",
              "hoeffding", "wilson", "golden_pi"]
STRATEGY_LABELS = {
    "derived": "Derived anchor (ours)",
    "calibrated": "Calibrated survival anchor (ours)",
    "derived_t": "Derived anchor, compiled volume (ablation)",
    "derived_diff": "Differential-probe anchor (ablation)",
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


def diff_probe_threshold(run: dict, spec_c: dict, spec_ref: dict, z: float = 1.645) -> float:
    """Noise-adapted target-mass cut-point from the differential probe.

    Survival f = (1-e_g)^{#2q in the transpiled circuit} * (1-r)^{n_bits}
    (thresholds.probe_fidelity), then the global-depolarizing expectation of
    the correct program's target mass, q = f*p_ideal + (1-f)*|T|/2^n, minus a
    one-sided normal margin (5%) and a continuity term. It uses only the
    ideal oracle, the probe and the transpiled gate count of the run being
    judged: no reference runs of the circuit itself.
    """
    from ..thresholds import probe_fidelity
    n = int(run["shots"])
    f = probe_fidelity(run["n_2q_transpiled"], spec_ref["n_bits"],
                       run["gate_error"], run["readout_error"])
    u = len(spec_ref["targets"]) / 2 ** spec_ref["n_bits"]
    q = f * spec_ref["p_ideal"] + (1 - f) * u
    p = min(1 - 1e-9, max(1e-9, q))
    return float(max(0.0, q - z * np.sqrt(p * (1 - p) / n) - 0.5 / n))


class SurvivalModel:
    """Device survival model fitted on calibration runs of *other* programs.

    log(metric / p_ideal) = A * n_2q(transpiled) + B * n_bits + noise,

    fitted by least squares (no intercept: zero gates and zero bits survive
    fully) on correct-program runs from held-out calibration seeds,
    leaving out the whole family of the program being judged. The residual
    SD turns the point prediction into a one-sided prediction bound.

    Rationale: the Bell-probe loss used by the derived anchor bundles one
    2q gate with two readouts, so treating it as a per-gate error only works
    when V undercounts gates (V counts a Toffoli as one 2q gate). Counting
    compiled gates with that eps is far too pessimistic (recall drops), and
    the differential probe's per-gate error is too optimistic (it misses
    1q-gate, idle and crosstalk noise). Fitting the two per-unit losses on
    other circuits run on the same device absorbs everything the probe
    misses, without ever running the circuit under test as a reference.
    """

    def __init__(self, cal_runs: List[dict], spec: dict):
        self.rows = []
        for r in cal_runs:
            sp = spec[r["circuit"]]
            if not sp.get("is_correct") or "n_2q_transpiled" not in r:
                continue
            if len(sp["targets"]) >= 2 ** sp["n_bits"]:  # target = every outcome: uninformative
                continue
            self.rows.append((r["shots"], sp["family"], r["n_2q_transpiled"], sp["n_bits"],
                              float(np.log(max(1e-6, r["metric"] / sp["p_ideal"])))))
        self._cache: Dict[tuple, tuple] = {}

    def fit(self, shots: int, exclude_family: str):
        key = (shots, exclude_family)
        if key not in self._cache:
            X = np.array([[g, b] for s_, f, g, b, _ in self.rows if s_ == shots and f != exclude_family], float)
            y = np.array([v for s_, f, _, _, v in self.rows if s_ == shots and f != exclude_family])
            beta = np.linalg.lstsq(X, y, rcond=None)[0]
            sd = float(np.std(y - X @ beta, ddof=2)) if len(y) > 2 else 0.0
            self._cache[key] = (beta, sd)
        return self._cache[key]

    def threshold(self, run: dict, spec_ref: dict, z: float = 1.96) -> float:
        beta, sd = self.fit(run["shots"], spec_ref["family"])
        mu = beta[0] * run["n_2q_transpiled"] + beta[1] * spec_ref["n_bits"]
        q = spec_ref["p_ideal"] * float(np.exp(min(0.0, mu) - z * sd))
        return float(max(0.0, q - _wilson_half(q, run["shots"], z)))


def _wilson_half(p: float, n: int, z: float = 1.96) -> float:
    p = min(1 - 1e-9, max(1e-3, p))
    denom = 1 + z * z / n
    return float((z / denom) * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)))


def derived_compiled_threshold(run: dict, spec_ref: dict, eps: float, z: float = 1.96) -> float:
    """Ablation: derived anchor with V counted on the transpiled circuit."""
    q = spec_ref["p_ideal"] * (1 - max(0.001, eps)) ** (run["n_2q_transpiled"] + 0.1 * spec_ref["width"])
    return float(max(0.01, q - _wilson_half(q, run["shots"], z)))


def score(test: List[dict], cal_runs: List[dict], circuits: dict, spec: dict,
          shots_list: Sequence[int]) -> List[dict]:
    """Attach a verdict for every (run, strategy). Pass iff metric > threshold."""
    cal = {s: calibration_thresholds(cal_runs, spec, s) for s in shots_list}
    survival = SurvivalModel(cal_runs, spec)
    spec_correct = {v["algo"]: v for k, v in spec.items() if v.get("is_correct", k.endswith("_correct"))}
    records = []
    for seed_block in test:
        eps = seed_block["eps"]
        mt = {s: model_thresholds(circuits, spec, eps, s) for s in shots_list}
        for r in seed_block["runs"]:
            a = spec[r["circuit"]]["algo"]
            th_all = {**mt[r["shots"]], **cal[r["shots"]]}
            th_all["derived_diff"] = {a: diff_probe_threshold(r, spec[r["circuit"]], spec_correct[a])}
            th_all["calibrated"] = {a: survival.threshold(r, spec_correct[a])}
            th_all["derived_t"] = {a: derived_compiled_threshold(r, spec_correct[a], eps)}
            for strat in STRATEGIES:
                th = th_all[strat][a]
                records.append({
                    **r, "eps": eps, "strategy": strat, "threshold": float(th),
                    "failed": not (r["metric"] > th),
                    "is_buggy": spec[r["circuit"]]["is_buggy"],
                    "mutant_class": spec[r["circuit"]].get("mutant_class"),
                    "detectable": spec[r["circuit"]]["detectable"],
                })
    return records
