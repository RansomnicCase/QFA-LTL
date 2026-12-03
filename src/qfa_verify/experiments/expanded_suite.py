"""
Expanded benchmark suite: more correct programs and systematically generated,
automatically labelled mutants.

Why: with 6 correct and 18 faulty circuits, the 95% interval on recall is
~0.45 wide and the false-failure upper bound is 0.46 even with zero observed
failures. Only more *circuits* narrow those intervals (more seeds do not).

Construction
------------
* Correct programs: the 6 hand-written programs of BenchmarkSuite plus
  parameterised instances of 7 families (Grover 2q/3q with different marked
  states, Bernstein-Vazirani of several widths and secrets, Deutsch-Jozsa
  balanced and constant oracles, GHZ of several widths and both star and
  chain constructions, 3- and 4-bit quantum phase estimation (exercises the
  inverse QFT, so QFT faults become visible), and a reversible 2-bit adder).
  Every correct program is distinct from the original six.
* Mutants: the 18 hand-written faults of BenchmarkSuite, plus MUTANTS_PER
  mutants per generated program drawn by a seeded RNG from six standard
  quantum mutation operators (as in Muskit / QMutPy): gate deletion, 1q gate
  replacement, gate insertion, control/target swap, qubit retargeting and
  rotation-angle perturbation.
* Ground truth, computed exactly from the ideal statevector, never from
  noisy runs:
    logic       TVD(mutant, correct) > 1e-9 on the measured bits (a real bug a
                counts-based check can see in principle)
    invisible   TVD = 0 but the unitary differs (a real bug no Z-basis
                counts check can see on this input)
    equivalent  TVD = 0 and the unitary is equal up to global phase (not a bug)
  The hand-written mutants keep the classes in benchmarks.MUTANT_CLASS
  ('noise' is the ideal-equivalent decoherence fault).
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import CircuitInstruction
from qiskit.quantum_info import Operator

from .benchmarks import BenchmarkSuite, mutant_class

MUTANTS_PER = 5
TVD_TOL = 1e-9


# --------------------------------------------------------------------------
# Correct program families
# --------------------------------------------------------------------------

def _grover(n: int, marked: str, iters: int) -> QuantumCircuit:
    """Grover search for basis state `marked` (Qiskit order, qubit 0 rightmost)."""
    qc = QuantumCircuit(n, n)
    qc.h(range(n))
    zeros = [q for q in range(n) if marked[n - 1 - q] == "0"]

    def mcz():
        if n == 2:
            qc.cz(0, 1)
        else:
            qc.h(n - 1)
            qc.ccx(0, 1, 2) if n == 3 else qc.mcx(list(range(n - 1)), n - 1)
            qc.h(n - 1)

    for _ in range(iters):
        if zeros:
            qc.x(zeros)
        mcz()
        if zeros:
            qc.x(zeros)
        qc.h(range(n))
        qc.x(range(n))
        mcz()
        qc.x(range(n))
        qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def _bv(secret: str) -> QuantumCircuit:
    """Bernstein-Vazirani; secret in Qiskit order over the data qubits."""
    n = len(secret)
    qc = QuantumCircuit(n + 1, n)
    qc.x(n)
    qc.h(range(n + 1))
    for q in range(n):
        if secret[n - 1 - q] == "1":
            qc.cx(q, n)
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def _dj(n: int, mask: str) -> QuantumCircuit:
    """Deutsch-Jozsa. mask all '0' -> constant f=0; else balanced f(x)=mask.x.
    Ideal output: all zeros for constant, `mask` for balanced."""
    qc = QuantumCircuit(n + 1, n)
    qc.x(n)
    qc.h(range(n + 1))
    for q in range(n):
        if mask[n - 1 - q] == "1":
            qc.cx(q, n)
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def _dj_constant_one(n: int) -> QuantumCircuit:
    """Deutsch-Jozsa with constant f=1 (X on the ancilla); output all zeros."""
    qc = QuantumCircuit(n + 1, n)
    qc.x(n)
    qc.h(range(n + 1))
    qc.x(n)
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


def _ghz(n: int, chain: bool) -> QuantumCircuit:
    qc = QuantumCircuit(n, n)
    qc.h(0)
    for i in range(1, n):
        qc.cx(i - 1 if chain else 0, i)
    qc.measure(range(n), range(n))
    return qc


def _qpe(m: int, k: int) -> QuantumCircuit:
    """Phase estimation of P(2*pi*k/2^m) on |1>, with an m-bit counting register.
    Ideal output is exactly k (Qiskit order) on the counting register."""
    phi = 2 * np.pi * k / 2 ** m
    qc = QuantumCircuit(m + 1, m)
    qc.x(m)
    qc.h(range(m))
    for j in range(m):
        qc.cp(phi * 2 ** j, j, m)
    # inverse QFT on the counting register (with swaps)
    for i in range(m // 2):
        qc.swap(i, m - 1 - i)
    for j in range(m):
        for i in range(j):
            qc.cp(-np.pi / 2 ** (j - i), i, j)
        qc.h(j)
    qc.measure(range(m), range(m))
    return qc


def _adder2(a: int, b: int) -> QuantumCircuit:
    """Reversible b <- (a + b) mod 4 on 2-bit registers a=(q0,q1), b=(q2,q3).
    Measures b; ideal output is (a+b) mod 4."""
    qc = QuantumCircuit(4, 2)
    for i in range(2):
        if (a >> i) & 1:
            qc.x(i)
        if (b >> i) & 1:
            qc.x(2 + i)
    qc.ccx(0, 2, 3)   # carry into b1 (uses b0 before it is updated)
    qc.cx(1, 3)
    qc.cx(0, 2)
    qc.measure([2, 3], [0, 1])
    return qc


def generated_programs() -> Dict[str, Tuple[str, QuantumCircuit]]:
    """program id -> (family, correct circuit). Ids contain no underscore."""
    p: Dict[str, Tuple[str, QuantumCircuit]] = {}
    for m in ("00", "01", "10"):
        p[f"grover2q-m{m}"] = ("grover", _grover(2, m, 1))
    for m in ("101", "011", "110"):
        p[f"grover3q-m{m}"] = ("grover", _grover(3, m, 2))
    for s in ("101", "1001", "11010", "110101"):
        p[f"bv-s{s}"] = ("bv", _bv(s))
    p["dj2-bal11"] = ("dj", _dj(2, "11"))
    p["dj3-bal101"] = ("dj", _dj(3, "101"))
    p["dj3-const1"] = ("dj", _dj_constant_one(3))
    p["dj4-bal1011"] = ("dj", _dj(4, "1011"))
    p["dj4-const0"] = ("dj", _dj(4, "0000"))
    p["ghz3-star"] = ("ghz", _ghz(3, False))
    p["ghz4-chain"] = ("ghz", _ghz(4, True))
    p["ghz5-star"] = ("ghz", _ghz(5, False))
    p["ghz6-chain"] = ("ghz", _ghz(6, True))
    p["ghz7-star"] = ("ghz", _ghz(7, False))
    p["qpe3-k1"] = ("qpe", _qpe(3, 1))
    p["qpe3-k3"] = ("qpe", _qpe(3, 3))
    p["qpe3-k6"] = ("qpe", _qpe(3, 6))
    p["qpe3-k5"] = ("qpe", _qpe(3, 5))
    p["qpe4-k5"] = ("qpe", _qpe(4, 5))
    p["qpe4-k11"] = ("qpe", _qpe(4, 11))
    p["add-1p2"] = ("adder", _adder2(1, 2))
    p["add-3p1"] = ("adder", _adder2(3, 1))
    p["add-2p3"] = ("adder", _adder2(2, 3))
    p["add-1p1"] = ("adder", _adder2(1, 1))
    p["add-0p3"] = ("adder", _adder2(0, 3))
    return p


# --------------------------------------------------------------------------
# Mutation operators
# --------------------------------------------------------------------------

_ONE_Q = ["x", "y", "z", "h", "s", "t"]
_ROT = {"rx", "ry", "rz", "p", "cp", "rzz", "crz", "u1"}
OPERATORS = ["delete", "replace", "insert", "swap_ct", "retarget", "angle"]


def _gate_positions(qc: QuantumCircuit) -> List[int]:
    return [i for i, ins in enumerate(qc.data)
            if ins.operation.name not in ("measure", "barrier", "delay")]


def _rebuild(qc: QuantumCircuit, data: List[CircuitInstruction]) -> QuantumCircuit:
    out = qc.copy_empty_like()
    for ins in data:
        out.append(ins)
    return out


def apply_mutation(qc: QuantumCircuit, op: str, rng: np.random.Generator):
    """Return (mutant, description) or None if `op` is not applicable."""
    pos = _gate_positions(qc)
    data = list(qc.data)
    nq = qc.num_qubits
    if not pos:
        return None
    if op == "delete":
        i = int(rng.choice(pos))
        name = data[i].operation.name
        del data[i]
        return _rebuild(qc, data), f"delete {name}@{i}"
    if op == "replace":
        cands = [i for i in pos if data[i].operation.name in _ONE_Q]
        if not cands:
            return None
        i = int(rng.choice(cands))
        old = data[i].operation.name
        new = str(rng.choice([g for g in _ONE_Q if g != old]))
        tmp = QuantumCircuit(1)
        getattr(tmp, new)(0)
        data[i] = CircuitInstruction(tmp.data[0].operation, data[i].qubits, ())
        return _rebuild(qc, data), f"replace {old}->{new}@{i}"
    if op == "insert":
        i = int(rng.choice(pos + [pos[-1] + 1]))
        g = str(rng.choice(["x", "z", "h"]))
        q = int(rng.integers(nq))
        tmp = QuantumCircuit(1)
        getattr(tmp, g)(0)
        data.insert(i, CircuitInstruction(tmp.data[0].operation, (qc.qubits[q],), ()))
        return _rebuild(qc, data), f"insert {g} q{q}@{i}"
    if op == "swap_ct":
        cands = [i for i in pos if len(data[i].qubits) == 2]
        if not cands:
            return None
        i = int(rng.choice(cands))
        ins = data[i]
        data[i] = CircuitInstruction(ins.operation, tuple(reversed(ins.qubits)), ins.clbits)
        return _rebuild(qc, data), f"swap control/target {ins.operation.name}@{i}"
    if op == "retarget":
        cands = [i for i in pos if len(data[i].qubits) == 1]
        if not cands or nq < 2:
            return None
        i = int(rng.choice(cands))
        ins = data[i]
        cur = qc.find_bit(ins.qubits[0]).index
        q = int(rng.choice([k for k in range(nq) if k != cur]))
        data[i] = CircuitInstruction(ins.operation, (qc.qubits[q],), ins.clbits)
        return _rebuild(qc, data), f"retarget {ins.operation.name} q{cur}->q{q}@{i}"
    if op == "angle":
        cands = [i for i in pos if data[i].operation.name in _ROT]
        if not cands:
            return None
        i = int(rng.choice(cands))
        ins = data[i]
        oper = ins.operation.copy()
        factor = float(rng.choice([0.9, 1.1, 0.5, 1.5, -1.0]))
        oper.params = [float(p) * factor for p in oper.params]
        data[i] = CircuitInstruction(oper, ins.qubits, ins.clbits)
        return _rebuild(qc, data), f"angle x{factor} {oper.name}@{i}"
    raise ValueError(op)


# --------------------------------------------------------------------------
# Ground truth
# --------------------------------------------------------------------------

def _unitary_equal(a: QuantumCircuit, b: QuantumCircuit) -> bool:
    ua = Operator(a.remove_final_measurements(inplace=False))
    ub = Operator(b.remove_final_measurements(inplace=False))
    return ua.equiv(ub)


def classify(mutant: QuantumCircuit, correct: QuantumCircuit, tvd_value: float) -> str:
    if tvd_value > TVD_TOL:
        return "logic"
    return "equivalent" if _unitary_equal(mutant, correct) else "invisible"


def build_expanded_circuits(mutants_per: int = MUTANTS_PER, seed: int = 2026):
    """Return circuits {name: qc} and meta {name: {program, family, mutant_class, mutation}}.

    Names: '<program>_correct' or '<program>_<mutant>'; program ids contain
    no underscore, so name.split('_')[0] is the program.
    """
    from .rigorous import ideal_distribution, tvd

    circuits: Dict[str, QuantumCircuit] = {}
    meta: Dict[str, dict] = {}

    # 1. the original hand-written suite
    for name, qc in BenchmarkSuite.generate_all().items():
        circuits[name] = qc
        meta[name] = {"program": name.split("_")[0], "family": name.split("_")[0],
                      "origin": "handwritten", "mutant_class": mutant_class(name),
                      "mutation": None if name.endswith("_correct") else name.split("_", 1)[1]}

    # 2. generated programs and mutants
    rng = np.random.default_rng(seed)
    for pid, (fam, qc) in generated_programs().items():
        circuits[f"{pid}_correct"] = qc
        meta[f"{pid}_correct"] = {"program": pid, "family": fam, "origin": "generated",
                                  "mutant_class": "correct", "mutation": None}
        ideal_c = ideal_distribution(qc)
        ops = list(rng.permutation(OPERATORS))
        made, k, seen = 0, 0, set()
        while made < mutants_per and k < 40:
            op = ops[k % len(ops)]
            k += 1
            res = apply_mutation(qc, op, rng)
            if res is None:
                continue
            mqc, desc = res
            key = desc.split("@")[0] + str(sorted(ideal_distribution(mqc).items()))
            if key in seen:
                continue
            seen.add(key)
            name = f"{pid}_m{made}"
            circuits[name] = mqc
            d = tvd(ideal_distribution(mqc), ideal_c)
            meta[name] = {"program": pid, "family": fam, "origin": "generated",
                          "mutant_class": classify(mqc, qc, d), "mutation": desc}
            made += 1
    return circuits, meta
