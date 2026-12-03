"""Regression tests for the logic quick wins: mutant ground truth, exact
compiler coverage, the probe-aware anchor guarantee, '==' tolerance and the
generated temporal oracle."""
import numpy as np
import pytest
from qiskit import QuantumCircuit
from qiskit.circuit.random import random_circuit
from qiskit.quantum_info import Statevector

from src.qfa_verify.experiments.benchmarks import BenchmarkSuite, MUTANT_CLASS, mutant_class
from src.qfa_verify.qfa.circuit_compiler import compile_circuit
from src.qfa_verify.thresholds import DerivedAnchorRobust, get_strategy
from src.qfa_verify.monitoring.temporal_monitor import TemporalMonitor, BatchTemporalMonitor
from src.qfa_verify.qfa.spec_automaton import SpecQFABuilder
from src.qfa_verify.ltl.parser import parse_ltl
from src.qfa_verify.oracle.generator import OracleGenerator


def _ideal_counts_dist(qc):
    """Ideal distribution over the measured clbits, keyed like Qiskit counts."""
    unitary = qc.remove_final_measurements(inplace=False)
    probs = Statevector(unitary).probabilities()
    mmap = [(qc.find_bit(i.qubits[0]).index, qc.find_bit(i.clbits[0]).index)
            for i in qc.data if i.operation.name == 'measure']
    dist = {}
    for idx, p in enumerate(probs):
        if p < 1e-12:
            continue
        bits = ['0'] * qc.num_clbits
        for q, c in mmap:
            bits[c] = '1' if (idx >> q) & 1 else '0'
        key = ''.join(reversed(bits))
        dist[key] = dist.get(key, 0.0) + float(p)
    return dist


def _tvd(p, q):
    return 0.5 * sum(abs(p.get(k, 0) - q.get(k, 0)) for k in set(p) | set(q))


# --- 1. mutant ground truth -------------------------------------------------

def test_every_mutant_has_a_class():
    suite = BenchmarkSuite.generate_all()
    mutants = {n for n in suite if not n.endswith('_correct')}
    assert mutants == set(MUTANT_CLASS)


def test_mutant_classes_match_exact_tvd():
    suite = BenchmarkSuite.generate_all()
    for name, qc in suite.items():
        if name.endswith('_correct'):
            continue
        ref = suite[name.split('_')[0] + '_correct']
        d = _tvd(_ideal_counts_dist(qc), _ideal_counts_dist(ref))
        cls = mutant_class(name)
        if cls == 'logic':
            assert d > 0.05, f"{name} labelled logic but TVD={d:.3f}"
        else:
            assert d < 1e-9, f"{name} labelled {cls} but TVD={d:.3f}"


def test_decoherence_mutant_survives_transpilation():
    from qiskit import transpile
    from qiskit_ibm_runtime.fake_provider import FakeBrisbane
    from qiskit_aer import AerSimulator
    sim = AerSimulator.from_backend(FakeBrisbane())
    t = transpile(BenchmarkSuite.ghz_6q('decoherence'), sim)
    assert t.count_ops().get('delay', 0) >= 1


# --- 3. exact compiler covers common gates -----------------------------------

@pytest.mark.parametrize("seed", range(15))
def test_compiler_matches_statevector_on_random_circuits(seed):
    qc = random_circuit(4, 6, max_operands=3, seed=seed)
    cp = {k[::-1]: v for k, v in compile_circuit(qc).get_all_probabilities().items()}
    sp = Statevector(qc).probabilities_dict()
    assert max(abs(cp.get(k, 0) - sp.get(k, 0)) for k in set(cp) | set(sp)) < 1e-9


@pytest.mark.parametrize("gate", ['s', 't', 'sdg', 'tdg', 'y', 'sx', 'id'])
def test_compiler_accepts_common_one_qubit_gates(gate):
    qc = QuantumCircuit(2)
    qc.h(0)
    getattr(qc, gate)(0)
    qc.cx(0, 1)
    compile_circuit(qc)


def test_compiler_rejects_reset():
    qc = QuantumCircuit(1)
    qc.h(0)
    qc.reset(0)
    with pytest.raises(NotImplementedError):
        compile_circuit(qc)


