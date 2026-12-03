"""Run the QFA-LTL benchmark suite on real IBM Quantum hardware.

Credentials: pass --token, or save an account once with
    python -c "from qiskit_ibm_runtime import QiskitRuntimeService as S; S.save_account(channel='ibm_quantum_platform', token='<API key>', instance='<CRN>', set_as_default=True)"
or set QISKIT_IBM_TOKEN / QISKIT_IBM_INSTANCE.

Try the hardware code path for free first:
    python run_ibm_hardware.py --dry-run
Then a small real run:
    python run_ibm_hardware.py --backend least_busy --reps 1 --shots 1024
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from src.qfa_verify.experiments.orchestrator import SafetyOrchestrator


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default="least_busy",
                   help="IBM device name (e.g. ibm_brisbane) or 'least_busy'")
    p.add_argument("--shots", type=int, default=1024)
    p.add_argument("--reps", type=int, default=1)
    p.add_argument("--strategy", default="derived")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--token", default=None)
    p.add_argument("--instance", default=None, help="IBM Cloud instance CRN")
    p.add_argument("--probe", choices=["layout", "device"], default="device",
                   help="ZKC probe placement: each circuit's own qubit pairs (layout) "
                        "or one pair of the chip (device)")
    p.add_argument("--no-compare", action="store_true",
                   help="Skip re-scoring the same counts with the other probe placement")
    p.add_argument("--dry-run", action="store_true",
                   help="Same Sampler path on fake_brisbane locally; no token or credits")
    args = p.parse_args()

    backend = "fake_brisbane" if args.dry_run else args.backend
    orch = SafetyOrchestrator(backend=backend, use_ibm=True, token=args.token,
                              instance=args.instance, seed=args.seed,
                              ibm_local_testing=args.dry_run, probe_mode=args.probe)
    if not args.dry_run and orch.runner.service is None:
        sys.exit("No IBM connection. Pass --token or save an account (see --help).")
    if backend == "least_busy" and not args.dry_run:
        backend = orch.runner.get_backend("least_busy").name
        orch.backend = backend
        print(f"🎯 Least busy device: {backend}")

    n_circ = 24
    print(f"About to run {n_circ} circuits x {args.reps} reps x {args.shots} shots "
          f"(+ ZKC Bell probes x 4096 shots, probe={args.probe}) on {backend}.")
    orch.run_full_suite(backends=[backend], shots=args.shots, reps=args.reps,
                        strategy=args.strategy, seed=args.seed)
    if not args.no_compare:
        other = "device" if args.probe == "layout" else "layout"
        import json
        evals = orch.evaluate_last_run(other)
        from datetime import datetime
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = Path("outputs/experiments") / f"{backend}_{args.strategy}_{stamp}_rescored_{other}.json"
        out.write_text(json.dumps({"probe_report": orch._probe_report_json({}), "results": evals},
                                  indent=2, default=str))
        print(f"🧾 Re-scored ({other} probe) results saved to {out}")
    if orch.runner.last_manifest_path:
        print(f"🧾 Job ids saved to {orch.runner.last_manifest_path}")


if __name__ == "__main__":
    main()
