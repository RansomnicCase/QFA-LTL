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


TVD_BINS = [(0.0, 0.05), (0.05, 0.2), (0.2, 0.5), (0.5, 1.0 + 1e-9)]
HEADLINE = ("derived", "derived_diff", "golden_pi", "wilson", "fixed")


def subsets(spec):
    """Circuit lists per evaluation subset. Equivalent mutants are not bugs,
    so they are excluded from 'all' and reported on their own."""
    names = sorted(spec)
    ok = [c for c in names if spec[c].get("is_correct", not spec[c]["is_buggy"])]
    bug = [c for c in names if spec[c]["is_buggy"]]
    det = [c for c in bug if spec[c]["detectable"]]
    eqv = [c for c in names if spec[c].get("mutant_class") == "equivalent"]
    return {"all": sorted(ok + bug), "detectable": sorted(ok + det), "equivalent": eqv}


def summarise(records, spec, shots_list, B, conf):
    sub = subsets(spec)
    summary = {}
    for shots in shots_list:
        tables = {}
        block = {}
        by_strat = {}
        for r in records:
            if r["shots"] == shots:
                by_strat.setdefault(r["strategy"], []).append(r)
        for subset in ("all", "detectable"):
            order = sub[subset]
            oset = set(order)
            for strat in STRATEGIES:
                rs = [r for r in by_strat[strat] if r["circuit"] in oset]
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
        # equivalent mutants: fail rate (should be ~0, like correct circuits)
        if sub["equivalent"]:
            block["equivalent"] = {}
            eset = set(sub["equivalent"])
            for strat in STRATEGIES:
                rs = [r for r in by_strat[strat] if r["circuit"] in eset]
                k, n = sum(r["failed"] for r in rs), len(rs)
                block["equivalent"][strat] = {"fail": k, "runs": n, "wilson": list(S.wilson_ci(k, n, conf))}
        # recall by effect size (TVD from correct), detectable faults
        block["recall_by_tvd"] = {}
        for strat in STRATEGIES:
            t = tables[("detectable", strat)]
            rows = []
            for lo, hi in TVD_BINS:
                idx = [i for i, n in enumerate(t.names)
                       if t.is_buggy[i] and lo < spec[n]["tvd_from_correct"] <= hi]
                k = int(t.n_fail[idx].sum()) if idx else 0
                n = int(t.n_runs[idx].sum()) if idx else 0
                kc = int((t.fail_rate[idx] > 0.5).sum()) if idx else 0
                rows.append({"bin": [lo, min(hi, 1.0)], "circuits": len(idx), "runs": n,
                             "recall": k / n if n else None,
                             "circuits_caught": kc,
                             "exact": list(S.clopper_pearson_ci(kc, len(idx), conf)) if idx else None})
            block["recall_by_tvd"][strat] = rows
        # per family (full suite)
        block["by_family"] = {}
        fams = sorted({spec[c]["family"] for c in sub["all"]})
        for strat in STRATEGIES:
            t = tables[("all", strat)]
            fam_rows = {}
            for fam in fams:
                ib = [i for i, n in enumerate(t.names) if spec[n]["family"] == fam and t.is_buggy[i]]
                ic = [i for i, n in enumerate(t.names) if spec[n]["family"] == fam and not t.is_buggy[i]]
                fam_rows[fam] = {
                    "faulty": len(ib), "correct": len(ic),
                    "recall": float(t.n_fail[ib].sum() / t.n_runs[ib].sum()) if ib else None,
                    "false_failure": float(t.n_fail[ic].sum() / t.n_runs[ic].sum()) if ic else None,
                }
            block["by_family"][strat] = fam_rows
        # paired comparisons: each of our strategies vs every other strategy
        block["paired"] = {}
        for ours in ("derived", "derived_diff"):
            comps, pvals = {}, {}
            a = tables[("all", ours)]
            for strat in STRATEGIES:
                if strat == ours:
                    continue
                b = tables[("all", strat)]
                comps[strat] = {"mcnemar_circuit": S.exact_mcnemar(a, b),
                                "bootstrap_diff": S.paired_bootstrap_diff(a, b, B=B, conf=conf,
                                                                          seed=shots + 1)}
                pvals[strat] = comps[strat]["mcnemar_circuit"]["p_value"]
            holm = S.holm_adjust(pvals)
            for k in comps:
                comps[k]["mcnemar_circuit"]["p_holm"] = holm[k]
            block["paired"][ours] = comps
        block["derived_vs"] = block["paired"]["derived"]
        summary[str(shots)] = block
    return summary


