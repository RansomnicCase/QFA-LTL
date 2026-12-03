"""
Ideal (noise-free) reference semantics for benchmark circuits.

Everything here is computed from the exact statevector, never from noisy
runs, so it can serve as ground truth for spec consistency and for the
detectability ceiling.
"""
from typing import Dict, List

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from ..ltl.parser import parse_ltl


def measured_qubits_by_clbit(qc: QuantumCircuit) -> List[int]:
    """Qubit indices in classical-bit order (clbit 0 first)."""
    mapping = {}
    for instr in qc.data:
        if instr.operation.name == 'measure':
            q = qc.find_bit(instr.qubits[0]).index
            c = qc.find_bit(instr.clbits[0]).index
            mapping[c] = q
    return [mapping[c] for c in sorted(mapping)]


def ideal_distribution(qc: QuantumCircuit, tol: float = 1e-12) -> Dict[str, float]:
    """Ideal outcome distribution over the measured bits, keyed in Qiskit
    counts order (clbit 0 is the rightmost character)."""
    qargs = measured_qubits_by_clbit(qc) or list(range(qc.num_qubits))
    unitary_part = qc.remove_final_measurements(inplace=False)
    # Idle 'id' gates and barriers are fine for Statevector.
    probs = Statevector(unitary_part).probabilities_dict(qargs=qargs)
    return {k: float(v) for k, v in probs.items() if v > tol}


def spec_targets(spec_str: str) -> Dict:
    """Parse a spec and return its operator, target bases, comparison and threshold."""
    spec = parse_ltl(spec_str)
    pred = spec['predicate']
    return {
        'operator': spec['operator'],
        'bases': list(pred['bases']),
        'comparison': pred['comparison'],
        'threshold': float(pred['threshold']),
    }


def compare(value: float, comparison: str, threshold: float) -> bool:
    if comparison == '>':  return value > threshold
    if comparison == '>=': return value >= threshold
    if comparison == '<':  return value < threshold
    if comparison == '<=': return value <= threshold
    if comparison == '==': return abs(value - threshold) < 1e-9
    raise ValueError(f"Unknown comparison {comparison}")


def ideal_spec_holds(qc: QuantumCircuit, spec_str: str) -> bool:
    """Does the circuit satisfy the spec's atomic predicate on its ideal
    distribution? With i.i.d. shots the predicate's truth value is the same
    at every step, so F, G and their bounded forms all reduce to it."""
    t = spec_targets(spec_str)
    dist = ideal_distribution(qc)
    mass = sum(dist.get(b, 0.0) for b in t['bases'])
    return compare(mass, t['comparison'], t['threshold'])


def total_variation(p: Dict[str, float], q: Dict[str, float]) -> float:
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)
