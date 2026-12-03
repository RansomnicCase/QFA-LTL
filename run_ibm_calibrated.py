"""Score real IBM hardware runs with the calibrated survival anchor.

Same protocol as run_rigorous_benchmark.py (PR #12/#15), on a real device:

1. Every circuit of the suite (default: the 210-circuit expanded suite) is
   run once as a TEST run.
2. Every correct program is run once more as a separate CALIBRATION run.
   The calibration runs are never scored; they only fit the device's
   SurvivalModel, log(metric / p_ideal) = A * n_2q(transpiled) + B * n_bits,
   leaving out the whole family of the program being judged.
3. Test runs are scored by the calibrated anchor and, for comparison with
   the earlier hardware results, by the derived anchor (Bell-probe eps).

Everything goes to the device in one submission (plus one small probe job),
so the suite waits in IBM's queue once. Targets, p_ideal and the
detectable / equivalent labels come from the ideal statevector, as in the
simulator study.

    python run_ibm_calibrated.py --dry-run                   # FakeBrisbane, free
    python run_ibm_calibrated.py --backend ibm_fez --shots 1024
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from src.qfa_verify.experiments.rigorous import (SurvivalModel, build_suite, metric,
                                                  _Circ)
from src.qfa_verify.ibm.runner import IBMRunner
from src.qfa_verify.thresholds import DerivedAnchor, count_2q_gates

CAL_SUFFIX = "__cal"


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = (z / d) * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, c - h), min(1.0, c + h))


def summarize(records, strategy):
    rs = [r for r in records if r["strategy"] == strategy]
    corr = [r for r in rs if r["is_correct"]]
    bug = [r for r in rs if r["is_buggy"]]
    det = [r for r in bug if r["detectable"]]
    eqv = [r for r in rs if r["mutant_class"] == "equivalent"]
    ff = sum(r["failed"] for r in corr)
    tp = sum(r["failed"] for r in bug)
    tpd = sum(r["failed"] for r in det)
    alarms = ff + tp
    fam = {}
    for r in rs:
        f = fam.setdefault(r["algo"], {"correct": [0, 0], "caught": [0, 0]})
        if r["is_correct"]:
            f["correct"][0] += not r["failed"]
            f["correct"][1] += 1
        elif r["is_buggy"]:
            f["caught"][0] += r["failed"]
            f["caught"][1] += 1
    return {
        "false_failures": [ff, len(corr)], "false_failure_ci": wilson(ff, len(corr)),
        "recall": [tp, len(bug)], "recall_ci": wilson(tp, len(bug)),
        "recall_detectable": [tpd, len(det)], "recall_detectable_ci": wilson(tpd, len(det)),
        "precision": [tp, alarms], "precision_ci": wilson(tp, alarms),
        "equivalent_flagged": [sum(r["failed"] for r in eqv), len(eqv)],
        "per_program": fam,
    }


def fmt(s):
    def pct(k, n):
        return f"{k}/{n} = {100 * k / n:.1f}%" if n else "n/a"

    def ci(t):
        return f"[{100 * t[0]:.1f}, {100 * t[1]:.1f}]"
    return (f"   False failures:   {pct(*s['false_failures'])} {ci(s['false_failure_ci'])}\n"
            f"   Recall (all):     {pct(*s['recall'])} {ci(s['recall_ci'])}\n"
            f"   Recall (detect.): {pct(*s['recall_detectable'])} {ci(s['recall_detectable_ci'])}\n"
            f"   Precision:        {pct(*s['precision'])} {ci(s['precision_ci'])}\n"
            f"   Equivalent mutants flagged: {s['equivalent_flagged'][0]}/{s['equivalent_flagged'][1]}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default="least_busy")
    p.add_argument("--suite", default="expanded", choices=["expanded", "original"])
    p.add_argument("--shots", type=int, default=1024)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--min-quota-s", type=float, default=0.0,
                   help="Refuse to submit if the instance has less than this many seconds left")
    p.add_argument("--dry-run", action="store_true", help="FakeBrisbane via local testing; no credits")
    args = p.parse_args()

    runner = IBMRunner(seed=args.seed, local_testing=args.dry_run)
    if not args.dry_run and runner.service is None:
        sys.exit("No IBM connection (save an account first).")
    backend_name = "fake_brisbane" if args.dry_run else args.backend
    if backend_name == "least_busy":
        backend_name = runner.get_backend("least_busy").name
    if args.min_quota_s and not args.dry_run:
        try:
            u = runner.service.usage()
            left = u.get("usage_remaining_seconds")
            if left is not None and left < args.min_quota_s:
                sys.exit(f"Only {left:.0f} s of quota left (< {args.min_quota_s:.0f}); not submitting.")
            print(f"⏱️  Quota left: {left} s")
        except Exception as e:
            print(f"⚠️ Could not read usage ({e}); continuing")

    circuits, spec = build_suite(args.suite)
    batch = dict(circuits)
    for name in circuits:
        if spec[name]["is_correct"]:
            batch[name + CAL_SUFFIX] = circuits[name]
    print(f"About to run {len(circuits)} test + {len(batch) - len(circuits)} calibration circuits "
          f"x {args.shots} shots (+1 Bell probe) on {backend_name}.")

    results = runner.execute_benchmark(batch, backend_name=backend_name, shots=args.shots, reps=1)
    stats = runner.last_circuit_stats
    eps = runner.run_zkc_probe(backend_name, shots=4096)
    print(f"📡 Bell-probe loss eps = {eps:.4f}")

    cal_runs, test_runs, failed = [], [], []
    for r in results:
        if not r.success:
            failed.append(r.circuit_name)
            continue
        base = r.circuit_name[:-len(CAL_SUFFIX)] if r.circuit_name.endswith(CAL_SUFFIX) else r.circuit_name
        run = {"circuit": base, "shots": args.shots,
               "metric": metric(r.counts, spec[base]["targets"]),
               "n_2q_transpiled": int(count_2q_gates(stats[r.circuit_name]["ops"])),
               "job_id": r.job_id}
        (cal_runs if r.circuit_name.endswith(CAL_SUFFIX) else test_runs).append(run)
    if failed:
        print(f"⚠️ {len(failed)} runs failed and are excluded: {failed[:5]}...")

    survival = SurvivalModel(cal_runs, spec)
    spec_correct = {v["algo"]: v for v in spec.values() if v["is_correct"]}
    derived_th = {}
    for name, qc in circuits.items():
        if spec[name]["is_correct"]:
            a = spec[name]["algo"]
            derived_th[a] = DerivedAnchor().compute_threshold(
                a, [], _Circ(qc), eps, p_ideal=spec[name]["p_ideal"], n_shots=args.shots)

    records = []
    for r in test_runs:
        sp = spec[r["circuit"]]
        a = sp["algo"]
        for strat, th in (("calibrated", survival.threshold(r, spec_correct[a])),
                          ("derived", derived_th[a])):
            records.append({**r, "strategy": strat, "threshold": float(th),
                            "failed": not (r["metric"] > th), "algo": a,
                            "is_correct": sp["is_correct"], "is_buggy": sp["is_buggy"],
                            "detectable": sp["detectable"], "mutant_class": sp["mutant_class"]})

    fits = {}
    for fam in sorted({v["family"] for v in spec_correct.values()}):
        beta, sd = survival.fit(args.shots, fam)
        fits[fam] = {"A_per_2q": float(beta[0]), "B_per_bit": float(beta[1]), "resid_sd": sd}

    summary = {s: summarize(records, s) for s in ("calibrated", "derived")}
    print(f"\n📊 {backend_name}, {args.suite} suite, {args.shots} shots")
    for s, label in (("calibrated", "Calibrated survival anchor"), ("derived", "Derived anchor (Bell eps)")):
        print(f" {label}:\n{fmt(summary[s])}")

    out_dir = Path("outputs/experiments")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = out_dir / f"{backend_name}_calibrated_{args.suite}_{stamp}.json"
    out.write_text(json.dumps({
        "backend": backend_name, "suite": args.suite, "shots": args.shots, "seed": args.seed,
        "eps": eps, "manifest": runner.last_manifest_path, "survival_fits": fits,
        "summary": summary, "records": records, "calibration_runs": cal_runs,
    }, indent=2, default=str))
    print(f"\n🧾 Results: {out}\n🧾 Job manifest: {runner.last_manifest_path}")


if __name__ == "__main__":
    main()
