import logging
import numpy as np
import random
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import XGate, ZGate, YGate
# Absolute imports to prevent circularity
from src.qfa_verify.experiments.orchestrator import SafetyOrchestrator
from src.qfa_verify.ibm.runner import SimulatorRunner
from src.qfa_verify.ltl.parser import parse_ltl

class MetricStrategies:
    @staticmethod
    def probability(counts, target_state):
        total = sum(counts.values())
        # Strip potential spaces from target string
        target = target_state.replace(" ", "") if target_state else ""
        return counts.get(target, 0) / total if total > 0 else 0

    @staticmethod
    def parity(counts, target_states):
        total = sum(counts.values())
        if isinstance(target_states, str):
            target_states = [target_states]
        
        # Clean the target strings (e.g., "00, 11" -> ["00", "11"])
        clean_targets = [s.replace(" ", "") for s in target_states]
        success_count = sum(counts.get(s, 0) for s in clean_targets)
        return success_count / total if total > 0 else 0

    @staticmethod
    def expectation_z(counts, _=None):
        total = sum(counts.values())
        if total == 0: return 0
        expectation = 0
        for bitstring, count in counts.items():
            # Parity of 1s determines the eigenvalue (-1 or +1)
            # Bitstring keys in counts are already cleaned by the caller
            parity = (-1) ** (bitstring.count('1'))
            expectation += parity * (count / total)
        return (expectation + 1) / 2

class AdversarialNoise:
    """
    Injects controlled stochastic noise into the circuit
    to stress-test the Adaptive Safety Anchor.
    """
    @staticmethod
    def inject_gate_errors(circuit, error_probability=0.05):
        if error_probability <= 0:
            return circuit
        # Build a new circuit with same number of qubits/clbits to avoid qreg/creg constructor differences
        try:
            nq = circuit.num_qubits
            nc = circuit.num_clbits
        except Exception:
            # Fallback to register-based reconstruction
            noisy_qc = QuantumCircuit(*circuit.qregs, *circuit.cregs)
            for instruction in circuit.data:
                noisy_qc.append(instruction)
                if random.random() < error_probability:
                    target_qubit = instruction.qubits[0]
                    error_gate = XGate() if random.random() > 0.5 else ZGate()
                    noisy_qc.append(error_gate, [target_qubit])
            return noisy_qc

        noisy_qc = QuantumCircuit(nq, nc)
        for instruction in circuit.data:
            noisy_qc.append(instruction)
            if instruction.operation.name == 'measure':
                continue
            if random.random() < error_probability:
                target_qubit = instruction.qubits[0]
                error_gate = random.choice([XGate(), YGate(), ZGate()])
                noisy_qc.append(error_gate, [target_qubit])
        
        return noisy_qc

