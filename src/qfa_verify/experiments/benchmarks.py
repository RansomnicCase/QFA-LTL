"""
Benchmark Suite: 6 Quantum Algorithms with 3 Bug Types Each
Generates the 24 circuits for empirical evaluation.
"""
from qiskit import QuantumCircuit
import numpy as np
from typing import Dict, List, Tuple, Optional

# Ground-truth class of every mutant, judged on the *ideal* (noiseless)
# output distribution over the measured bits, which is all that a
# counts-based verifier can see. Verified by exact statevector in
# tests/test_quick_wins.py::test_mutant_classes_match_exact_tvd.
#
#   logic       - a real logic bug whose ideal output distribution differs
#                 from the correct circuit (TVD > 0): detectable in principle.
#   equivalent  - an equivalent mutant: same ideal output state as the correct
#                 circuit, so it is not a bug at all for an output check.
#   invisible   - a real logic bug (different unitary) whose output
#                 distribution on this input is identical to the correct one
#                 (TVD = 0): no Z-basis counts check can catch it.
#   noise       - ideal-equivalent (TVD = 0) but adds physical decoherence;
#                 a hardware-fault test, not a logic bug.
MUTANT_CLASS = {
    'grover_missing_diffusion': 'logic',
    'grover_wrong_oracle': 'logic',
    'grover_wrong_angle': 'logic',
    'bv_wrong_secret': 'logic',
    'bv_missing_hadamard': 'logic',
    'bv_wrong_cnot': 'logic',
    # QFT of |0000> is uniform whatever the phases or qubit order.
    'qft_missing_swap': 'invisible',
    'qft_wrong_phase': 'invisible',
    'qft_missing_h': 'logic',
    'ghz_missing_cnot': 'logic',
    # Chain-CNOT and star-CNOT both prepare the same GHZ state.
    'ghz_wrong_entanglement': 'equivalent',
    'ghz_decoherence': 'noise',
    'qaoa_wrong_gamma': 'logic',
    'qaoa_insufficient_depth': 'logic',
    'qaoa_wrong_problem': 'logic',
    'dj_constant_function': 'logic',
    'dj_wrong_measurement': 'logic',
    'dj_incomplete_oracle': 'logic',
}


def mutant_class(circuit_name: str) -> str:
    """'correct' for reference circuits, else the mutant's ground-truth class."""
    if circuit_name.endswith('_correct'):
        return 'correct'
    return MUTANT_CLASS.get(circuit_name, 'logic')


