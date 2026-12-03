"""
Ideal (noiseless) measurement distribution of a circuit.

The derived anchor needs p_ideal: the probability that a *noiseless*
execution of the circuit satisfies the spec's predicate. This module
computes the exact noiseless distribution over the circuit's classical
register, in the same key format Qiskit uses for counts (clbit 0 is the
rightmost character, all registers concatenated, no spaces), so that any
metric written against counts can be evaluated on it unchanged.

It never looks at noisy runs, so the anchor stays an a-priori quantity.
"""
from typing import Dict, List, Tuple

import numpy as np
from qiskit import QuantumCircuit

# Ops that do not change the quantum state and can be skipped when
# building the measurement-free unitary part of the circuit.
_NON_UNITARY_SKIP = {"barrier", "delay"}

# Above this many qubits the dense statevector is too large to be practical.
MAX_EXACT_QUBITS = 24


class IdealDistributionError(RuntimeError):
    """Raised when the ideal distribution cannot be computed exactly."""


def _measure_map(circuit: QuantumCircuit) -> Tuple[QuantumCircuit, List[Tuple[int, int]]]:
    """Split a circuit into (unitary part, [(qubit, clbit), ...] terminal measurements).

    Only terminal measurements are supported: once a qubit is measured, no
    further gate may act on it. Mid-circuit measurement, reset and classical
    control make the ideal output a mixture that a single statevector does
    not describe, so those raise IdealDistributionError.
    """
    unitary = QuantumCircuit(circuit.num_qubits)
    measured: Dict[int, int] = {}
    for instr in circuit.data:
        name = instr.operation.name
        qubits = [circuit.find_bit(q).index for q in instr.qubits]
        if name in _NON_UNITARY_SKIP:
            continue
        if name == "measure":
            clbit = circuit.find_bit(instr.clbits[0]).index
            measured[qubits[0]] = clbit
            continue
        if any(q in measured for q in qubits):
            raise IdealDistributionError(
                f"gate '{name}' acts on an already-measured qubit; only terminal "
                "measurements are supported for the exact ideal distribution")
        if name == "reset" or getattr(instr.operation, "condition", None) is not None:
            raise IdealDistributionError(f"non-unitary operation '{name}' is not supported")
        if instr.clbits:
            raise IdealDistributionError(f"classically controlled operation '{name}' is not supported")
        unitary.append(instr.operation, qubits)
    return unitary, sorted(measured.items(), key=lambda qc: qc[1])


def ideal_distribution(circuit: QuantumCircuit, atol: float = 1e-12) -> Dict[str, float]:
    """Exact noiseless outcome distribution, keyed like Qiskit counts.

    If the circuit has no measurements, every qubit is treated as measured
    into a clbit of the same index.
    """
    from qiskit.quantum_info import Statevector

    if circuit.num_qubits > MAX_EXACT_QUBITS:
        raise IdealDistributionError(
            f"{circuit.num_qubits} qubits exceeds the exact-statevector limit ({MAX_EXACT_QUBITS})")

    unitary, mmap = _measure_map(circuit)
    if not mmap:
        mmap = [(q, q) for q in range(circuit.num_qubits)]
        n_clbits = circuit.num_qubits
    else:
        n_clbits = max(circuit.num_clbits, max(c for _, c in mmap) + 1)

    probs = Statevector.from_instruction(unitary).probabilities()
    nz = np.nonzero(probs > atol)[0]

    dist: Dict[str, float] = {}
    for idx in nz:
        bits = ["0"] * n_clbits  # bits[c] = value of clbit c
        for q, c in mmap:
            bits[c] = "1" if (int(idx) >> q) & 1 else "0"
        key = "".join(reversed(bits))  # clbit 0 rightmost
        dist[key] = dist.get(key, 0.0) + float(probs[idx])
    return dist


def uniform_distribution(circuit: QuantumCircuit) -> Dict[str, float]:
    """Fully depolarized outcome distribution over the measured clbits.

    This is the fixed point of the depolarizing model behind the anchor:
    measured clbits uniform, unmeasured clbits stay 0.
    """
    _, mmap = _measure_map(circuit)
    if not mmap:
        mmap = [(q, q) for q in range(circuit.num_qubits)]
        n_clbits = circuit.num_qubits
    else:
        n_clbits = max(circuit.num_clbits, max(c for _, c in mmap) + 1)
    measured_clbits = [c for _, c in mmap]
    k = len(measured_clbits)
    if k > MAX_EXACT_QUBITS:
        raise IdealDistributionError(f"{k} measured clbits is too many to enumerate")
    p = 1.0 / (2 ** k)
    dist: Dict[str, float] = {}
    for v in range(2 ** k):
        bits = ["0"] * n_clbits
        for j, c in enumerate(measured_clbits):
            bits[c] = "1" if (v >> j) & 1 else "0"
        dist["".join(reversed(bits))] = p
    return dist