class UniversalVerifier:
    """End-to-end verifier: ZKC probe -> anchor -> execution -> verdict.

    anchor="derived" (default) uses the derived anchor from thresholds.py,
    the same formula the Phase-1 experiments evaluate:

        threshold = p_ideal * (1 - eps)^V - Wilson95 margin(n_shots)

    with p_ideal computed exactly from the noiseless circuit for the
    spec's own predicate. anchor="legacy" keeps the old heuristic
    max(0.10, (1 - eps)^V * 0.98) for comparison and ablation.
    """

    ANCHORS = ("derived", "legacy")

    def __init__(self, backend_name="fake_brisbane", seed=None, anchor="derived",
                 shots=1024, z=1.96):
        if anchor not in self.ANCHORS:
            raise ValueError(f"Unknown anchor '{anchor}'. Choose from {self.ANCHORS}")
        if shots < 1:
            raise ValueError("shots must be a positive integer")
        self.backend_name = backend_name
        self.seed = seed
        self.anchor = anchor
        self.shots = int(shots)
        self.z = z
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        self.orchestrator = SafetyOrchestrator(backend=backend_name)
        self.runner = SimulatorRunner(seed=seed)
        self.backend_obj = self.runner.backends.get(backend_name, self.runner.backends['fake_brisbane'])

        # Configure only this module's logger so qiskit's transpiler INFO
        # output does not flood the CLI.
        self.logger = logging.getLogger("UniversalVerifier")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
            self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

    def _parse_spec(self, ltl_spec: str) -> dict:
        """Parse and validate the LTL spec. Raises on invalid syntax."""
        return parse_ltl(ltl_spec)

    def _spec_to_target(self, parsed_spec: dict, metric_type: str):
        """
        Derive the metric target(s) from the LTL predicate.
        The spec is authoritative: prob(|b1> + |b2> > t) maps to
        a parity-style sum over the listed basis states.
        """
        pred = parsed_spec['predicate']
        bases = pred.get('bases') or ([pred['basis']] if pred.get('basis') else [])
        # Multi-basis predicates come back from the parser as lark Trees
        # (sum_prob -> ['00', '11']). Flatten to plain strings so parity
        # summation and target matching work with the actual basis states.
        flat = []
        for b in bases:
            if hasattr(b, 'children'):
                flat.extend(str(c) for c in b.children)
            else:
                flat.append(str(b))
        if metric_type == 'parity':
            return flat
        return flat[0] if flat else None

    def _spec_direction(self, parsed_spec: dict) -> str:
        """Verdict direction: '>' means pass when metric exceeds threshold; '<' means the inverse."""
        return parsed_spec['predicate'].get('comparison', '>')

    def _calibrate_noise_floor(self, target_qubits: list):
        """Phase 2: Zero-Knowledge Calibration (ZKC)."""
        self.logger.info(f"⚡ Running ZKC Probe on physical qubits {target_qubits[:2]}...")
        
        probe_qc = QuantumCircuit(2)
        probe_qc.h(0)
        probe_qc.cx(0, 1)
        probe_qc.measure_all()
        
        t_probe = transpile(probe_qc, self.backend_obj, initial_layout=target_qubits[:2],
                            seed_transpiler=self.seed)
        
        from qiskit_aer import AerSimulator
        sim = AerSimulator.from_backend(self.backend_obj)
        if self.seed is not None:
            sim.set_options(seed_simulator=self.seed)
        # 4096 shots for research-grade stability
        job = sim.run(t_probe, shots=4096)
        counts = job.result().get_counts()
        
        cleaned_counts = {k.replace(" ", ""): v for k, v in counts.items()}
        fidelity = (cleaned_counts.get('00', 0) + cleaned_counts.get('11', 0)) / 4096
        loss = 1.0 - fidelity
        
        self.logger.info(f"📡 Probe Fidelity: {fidelity:.4f} | Measured Loss: {loss:.4f}")
        return loss

    def _calculate_adaptive_anchor(self, circuit, calibration_loss):
        """Legacy heuristic anchor: max(0.10, (1 - eps)^V * 0.98).

        Kept for ablation and for run_comparison_study.py. It implicitly
        assumes p_ideal = 1, so it false-fails circuits whose correct output
        is spread over many basis states (QFT, QAOA, variational).
        """
        from src.qfa_verify.thresholds import count_2q_gates
        n_2q = count_2q_gates(circuit)
        width = circuit.num_qubits

        effective_volume = n_2q + (width * 0.1)
        error_rate = max(0.001, calibration_loss)
        adaptive_threshold = ((1.0 - error_rate) ** effective_volume) * 0.98

        return max(0.10, adaptive_threshold)

    def _ideal_metric(self, logical_circuit, metric_type, target):
        """Metric value on the exact noiseless and fully depolarized outputs.

        Returns (p_ideal, p_uniform). Both are computed from the logical
        circuit before any adversarial noise, so they never see the run.
        """
        from src.qfa_verify.ideal import ideal_distribution, uniform_distribution
        ideal = ideal_distribution(logical_circuit)
        uniform = uniform_distribution(logical_circuit)
        p_ideal = self._calculate_metric(ideal, metric_type, target)
        p_uniform = self._calculate_metric(uniform, metric_type, target)
        return float(p_ideal), float(p_uniform)

    def _derived_anchor(self, circuit, ready_circuit, calibration_loss, metric_type,
                        target, direction, spec_threshold, reference_circuit=None):
        """Derived anchor for this run. Returns (threshold, details dict).

        Where p_ideal comes from matters. It must describe what a *correct*
        circuit would produce, never the circuit under test: computing it
        from the circuit under test would let the anchor adapt to the bug
        and pass it. So:

        - reference_circuit given: p_ideal is the exact noiseless metric of
          that known-correct circuit. This is what the Phase-1 experiments
          do (p_ideal from '<algo>_correct', applied to the buggy variants).
        - otherwise: p_ideal is the spec's own threshold t. The spec states
          the ideal requirement (prob > t); the anchor discounts it for the
          measured noise and the shot budget.

        V is taken from the transpiled circuit, so routing SWAPs and native
        2q gates (ECR on Brisbane) count toward the noise budget.
        """
        from src.qfa_verify.thresholds import DerivedAnchor
        from src.qfa_verify.ideal import IdealDistributionError
        upper_spec = direction in ('<', '<=')

        # Static check: does the noiseless circuit under test meet the spec?
        # Reported only; it never sets the anchor.
        ideal_check = None
        try:
            p_self, _ = self._ideal_metric(circuit, metric_type, target)
            ok = p_self <= spec_threshold if upper_spec else p_self >= spec_threshold
            ideal_check = {"p_ideal_self": p_self, "satisfies_spec": bool(ok)}
            if not ok:
                self.logger.warning(
                    f"Static check: the noiseless circuit gives {p_self:.4f}, which already "
                    f"violates the spec bound {spec_threshold}. The circuit logic is wrong "
                    "for this spec, independent of noise.")
        except IdealDistributionError as e:
            ideal_check = {"skipped": str(e)}

        try:
            if reference_circuit is not None:
                self._validate_target(reference_circuit, metric_type, target)
                p_ideal, p_uniform = self._ideal_metric(reference_circuit, metric_type, target)
                source = "reference"
            else:
                from src.qfa_verify.ideal import uniform_distribution
                p_ideal = float(spec_threshold)
                p_uniform = float(self._calculate_metric(
                    uniform_distribution(circuit), metric_type, target))
                source = "spec"
        except IdealDistributionError as e:
            self.logger.warning(f"Derived anchor unavailable ({e}); falling back to the legacy anchor.")
            threshold = self._calculate_adaptive_anchor(ready_circuit, calibration_loss)
            return threshold, {"method": "legacy_fallback", "reason": str(e), "ideal_check": ideal_check}

        b = DerivedAnchor(z=self.z).bounds(
            ready_circuit, calibration_loss, p_ideal, n_shots=self.shots, p_uniform=p_uniform)
        b["method"] = "derived"
        b["p_ideal_source"] = source
        b["spec_threshold"] = float(spec_threshold)
        b["bound"] = "upper" if upper_spec else "lower"
        b["ideal_check"] = ideal_check
        threshold = b["upper"] if upper_spec else b["lower"]
        return threshold, b

    def _validate_target(self, circuit, metric_type, target):
        """Fail fast if a target bitstring cannot match any measured outcome."""
        if metric_type == 'expectation' or target is None:
            return
        width = circuit.num_clbits if circuit.num_clbits else circuit.num_qubits
        targets = target if isinstance(target, (list, tuple)) else [target]
        for t in targets:
            t = str(t).replace(" ", "")
            if len(t) != width or set(t) - {"0", "1"}:
                raise ValueError(
                    f"Target state '{t}' does not match the circuit's {width} classical bits "
                    "(Qiskit order: clbit 0 is the rightmost character).")

    def verify(self, circuit, ltl_spec, metric_type="probability", target_params=None,
               adversarial_noise=0.0, reference_circuit=None):
        """The Universal Verification Pipeline.

        reference_circuit: optional known-correct circuit. When given, the
        derived anchor's p_ideal comes from it; otherwise from the spec's
        threshold. See _derived_anchor.

        The LTL spec is authoritative: it supplies the target basis state(s)
        and the comparison direction for the verdict. Explicit --target CLI
        parameters remain as an override for multi-target parity checks.
        """
        # 1. Parse the temporal spec up front (fail fast on invalid LTL).
        parsed_spec = self._parse_spec(ltl_spec)
        direction = self._spec_direction(parsed_spec)

        # Target derivation: spec wins unless the caller explicitly overrode it.
        spec_target = self._spec_to_target(parsed_spec, metric_type)
        effective_target = target_params if target_params is not None else spec_target
        self._validate_target(circuit, metric_type, effective_target)

        ready_circuit = transpile(circuit, self.backend_obj, optimization_level=3,
                                  seed_transpiler=self.seed)
        layout = ready_circuit.layout.final_index_layout()
        physical_qubits = layout if layout else [0, 1]

        cal_loss = self._calibrate_noise_floor(physical_qubits)
        if self.anchor == "derived":
            threshold, anchor_details = self._derived_anchor(
                circuit, ready_circuit, cal_loss, metric_type, effective_target, direction,
                spec_threshold=parsed_spec['predicate']['threshold'],
                reference_circuit=reference_circuit)
        else:
            threshold = self._calculate_adaptive_anchor(ready_circuit, cal_loss)
            anchor_details = {"method": "legacy"}
        self.logger.info(f"Anchor ({anchor_details['method']}): {threshold:.4f}")

        if adversarial_noise > 0:
            self.logger.warning(f"⚠️ Injecting {adversarial_noise*100}% Adversarial Noise...")
            ready_circuit = AdversarialNoise.inject_gate_errors(ready_circuit, adversarial_noise)

        self.logger.info(f"🚀 Executing target circuit on {self.backend_name}...")
        results = self.runner.execute_benchmark(
            {"custom_circuit": ready_circuit},
            backend_name=self.backend_name,
            shots=self.shots,
        )
        counts = results[0].counts
        metric_value = self._calculate_metric(counts, metric_type, effective_target)

        if direction == '<' or direction == '<=':
            verdict = "pass" if metric_value <= threshold else "fail"
        else:
            verdict = "pass" if metric_value >= threshold else "fail"

        return {
            "verdict": verdict,
            "metric_value": metric_value,
            "threshold": threshold,
            "anchor_method": anchor_details["method"],
            "anchor_details": anchor_details,
            "shots": self.shots,
            "calibration_loss": cal_loss,
            "adversarial_noise": adversarial_noise,
            "spec": ltl_spec,
            "spec_parsed": parsed_spec,
            "counts": counts
        }

    def _calculate_metric(self, counts, metric_type, target_params):
        # Clean counts once before passing to strategies
        cleaned_counts = {k.replace(" ", ""): v for k, v in counts.items()}
        strategies = {
            "probability": MetricStrategies.probability,
            "parity": MetricStrategies.parity,
            "expectation": MetricStrategies.expectation_z
        }
        return strategies[metric_type](cleaned_counts, target_params)
