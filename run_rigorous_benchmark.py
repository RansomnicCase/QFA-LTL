"""
Rigorous multi-seed, multi-shot benchmark with circuit-level confidence intervals.

Usage:
    python run_rigorous_benchmark.py                       # 30 test seeds, 10 cal seeds
    python run_rigorous_benchmark.py --seeds 5 --cal-seeds 3 --shots 1024   # quick check

Outputs (in outputs/stats/<timestamp>/):
    records.jsonl.gz   every (run, strategy) verdict
    summary.json       all metrics, CIs and paired tests
    report.md          paper-ready tables

See src/qfa_verify/experiments/rigorous.py for the protocol and
src/qfa_verify/experiments/statistics.py for the statistics.
"""
import argparse
import gzip
import json
import platform
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from qfa_verify.experiments import statistics as S
from qfa_verify.experiments.rigorous import (STRATEGIES, STRATEGY_LABELS, build_suite,
                                             score, simulate_seed)

TEST_SEED_BASE = 1000
CAL_SEED_BASE = 9000


def _fmt_ci(est, ci, pct=False):
    if est is None or (isinstance(est, float) and np.isnan(est)):
        return "n/a"
    return f"{est:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def summarise(records, spec, shots_list, B, conf):
    circuits_all = sorted(spec)
    circuits_det = [c for c in circuits_all if spec[c]["detectable"]]
    summary = {}
    for shots in shots_list:
        tables = {}
        block = {}
        for subset, order in (("all", circuits_all), ("detectable", circuits_det)):
            for strat in STRATEGIES:
                rs = [r for r in records if r["shots"] == shots and r["strategy"] == strat
                      and r["circuit"] in order]
                t = S.circuit_table(rs, order)
                tables[(subset, strat)] = t
                block.setdefault(subset, {})[strat] = {
                    "pooled_bootstrap": S.cluster_bootstrap(t, B=B, conf=conf, seed=shots),
                    "circuit_level": S.circuit_level_summary(t, conf=conf),
                    "n_runs": int(t.n_runs.sum()),
                    "per_circuit_fail_rate": {n: {"fail": int(f), "runs": int(r),
                                                  "rate": float(f / r) if r else None,
                                                  "wilson": list(S.wilson_ci(int(f), int(r), conf))}
                                              for n, f, r in zip(t.names, t.n_fail, t.n_runs)},
                }
        # paired comparisons: derived vs every baseline (full suite)
        comps, pvals = {}, {}
        a = tables[("all", "derived")]
        for strat in STRATEGIES:
            if strat == "derived":
                continue
            b = tables[("all", strat)]
            comps[strat] = {"mcnemar_circuit": S.exact_mcnemar(a, b),
                            "bootstrap_diff": S.paired_bootstrap_diff(a, b, B=B, conf=conf, seed=shots + 1)}
            pvals[strat] = comps[strat]["mcnemar_circuit"]["p_value"]
        holm = S.holm_adjust(pvals)
        for k in comps:
            comps[k]["mcnemar_circuit"]["p_holm"] = holm[k]
        block["derived_vs"] = comps
        summary[str(shots)] = block
    return summary