class BenchmarkSuite:
    """Generates benchmark circuits with injected faults and pairs them with LTL specs."""
    
    def __init__(self):
        # Generate the raw circuits using the internal class methods
        raw_suite = self.generate_all()
        self.circuits = []

        # Map each generated circuit to its LTL requirement
        for key, circuit in raw_suite.items():
            # Extract the base algorithm name (e.g., 'grover' from 'grover_correct')
            alg_base = key.split('_')[0]
            
            self.circuits.append({
                "name": key,
                "type": "correct" if "correct" in key else "buggy",
                "mutant_class": mutant_class(key),
                "circuit": circuit,
                "ltl_spec": self._get_spec_for_alg(alg_base)
            })

    # Basis-string convention: every |b> in a spec is written in Qiskit
    # counts order (classical bit 0 is the RIGHTMOST character), over the
    # measured classical bits only. tests/test_spec_consistency.py checks,
    # on the ideal statevector, that every correct circuit satisfies its spec
    # and every faulty circuit violates it unless the fault is
    # measurement-invisible (zero total-variation distance from correct).
    SPECS = {
        "grover": "F(prob(|11>) > 0.9)",
        "bv": "F(prob(|0101>) > 0.5)",
        "dj": "F(prob(|11>) > 0.5)",
        "ghz": "G(prob(|000000>) + prob(|111111>) > 0.7)",
        "qft": "F(prob(|1010>) > 0.05)",
        "qaoa": "F(prob(|0101>) + prob(|1010>) > 0.7)",
    }

    # Faults whose ideal output distribution equals the correct circuit's
    # (TVD = 0). No computational-basis measurement oracle can detect them;
    # they are reported separately (detectability ceiling).
    MEASUREMENT_INVISIBLE = {
        "qft_missing_swap", "qft_wrong_phase",
        "ghz_wrong_entanglement", "ghz_decoherence",
    }

    @classmethod
    def _get_spec_for_alg(cls, alg: str) -> str:
        """Returns the LTL property for each algorithm class."""
        if alg not in cls.SPECS:
            raise KeyError(f"No spec defined for algorithm '{alg}'")
        return cls.SPECS[alg]

    @staticmethod
    def grover_2q(bug_type: Optional[str] = None) -> QuantumCircuit:
        """2-qubit Grover's algorithm searching for |11>"""
        qc = QuantumCircuit(2, 2)
        qc.h([0, 1])
        
        # Oracle
        if bug_type == 'wrong_oracle':
            qc.x([0, 1])
            qc.cz(0, 1)
            qc.x([0, 1])
        else:
            qc.cz(0, 1)
        
        # Diffusion
        if bug_type != 'missing_diffusion':
            qc.h([0, 1])
            qc.x([0, 1])
            if bug_type == 'wrong_angle':
                qc.rx(np.pi/4, 0)
            qc.cz(0, 1)
            qc.x([0, 1])
            qc.h([0, 1])
        
        qc.measure([0, 1], [0, 1])
        return qc
    
    @staticmethod
    def bernstein_vazirani_5q(secret: str = "10101", bug_type: Optional[str] = None) -> QuantumCircuit:
        """Bernstein-Vazirani for secret string '10101'"""
        n = 5
        # n-1 classical bits: the ancilla (qubit n-1) is never measured, so a
        # fifth classical bit would always read 0 and pad every outcome.
        qc = QuantumCircuit(n, n - 1)
        if bug_type != 'missing_hadamard':
            qc.h(n-1)
            qc.z(n-1)
        qc.h(range(n-1))
        
        actual_secret = "01010" if bug_type == 'wrong_secret' else secret
        for i, bit in enumerate(actual_secret[:n-1]):
            if bit == '1':
                if bug_type == 'wrong_cnot' and i % 2 == 0:
                    qc.cx(i, (i+2) % (n-1))
                else:
                    qc.cx(i, n-1)
        
        if bug_type != 'missing_hadamard':
            qc.h(range(n-1))
        qc.measure(range(n-1), range(n-1))
        return qc
    
    @staticmethod
    def qft_4q(bug_type: Optional[str] = None) -> QuantumCircuit:
        """Quantum Fourier Transform on 4 qubits"""
        n = 4
        qc = QuantumCircuit(n, n)
        for i in range(n):
            if not (bug_type == 'missing_h' and i == 0):
                qc.h(i)
            for j in range(i+1, n):
                angle = np.pi / (2 ** (j-i+1)) if bug_type == 'wrong_phase' else np.pi / (2 ** (j-i))
                qc.cp(angle, j, i)
        if bug_type != 'missing_swap':
            for i in range(n//2):
                qc.swap(i, n-1-i)
        qc.measure(range(n), range(n))
        return qc
    
    @staticmethod
    def ghz_6q(bug_type: Optional[str] = None) -> QuantumCircuit:
        """GHZ State Preparation"""
        n = 6
        qc = QuantumCircuit(n, n)
        qc.h(0)
        if bug_type == 'wrong_entanglement':
            for i in range(n-1):
                qc.cx(i, i+1)
        else:
            for i in range(1, n):
                if not (bug_type == 'missing_cnot' and i > 3):
                    qc.cx(0, i)
        if bug_type == 'decoherence':
            # Idle qubit 0 for 50 us before measurement. This used to be 100
            # `id` gates, but transpile() deletes identity gates, so the
            # "buggy" circuit ran as the correct one. A `delay` survives
            # transpilation and the backend noise model applies T1/T2
            # relaxation to it (P(GHZ) drops ~0.84 -> ~0.76 on FakeBrisbane).
            qc.delay(50, 0, unit='us')
        qc.measure(range(n), range(n))
        return qc
    
    @staticmethod
    def qaoa_4q(bug_type: Optional[str] = None) -> QuantumCircuit:
        """QAOA (p=2) for MaxCut on a 4-node ring.

        Angles gamma=pi/3 (RZZ) and beta-rotation RX(2*pi/3) put 0.984 of the
        ideal probability mass on the two optimal cuts |0101> and |1010>.
        Faults: wrong_gamma uses an untuned gamma=0.5 (mass 0.395),
        insufficient_depth uses p=1 (mass 0.471), wrong_problem encodes the
        wrong graph (mass 0.176).
        """
        n = 4
        qc = QuantumCircuit(n, n)
        qc.h(range(n))
        edges = [(0,1), (1,2), (2,3), (3,0)] if bug_type != 'wrong_problem' else [(0,2), (1,3)]
        gamma = np.pi / 3 if bug_type != 'wrong_gamma' else 0.5
        mixer = 2 * np.pi / 3
        for _ in range(1 if bug_type == 'insufficient_depth' else 2):
            for i, j in edges: qc.rzz(gamma, i, j)
            qc.rx(mixer, range(n))
        qc.measure(range(n), range(n))
        return qc

    @staticmethod
    def deutsch_jozsa_3q(bug_type: Optional[str] = None) -> QuantumCircuit:
        """Deutsch-Jozsa Algorithm"""
        n = 3
        qc = QuantumCircuit(n, n-1)
        qc.x(n-1)
        qc.h(range(n))
        if bug_type != 'constant_function':
            for i in range(n-1):
                if not (bug_type == 'incomplete_oracle' and i == n-2):
                    qc.cx(i, n-1)
        qc.h(range(n-1))
        if bug_type == 'wrong_measurement':
            qc.h(range(n-1))
        qc.measure(range(n-1), range(n-1))
        return qc
    
    @classmethod
    def generate_all(cls) -> Dict[str, QuantumCircuit]:
        """Generates 24 benchmark circuits (6 algorithms x 4 variations)."""
        suite = {}
        algorithms = [
            ('grover', cls.grover_2q), ('bv', cls.bernstein_vazirani_5q),
            ('qft', cls.qft_4q), ('ghz', cls.ghz_6q),
            ('qaoa', cls.qaoa_4q), ('dj', cls.deutsch_jozsa_3q)
        ]
        
        for name, func in algorithms:
            suite[f"{name}_correct"] = func()
            bugs = {
                'grover': ['missing_diffusion', 'wrong_oracle', 'wrong_angle'],
                'bv': ['wrong_secret', 'missing_hadamard', 'wrong_cnot'],
                'qft': ['missing_swap', 'wrong_phase', 'missing_h'],
                'ghz': ['missing_cnot', 'wrong_entanglement', 'decoherence'],
                'qaoa': ['wrong_gamma', 'insufficient_depth', 'wrong_problem'],
                'dj': ['constant_function', 'wrong_measurement', 'incomplete_oracle']
            }[name]
            for bug in bugs:
                suite[f"{name}_{bug}"] = func(bug_type=bug)
        return suite