# --- 6. probe-aware anchor -----------------------------------------------------

def _chain(n2q, width):
    qc = QuantumCircuit(width)
    for i in range(n2q):
        qc.cx(i % (width - 1), i % (width - 1) + 1)
    return qc


def test_robust_anchor_registered():
    assert isinstance(get_strategy('derived_robust'), DerivedAnchorRobust)


@pytest.mark.parametrize("eps,n2q,width,p_ideal", [(0.02, 14, 6, 1.0), (0.03, 20, 5, 0.5)])
def test_robust_anchor_false_fail_rate_within_alpha(eps, n2q, width, p_ideal):
    """Monte Carlo of the stated guarantee: probe and run both resampled."""
    rng = np.random.default_rng(0)
    strat = DerivedAnchorRobust(alpha=0.05)
    qc = _chain(n2q, width)
    volume = n2q + 0.1 * width
    q = p_ideal * (1 - eps) ** volume
    trials, fails = 2000, 0
    for _ in range(trials):
        eps_hat = 1 - rng.binomial(4096, 1 - eps) / 4096
        val = rng.binomial(1024, q) / 1024
        thr = strat.compute_threshold('x', [], qc, eps_hat, p_ideal=p_ideal, n_shots=1024)
        fails += not (val > thr)
    assert fails / trials <= 0.05


def test_robust_anchor_explain_is_consistent():
    s = DerivedAnchorRobust(alpha=0.05)
    info = s.explain(_chain(10, 4), 0.02, 1.0, n_shots=2048)
    assert info['eps_upper'] > info['eps_hat']
    assert info['expected_lower'] < info['expected_point']
    assert info['threshold'] < info['expected_lower']
    assert info['alpha_probe'] + info['alpha_run'] == pytest.approx(0.05)


# --- 13. '==' tolerance and generated oracle -----------------------------------

def test_equality_predicate_uses_binomial_tolerance():
    spec = SpecQFABuilder.from_ltl(parse_ltl("G(prob(|1>) == 0.5)"))
    mon = BatchTemporalMonitor(spec, '1', 0.5, comparison='==')
    ok, _ = mon.process_histograms([{'1': 48, '0': 52}, {'1': 53, '0': 47}])
    assert ok
    mon = BatchTemporalMonitor(spec, '1', 0.5, comparison='==')
    bad, _ = mon.process_histograms([{'1': 80, '0': 20}])
    assert not bad


def test_monitor_rejects_unknown_comparison():
    spec = SpecQFABuilder.from_ltl(parse_ltl("F(prob(|1>) > 0.5)"))
    with pytest.raises(ValueError):
        TemporalMonitor(spec, '1', 0.5, comparison='!=')


def _load_oracle(spec, targets, comparison='>'):
    code = OracleGenerator().generate(
        circuit_name="c", ltl_spec=spec,
        threshold_data={'final_threshold': 0.7, 'ideal_probability': 1.0,
                        'hardware_noise_margin': 0.2, 'statistical_margin': 0.1},
        basis_state=targets, metadata={'num_qubits': 2}, comparison=comparison)
    ns = {}
    exec(compile(code, "<oracle>", "exec"), ns)
    return ns


def test_generated_oracle_respects_G_and_multi_basis():
    ns = _load_oracle("G(prob(|00>) + prob(|11>) > 0.7)", ['00', '11'])
    good = {'00': 45, '11': 45, '01': 10}
    bad = {'00': 30, '11': 30, '01': 40}
    assert ns['c_oracle'](good) is True
    assert ns['temporal_oracle']([good, good, good]) is True
    # Under the old generator, G got F semantics and this passed.
    assert ns['temporal_oracle']([good, bad, good]) is False


def test_generated_oracle_F_and_bound():
    ns = _load_oracle("F<=1(prob(|11>) > 0.7)", '11')
    lo = {'11': 10, '00': 90}
    hi = {'11': 90, '00': 10}
    assert ns['temporal_oracle']([lo, hi]) is True
    assert ns['temporal_oracle']([lo, lo, hi]) is False  # outside the bound
