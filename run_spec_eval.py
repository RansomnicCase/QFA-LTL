"""Spec-driven benchmark evaluation (every verdict comes from the LTL spec).

Usage: python run_spec_eval.py --seeds 0 1 2 --backend fake_brisbane
"""
import argparse
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from src.qfa_verify.experiments.spec_eval import SpecDrivenEvaluator, summarize


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', type=int, nargs='+', default=list(range(5)))
    ap.add_argument('--backend', default='fake_brisbane')
    ap.add_argument('--shots', type=int, default=4096)
    ap.add_argument('--windows', type=int, default=8)
    ap.add_argument('--alpha', type=float, default=0.05)
    args = ap.parse_args()

    ev = SpecDrivenEvaluator(args.backend, args.shots, args.windows, args.alpha)
    verdicts = ev.run_suite(args.seeds)
    summary = summarize(verdicts)

    print(f"{'circuit':30s} {'label':7s} {'ideal':5s} {'e_g':>6s} {'f':>6s} {'cut':>6s} {'mass':>6s} verdict")
    for v in verdicts:
        if v.seed != args.seeds[0]:
            continue
        tag = 'PASS' if v.passed else 'FAIL'
        inv = ' (invisible)' if v.invisible else ''
        print(f"{v.circuit:30s} {v.label:7s} {str(v.ideal_holds):5s} {v.gate_error:6.4f} {v.fidelity:6.3f} "
              f"{v.cutpoint:6.3f} {v.total_mass:6.3f} {tag}{inv}")
    print(json.dumps(summary, indent=2))

    out = Path('outputs/spec_eval')
    out.mkdir(parents=True, exist_ok=True)
    fn = out / f"{args.backend}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    fn.write_text(json.dumps({'args': vars(args), 'summary': summary,
                              'verdicts': [asdict(v) for v in verdicts]}, indent=2))
    print(f"saved {fn}")


if __name__ == '__main__':
    main()