def write_report(path, summary, spec, cfg, eps_test):
    L = []
    L.append("# Rigorous benchmark results\n")
    L.append(f"Generated {cfg['timestamp']} on `{cfg['backend']}` (Aer noise model). "
             f"{cfg['n_test_seeds']} test seeds x {cfg['reps']} reps per circuit per shot budget; "
             f"data-driven baselines calibrated on {cfg['n_cal_seeds']} separate seeds. "
             f"Intervals are {int(cfg['conf']*100)}%. Bootstrap B = {cfg['B']}.\n")
    L.append(f"ZKC probe loss eps over test seeds: mean {np.mean(eps_test):.4f}, "
             f"range [{np.min(eps_test):.4f}, {np.max(eps_test):.4f}].\n")
    n_bug = sum(1 for v in spec.values() if v["is_buggy"])
    n_det = sum(1 for v in spec.values() if v["is_buggy"] and v["detectable"])
    n_ok = sum(1 for v in spec.values() if not v["is_buggy"])
    und = sorted(k for k, v in spec.items() if v["is_buggy"] and not v["detectable"])
    L.append(f"Suite: {n_ok} correct, {n_bug} faulty circuits; {n_det} faults change the ideal "
             f"measured distribution (TVD > 0). Measurement-invisible faults: {', '.join(und)}. "
             f"No computational-basis oracle can exceed recall {n_det}/{n_bug} = {n_det/n_bug:.3f} on the full suite.\n")
    L.append("## How to read the intervals\n")
    L.append("- **Pooled (cluster bootstrap)**: run-level metric over all seeds and reps; the CI resamples "
             "*circuits* (stratified correct/buggy), because runs of the same circuit are not independent.\n"
             "- **Circuit-level (exact)**: majority verdict per circuit, Clopper-Pearson CI with n = number of "
             "circuits. This is the conservative headline: more seeds cannot narrow it, only more circuits can.\n")
    for shots, block in summary.items():
        L.append(f"\n## {shots} shots\n")
        for subset in ("all", "detectable"):
            title = "Full suite (18 faulty, 6 correct)" if subset == "all" else f"Detectable faults only ({n_det} faulty, 6 correct)"
            L.append(f"\n### {title}\n")
            L.append("| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |")
            L.append("|---|---|---|---|---|---|---|")
            for strat in STRATEGIES:
                d = block[subset][strat]
                pb, cl = d["pooled_bootstrap"], d["circuit_level"]
                rc, ff = cl["recall"], cl["false_failure_rate"]
                L.append(f"| {STRATEGY_LABELS[strat]} | "
                         + " | ".join(_fmt_ci(pb[m]["estimate"], pb[m]["ci"]) for m in S.METRICS)
                         + f" | {rc['k']}/{rc['n']} [{rc['exact'][0]:.2f}, {rc['exact'][1]:.2f}]"
                         + f" | {ff['k']}/{ff['n']} [{ff['exact'][0]:.2f}, {ff['exact'][1]:.2f}] |")
        L.append("\n### Derived anchor vs baselines (paired, same runs, full suite)\n")
        L.append("| Baseline | Circuits only derived gets right | Only baseline right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |")
        L.append("|---|---|---|---|---|---|")
        for strat, c in block["derived_vs"].items():
            m, bd = c["mcnemar_circuit"], c["bootstrap_diff"]
            L.append(f"| {STRATEGY_LABELS[strat]} | {m['a_only_correct']} | {m['b_only_correct']} | "
                     f"{m['p_value']:.3g} ({m['p_holm']:.3g}) | "
                     f"{_fmt_ci(bd['recall']['estimate'], bd['recall']['ci'])} | "
                     f"{_fmt_ci(bd['false_failure_rate']['estimate'], bd['false_failure_rate']['ci'])} |")
        L.append("\n### Per-circuit fail rate, derived anchor\n")
        L.append("| Circuit | Faulty? | TVD from correct | Fail rate [Wilson CI] |")
        L.append("|---|---|---|---|")
        pc = block["all"]["derived"]["per_circuit_fail_rate"]
        for name in sorted(pc):
            v = pc[name]
            L.append(f"| {name} | {'yes' if spec[name]['is_buggy'] else 'no'} | "
                     f"{spec[name]['tvd_from_correct']:.3f} | {v['fail']}/{v['runs']} = {v['rate']:.3f} "
                     f"[{v['wilson'][0]:.3f}, {v['wilson'][1]:.3f}] |")
    Path(path).write_text("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=30, help="number of test seeds")
    ap.add_argument("--cal-seeds", type=int, default=10, help="held-out calibration seeds")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--shots", type=int, nargs="+", default=[1024, 4096, 8192])
    ap.add_argument("--backend", default="fake_brisbane", choices=["fake_brisbane", "fake_sherbrooke"])
    ap.add_argument("--bootstrap", type=int, default=5000)
    ap.add_argument("--conf", type=float, default=0.95)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--output-dir", default="outputs/stats")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(args.output_dir) / f"{args.backend}_{ts}"
    out.mkdir(parents=True, exist_ok=True)

    circuits, spec = build_suite()
    test_jobs = [(TEST_SEED_BASE + i, args.shots, args.reps, args.backend, False) for i in range(args.seeds)]
    cal_jobs = [(CAL_SEED_BASE + i, args.shots, args.reps, args.backend, True) for i in range(args.cal_seeds)]

    t0 = time.time()
    with Pool(args.workers) as pool:
        cal = pool.map(simulate_seed, cal_jobs)
        print(f"calibration seeds done in {time.time()-t0:.0f}s", flush=True)
        test = []
        for i, blk in enumerate(pool.imap(simulate_seed, test_jobs)):
            test.append(blk)
            print(f"test seed {i+1}/{len(test_jobs)} done ({time.time()-t0:.0f}s)", flush=True)
    sim_seconds = time.time() - t0

    cal_runs = [r for blk in cal for r in blk["runs"]]
    records = score(test, cal_runs, circuits, spec, args.shots)
    with gzip.open(out / "records.jsonl.gz", "wt") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")

    summary = summarise(records, spec, args.shots, args.bootstrap, args.conf)
    eps_test = [blk["eps"] for blk in test]
    import qiskit, qiskit_aer
    cfg = {"timestamp": ts, "backend": args.backend, "n_test_seeds": args.seeds,
           "test_seeds": [j[0] for j in test_jobs], "n_cal_seeds": args.cal_seeds,
           "cal_seeds": [j[0] for j in cal_jobs], "reps": args.reps, "shots": args.shots,
           "B": args.bootstrap, "conf": args.conf, "sim_seconds": sim_seconds,
           "versions": {"python": platform.python_version(), "qiskit": qiskit.__version__,
                        "qiskit_aer": qiskit_aer.__version__}}
    (out / "summary.json").write_text(json.dumps(
        {"config": cfg, "spec": spec, "eps_test": eps_test, "results": summary}, indent=2))
    write_report(out / "report.md", summary, spec, cfg, eps_test)
    print(f"\nwrote {out}/report.md  ({sim_seconds:.0f}s simulation)")


if __name__ == "__main__":
    main()
