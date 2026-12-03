"""
Spec-driven evaluation of the benchmark suite.

Unlike the legacy orchestrator path (which learns targets from noisy runs of
the correct circuit), every verdict here comes from the circuit's own LTL
spec: its target bases, comparison, threshold and temporal operator. The
noisy shot record is cut into K non-overlapping windows; each window emits
one letter (sat / unsat) by comparing its target frequency with the
noise-adapted cut-point; the spec automaton consumes the K-letter word.

No outcome data from the circuits under test is used to set thresholds:
the cut-point depends only on the spec, the transpiled circuit's 2q-gate
count and measured width, and a differential Bell-state calibration probe
(1 vs 3 CNOTs) run on a coupled pair of the circuit's physical qubits.
"""
from dataclasses import dataclass, asdict
from statistics import NormalDist
from typing import Dict, List, Optional

from qiskit import QuantumCircuit, transpile

from ..ltl.parser import parse_ltl
from ..qfa.spec_automaton import SpecQFABuilder
from ..monitoring.temporal_monitor import BatchTemporalMonitor
from ..thresholds import count_2q_gates, noise_adapted_cutpoint, probe_fidelity
from .benchmarks import BenchmarkSuite
from .ideal import ideal_spec_holds


def _backend(name: str):
    try:
        from qiskit_ibm_runtime.fake_provider import FakeBrisbane, FakeSherbrooke
    except ImportError:  # pragma: no cover
        from qiskit.providers.fake_provider import FakeBrisbane, FakeSherbrooke
    return {'fake_brisbane': FakeBrisbane, 'fake_sherbrooke': FakeSherbrooke}[name]()


@dataclass
class SpecVerdict:
    circuit: str
    label: str                 # 'correct' | 'buggy'
    invisible: bool            # fault with zero TVD from the correct circuit
    ideal_holds: bool          # spec predicate on the ideal distribution
    spec: str
    seed: int
    eps: float                 # 1-CNOT Bell-probe loss on mapped qubits
    gate_error: float          # per-2q-gate error from the differential probe
    readout_error: float       # per-bit readout loss from the differential probe
    n_2q: int                  # 2q gates in the transpiled circuit
    fidelity: float            # (1-e_g)^n_2q * (1-r)^n_bits
    window_shots: int
    cutpoint: float            # per-window noise-adapted cut-point
    window_mass: List[float]   # observed target mass per window
    total_mass: float
    passed: bool


