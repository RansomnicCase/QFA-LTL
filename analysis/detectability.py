"""Detectability ceiling of the benchmark suite (ideal statevector only).

For every fault, the total-variation distance (TVD) between its ideal
output distribution and the correct circuit's bounds what ANY oracle that
sees only computational-basis measurement statistics can do: with TVD = 0
the two circuits induce the same distribution over shot records, so no
test, at any shot count, can tell them apart.

Writes outputs/detectability.json and prints a LaTeX table body.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.qfa_verify.experiments.benchmarks import BenchmarkSuite
from src.qfa_verify.experiments.ideal import (
    ideal_distribution, ideal_spec_holds, spec_targets, total_variation)


def main():
    suite = BenchmarkSuite()
    correct = {c['name'].split('_')[0]: c for c in suite.circuits if c['type'] == 'correct'}
    rows = []
    for c in suite.circuits:
        if c['type'] != 'buggy':
            continue
        alg = c['name'].split('_')[0]
        p = ideal_distribution(c['circuit'])
        q = ideal_distribution(correct[alg]['circuit'])
        bases = spec_targets(c['ltl_spec'])['bases']
        rows.append({
            'fault': c['name'],
            'tvd': round(total_variation(p, q), 4),
            'spec_mass_fault': round(sum(p.get(b, 0) for b in bases), 4),
            'spec_mass_correct': round(sum(q.get(b, 0) for b in bases), 4),
            'spec_catches': not ideal_spec_holds(c['circuit'], c['ltl_spec']),
        })
    visible = [r for r in rows if r['tvd'] > 1e-9]
    out = {'faults': rows, 'n_faults': len(rows), 'n_detectable': len(visible),
           'recall_ceiling': len(visible) / len(rows)}
    Path('outputs').mkdir(exist_ok=True)
    Path('outputs/detectability.json').write_text(json.dumps(out, indent=2))

    for r in rows:
        name = r['fault'].replace('_', r'\_')
        print(f"{name} & {r['tvd']:.3f} & {r['spec_mass_correct']:.3f} & "
              f"{r['spec_mass_fault']:.3f} & {'yes' if r['spec_catches'] else 'no'} \\\\")
    print(f"% detectable {len(visible)}/{len(rows)} -> recall ceiling {out['recall_ceiling']:.3f}")


if __name__ == '__main__':
    main()
