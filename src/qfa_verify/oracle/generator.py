"""
Oracle Generator: Creates executable Python test functions from product analysis.
"""
from typing import Dict, Any, List, Optional, Union
from datetime import datetime

_COMPARISONS = ('>', '>=', '<', '<=')

class OracleGenerator:
    """Generates production-ready quantum test oracles"""
    
    def generate(self, circuit_name: str, ltl_spec: str, threshold_data: Dict,
                 basis_state: Union[str, List[str]], metadata: Dict, comparison: str = '>',
                 operator: Optional[str] = None) -> str:
        """
        Generate complete Python oracle function.
        
        Args:
            circuit_name: Name of circuit (e.g., "grover_2q")
            ltl_spec: Original LTL specification string
            threshold_data: Output from NoiseAwareThresholdCalculator
            basis_state: Target basis state (e.g., "11")
            metadata: Build info (backend, timestamp, etc.)
            comparison: Comparison operator from the LTL predicate ('>', '<', ...)
        
        Returns:
            Python code string containing the oracle function
        """
        targets = [basis_state] if isinstance(basis_state, str) else list(basis_state)
        if comparison not in _COMPARISONS:
            raise ValueError(f"oracle comparison must be one of {_COMPARISONS}, got '{comparison}'")
        if operator is None:
            # Take the temporal operator from the spec itself so a G spec
            # does not silently get F semantics.
            try:
                from ..ltl.parser import parse_ltl
                operator = parse_ltl(ltl_spec).get('operator', 'F')
            except Exception:
                operator = 'F'
        op_kind = operator[0]
        bound = int(operator.split('<=')[1]) if '<=' in operator else None
        negation = {'>': '<=', '>=': '<', '<': '>=', '<=': '>'}[comparison]
        basis_state = ",".join(targets)  # for the docstring header
        threshold = threshold_data['final_threshold']
        ideal = threshold_data['ideal_probability']
        noise_margin = threshold_data['hardware_noise_margin']
        stat_margin = threshold_data['statistical_margin']
        
        code = f'''#!/usr/bin/env python3
"""
Auto-generated Quantum Test Oracle
Generated: {metadata.get('timestamp', datetime.now().isoformat())}
Circuit: {circuit_name}
Backend: {metadata.get('backend', 'unknown')}
LTL Spec: {ltl_spec}

DERIVATION:
- Ideal probability: {ideal:.4f}
- Hardware noise margin: {noise_margin:.4f} (from IBM calibration)
- Statistical margin: {stat_margin:.4f} (Wilson score, 95% confidence)
- Final threshold: {threshold:.4f}

DO NOT EDIT MANUALLY
"""

from typing import Dict, List, Optional
import numpy as np

# LTL Specification: {ltl_spec}
# Target state(s): {basis_state}
TARGETS = {targets!r}
OPERATOR = {op_kind!r}  # 'F' (eventually) or 'G' (globally)
BOUND = {bound!r}  # k for F<=k / G<=k, None if unbounded
TEST_THRESHOLD = {threshold:.6f}
IDEAL_PROBABILITY = {ideal:.6f}
NUM_QUBITS = {metadata.get('num_qubits', 2)}

def {circuit_name}_oracle(counts: Dict[str, int], total_shots: Optional[int] = None) -> bool:
    """
    Quantum test oracle for {circuit_name}
    
    Args:
        counts: Measurement histogram {{'00': 512, '11': 512}}
        total_shots: Number of shots (default: sum of counts)
    
    Returns:
        True if circuit passes, False if bug detected
    """
    if total_shots is None:
        total_shots = sum(counts.values())
    if total_shots == 0:
        return False
    
    observed_prob = sum(counts.get(t, 0) for t in TARGETS) / total_shots
    
    # Comparison operator comes from the LTL predicate: {comparison}
    result = observed_prob {comparison} TEST_THRESHOLD
    
    if not result:
        print(f"[FAIL] {{observed_prob:.4f}} {negation} {{TEST_THRESHOLD:.4f}} (threshold)")
        print(f"       Ideal was {{IDEAL_PROBABILITY:.4f}}, observed deviation suggests bug")
    else:
        print(f"[PASS] {{observed_prob:.4f}} {comparison} {{TEST_THRESHOLD:.4f}} (within noise margins)")
    
    return result

def get_threshold_info() -> Dict[str, float]:
    """Return threshold derivation for debugging"""
    return {{
        "threshold": TEST_THRESHOLD,
        "ideal_probability": IDEAL_PROBABILITY,
        "noise_margin": {noise_margin},
        "statistical_margin": {stat_margin},
        "confidence": 0.95
    }}

def temporal_oracle(histograms: List[Dict[str, int]], window_size: int = 100) -> bool:
    """
    Temporal oracle for {ltl_spec}: each histogram is one time step.
    F: pass as soon as one step satisfies the predicate.
    G: fail as soon as one step violates it.
    A bound k restricts the check to steps 0..k.
    NOTE: G re-tests the predicate at every step, so its false-FAIL rate
    grows with the number of steps unless TEST_THRESHOLD is corrected for
    multiple looks.
    """
    steps = histograms if BOUND is None else histograms[:BOUND + 1]
    seen = False
    for hist in steps:
        total = sum(hist.values())
        if total == 0:
            continue
        seen = True
        prob = sum(hist.get(t, 0) for t in TARGETS) / total
        holds = prob {comparison} TEST_THRESHOLD
        if OPERATOR == 'F' and holds:
            return True
        if OPERATOR == 'G' and not holds:
            return False
    return OPERATOR == 'G' and seen

if __name__ == "__main__":
    # Example usage
    test_counts = {{'00': 100, '11': 924}}  # 90% |11>
    result = {circuit_name}_oracle(test_counts, 1024)
    print(f"Test result: {{result}}")
'''
        return code
    
    def generate_module(self, oracles: Dict[str, str], filename: str = "quantum_oracles.py"):
        """Generate combined module with multiple oracles"""
        header = '''"""
Quantum Test Oracles - Auto-generated
Generated: {timestamp}

Usage:
    from quantum_oracles import grover_oracle, bv_oracle
    result = grover_oracle(counts)
"""

'''.format(timestamp=datetime.now().isoformat())
        
        with open(filename, 'w') as f:
            f.write(header)
            for name, code in oracles.items():
                f.write(f"\n{'='*60}\n")
                f.write(f"# Oracle: {name}\n")
                f.write(f"{'='*60}\n")
                f.write(code)
                f.write("\n")