class SpecDrivenEvaluator:
    def __init__(self, backend: str = 'fake_brisbane', shots: int = 4096,
                 n_windows: int = 8, alpha: float = 0.05, probe_shots: int = 8192):
        from qiskit_aer import AerSimulator
        self.backend_name = backend
        self.backend = _backend(backend)
        self.sim = AerSimulator.from_backend(self.backend)
        self.shots = shots
        self.n_windows = n_windows
        self.alpha = alpha
        self.probe_shots = probe_shots
        self._probe_cache: Dict = {}

    # -- calibration probe ------------------------------------------------
    def _probe_pair(self, mapped: List[int]) -> List[int]:
        """A directly coupled pair of the circuit's physical qubits, so the
        probe needs no routing (routing would drag in extra qubits)."""
        edges = list(self.backend.coupling_map.get_edges())
        ms = set(mapped)
        for a, b in edges:
            if a in ms and b in ms:
                return [a, b]
        for a, b in edges:
            if a == mapped[0] or b == mapped[0]:
                return [a, b]
        return list(edges[0])

    def _bell_loss(self, pair: List[int], n_cx: int, seed: int) -> float:
        qc = QuantumCircuit(2)
        qc.h(0)
        for _ in range(n_cx):
            qc.cx(0, 1)
            qc.barrier()  # keep the transpiler from cancelling CX pairs
        if n_cx % 2 == 0:
            raise ValueError("n_cx must be odd so the ideal state is a Bell state")
        qc.measure_all()
        t = transpile(qc, self.backend, initial_layout=list(pair),
                      optimization_level=0, seed_transpiler=seed)
        counts = self.sim.run(t, shots=self.probe_shots,
                              seed_simulator=seed + 7919 * n_cx).result().get_counts()
        counts = {k.replace(' ', ''): v for k, v in counts.items()}
        return 1.0 - (counts.get('00', 0) + counts.get('11', 0)) / self.probe_shots

    def probe(self, mapped: List[int], seed: int) -> Dict[str, float]:
        """Differential ZKC probe. Bell loss with 1 and with 3 CNOTs:
        L1 ~ e_g + 2r and L3 ~ 3 e_g + 2r, so e_g ~ (L3 - L1) / 2 and the
        per-bit readout loss r ~ (L1 - e_g) / 2."""
        pair = self._probe_pair(mapped)
        key = (tuple(pair), seed)
        if key not in self._probe_cache:
            l1 = self._bell_loss(pair, 1, seed)
            l3 = self._bell_loss(pair, 3, seed)
            e_g = max(0.0, (l3 - l1) / 2.0)
            r = max(0.0, (l1 - e_g) / 2.0)
            self._probe_cache[key] = {'pair': pair, 'L1': l1, 'L3': l3,
                                      'gate_error': e_g, 'readout_error': r}
        return self._probe_cache[key]

    # -- one circuit ------------------------------------------------------
    def evaluate(self, name: str, label: str, circuit: QuantumCircuit, spec_str: str,
                 seed: int) -> SpecVerdict:
        spec = parse_ltl(spec_str)
        pred = spec['predicate']
        targets, comparison, t = list(pred['bases']), pred['comparison'], pred['threshold']
        automaton = SpecQFABuilder.from_ltl(spec)

        tqc = transpile(circuit, self.backend, optimization_level=1, seed_transpiler=seed)
        layout = tqc.layout.final_index_layout() if tqc.layout else list(range(2))
        mapped = list(layout[:circuit.num_qubits])
        pr = self.probe(mapped, seed)
        eps = pr['L1']
        # 2q-gate count on the circuit as it will run (transpiled, so routing
        # SWAPs and ECR decompositions count).
        n_2q = count_2q_gates(tqc)
        f = probe_fidelity(n_2q, circuit.num_clbits, pr['gate_error'], pr['readout_error'])

        result = self.sim.run(tqc, shots=self.shots, memory=True,
                              seed_simulator=seed).result()
        memory = [m.replace(' ', '') for m in result.get_memory()]

        w = self.shots // self.n_windows
        n_bits = circuit.num_clbits
        # G-family must survive every window: split alpha across windows
        # (Bonferroni) so the false-failure rate stays <= alpha per run.
        op = spec['operator']
        a = self.alpha / self.n_windows if op.startswith('G') else self.alpha
        z = NormalDist().inv_cdf(1 - a)
        cut = noise_adapted_cutpoint(t, comparison, f, len(targets), n_bits, w, z)

        hists, masses = [], []
        for k in range(self.n_windows):
            chunk = memory[k * w:(k + 1) * w]
            h: Dict[str, int] = {}
            for s in chunk:
                h[s] = h.get(s, 0) + 1
            hists.append(h)
            masses.append(sum(h.get(b, 0) for b in targets) / max(1, len(chunk)))

        monitor = BatchTemporalMonitor(automaton, targets, cut, comparison)
        passed, _ = monitor.process_histograms(hists, window_size=w)
        total = sum(1 for s in memory if s in targets) / max(1, len(memory))

        return SpecVerdict(
            circuit=name, label=label,
            invisible=name in BenchmarkSuite.MEASUREMENT_INVISIBLE,
            ideal_holds=ideal_spec_holds(circuit, spec_str), spec=spec_str, seed=seed,
            eps=eps, gate_error=pr['gate_error'], readout_error=pr['readout_error'],
            n_2q=n_2q, fidelity=f, window_shots=w, cutpoint=cut,
            window_mass=masses, total_mass=total, passed=bool(passed))

    # -- whole suite ------------------------------------------------------
    def run_suite(self, seeds: List[int]) -> List[SpecVerdict]:
        suite = BenchmarkSuite()
        out = []
        for seed in seeds:
            for item in suite.circuits:
                out.append(self.evaluate(item['name'], item['type'], item['circuit'],
                                         item['ltl_spec'], seed))
        return out


def summarize(verdicts: List[SpecVerdict]) -> Dict:
    """Detection metrics with buggy = positive, FAIL = alarm."""
    correct = [v for v in verdicts if v.label == 'correct']
    buggy = [v for v in verdicts if v.label == 'buggy']
    visible = [v for v in buggy if not v.invisible]
    ff = sum(not v.passed for v in correct)
    tp_all = sum(not v.passed for v in buggy)
    tp_vis = sum(not v.passed for v in visible)
    alarms = ff + tp_all
    return {
        'n_correct': len(correct), 'n_buggy': len(buggy), 'n_detectable': len(visible),
        'false_failure_rate': ff / len(correct) if correct else 0.0,
        'recall_all': tp_all / len(buggy) if buggy else 0.0,
        'recall_detectable': tp_vis / len(visible) if visible else 0.0,
        'recall_ceiling': len(visible) / len(buggy) if buggy else 0.0,
        'precision': tp_all / alarms if alarms else 1.0,
        'agreement_with_ideal': sum(v.passed == v.ideal_holds for v in verdicts) / len(verdicts),
    }