def write_report(path, summary, spec, cfg, eps_test):
    sub = subsets(spec)
    n_ok = sum(1 for c in sub["all"] if not spec[c]["is_buggy"])
    n_bug = sum(1 for c in sub["all"] if spec[c]["is_buggy"])
    n_det = sum(1 for c in sub["detectable"] if spec[c]["is_buggy"])
    und = sorted(c for c in sub["all"] if spec[c]["is_buggy"] and not spec[c]["detectable"])
    L = []
    L.append(f"# Rigorous benchmark results ({cfg.get('suite', 'original')} suite)\n")
    L.append(f"Generated {cfg['timestamp']} on `{cfg['backend']}` (Aer noise model). "
             f"{cfg['n_test_seeds']} test seeds x {cfg['reps']} reps per circuit per shot budget; "
             f"data-driven baselines calibrated on {cfg['n_cal_seeds']} separate seeds. "
             f"Intervals are {int(cfg['conf']*100)}%. Bootstrap B = {cfg['B']}.\n")
    L.append(f"Bell-probe loss eps over test seeds: mean {np.mean(eps_test):.4f}, "
             f"range [{np.min(eps_test):.4f}, {np.max(eps_test):.4f}].\n")
    L.append(f"Suite: {n_ok} correct programs, {n_bug} faulty circuits, of which {n_det} change the ideal "
             f"measured distribution (TVD > 0). {len(und)} faults are measurement-invisible"
             + (f" ({', '.join(und)})" if len(und) <= 8 else "")
             + f"; no computational-basis oracle can exceed recall {n_det}/{n_bug} = {n_det/n_bug:.3f} on the full suite. "
             f"{len(sub['equivalent'])} equivalent mutants (same unitary up to phase) are not bugs and are "
             f"reported separately.\n")
    L.append("## How to read the intervals\n")
    L.append("- **Pooled (cluster bootstrap)**: run-level metric over all seeds and reps; the CI resamples "
             "*circuits* (stratified correct/buggy), because runs of the same circuit are not independent.\n"
             "- **Circuit-level (exact)**: majority verdict per circuit, Clopper-Pearson CI with n = number of "
             "circuits. More seeds cannot narrow it, only more circuits can.\n")
    for shots, block in summary.items():
        L.append(f"\n## {shots} shots\n")
        for subset in ("all", "detectable"):
            title = (f"Full suite ({n_bug} faulty, {n_ok} correct)" if subset == "all"
                     else f"Detectable faults only ({n_det} faulty, {n_ok} correct)")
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
        if "equivalent" in block:
            L.append("\n### Equivalent mutants (not bugs; should PASS)\n")
            L.append("| Strategy | FAIL runs [Wilson CI] |")
            L.append("|---|---|")
            for strat in STRATEGIES:
                e = block["equivalent"][strat]
                L.append(f"| {STRATEGY_LABELS[strat]} | {e['fail']}/{e['runs']} "
                         f"[{e['wilson'][0]:.3f}, {e['wilson'][1]:.3f}] |")
        L.append("\n### Recall by effect size (TVD from correct output), detectable faults\n")
        bins = block["recall_by_tvd"]["derived"]
        L.append("| Strategy | " + " | ".join(f"TVD ({b['bin'][0]:.2f}, {b['bin'][1]:.2f}] n={b['circuits']}" for b in bins) + " |")
        L.append("|---|" + "---|" * len(bins))
        for strat in STRATEGIES:
            row = block["recall_by_tvd"][strat]
            L.append(f"| {STRATEGY_LABELS[strat]} | " + " | ".join(
                "n/a" if b["recall"] is None else f"{b['recall']:.3f}" for b in row) + " |")
        L.append("\n### By algorithm family (full suite, pooled runs)\n")
        fams = sorted(block["by_family"]["derived"])
        L.append("| Family | faulty / correct | " + " | ".join(f"{STRATEGY_LABELS[s]} recall / FF" for s in HEADLINE) + " |")
        L.append("|---|---|" + "---|" * len(HEADLINE))
        for fam in fams:
            r0 = block["by_family"]["derived"][fam]
            cells = []
            for s_ in HEADLINE:
                r = block["by_family"][s_][fam]
                rc = "n/a" if r["recall"] is None else f"{r['recall']:.2f}"
                ff = "n/a" if r["false_failure"] is None else f"{r['false_failure']:.2f}"
                cells.append(f"{rc} / {ff}")
            L.append(f"| {fam} | {r0['faulty']} / {r0['correct']} | " + " | ".join(cells) + " |")
        for ours, comps in block["paired"].items():
            L.append(f"\n### {STRATEGY_LABELS[ours]} vs others (paired, same runs, full suite)\n")
            L.append("| Other | Circuits only ours gets right | Only other right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |")
            L.append("|---|---|---|---|---|---|")
            for strat, c in comps.items():
                m, bd = c["mcnemar_circuit"], c["bootstrap_diff"]
                L.append(f"| {STRATEGY_LABELS[strat]} | {m['a_only_correct']} | {m['b_only_correct']} | "
                         f"{m['p_value']:.3g} ({m['p_holm']:.3g}) | "
                         f"{_fmt_ci(bd['recall']['estimate'], bd['recall']['ci'])} | "
                         f"{_fmt_ci(bd['false_failure_rate']['estimate'], bd['false_failure_rate']['ci'])} |")
        L.append("\n### Per-circuit fail rate (derived / derived_diff)\n")
        L.append("| Circuit | Class | Mutation | TVD | derived fail rate | derived_diff fail rate |")
        L.append("|---|---|---|---|---|---|")
        pa = block["all"]["derived"]["per_circuit_fail_rate"]
        pb_ = block["all"]["derived_diff"]["per_circuit_fail_rate"]
        for name in sorted(pa):
            L.append(f"| {name} | {spec[name].get('mutant_class', '')} | {spec[name].get('mutation') or ''} | "
                     f"{spec[name]['tvd_from_correct']:.3f} | {pa[name]['rate']:.3f} | {pb_[name]['rate']:.3f} |")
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
    ap.add_argument("--suite", default="original", choices=["original", "expanded"],
                    help="original = the 24 hand-written circuits; expanded = 210 circuits")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(args.output_dir) / f"{args.suite}_{args.backend}_{ts}"
    out.mkdir(parents=True, exist_ok=True)

    circuits, spec = build_suite(args.suite)
    test_jobs = [(TEST_SEED_BASE + i, args.shots, args.reps, args.backend, False, args.suite) for i in range(args.seeds)]
    cal_jobs = [(CAL_SEED_BASE + i, args.shots, args.reps, args.backend, True, args.suite) for i in range(args.cal_seeds)]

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
    cfg = {"timestamp": ts, "suite": args.suite, "backend": args.backend, "n_test_seeds": args.seeds,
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
