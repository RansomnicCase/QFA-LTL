# Benchmark statistics: what the data supports (Dec 2026 rerun)

Full tables: [`outputs/stats/fake_brisbane_20261203_075102/report.md`](../outputs/stats/fake_brisbane_20261203_075102/report.md). Reproduce with
`python run_rigorous_benchmark.py` (30 test seeds + 10 held-out calibration
seeds, 3 reps, 1024/4096/8192 shots, FakeBrisbane noise, ~28 min on 4 cores).

## Protocol changes vs the mid-semester numbers

| Issue in old harness | Fix |
|---|---|
| CIs = mean ± 1.96·SE over seeds; seeds treated as independent, so FF CI was 0.333–0.333 | Unit of analysis is the circuit: stratified cluster bootstrap over circuits + exact (Clopper-Pearson) CIs on circuit-level majority verdicts |
| Targets learned from the top state of *noisy* correct runs (circular for uniform-output QFT) | Targets from the ideal statevector of each correct circuit |
| Each strategy re-simulated separately; comparisons not paired | One simulation per seed, every strategy scored on the same counts |
| Transpiler unseeded, one shared simulator seed for all reps | Per-(seed, circuit, rep) seeds for transpiler and simulator |
| Hoeffding/Wilson calibrated on the same runs they judge | Calibrated on separate held-out seeds |
| McNemar keyed results by circuit name, keeping only the last run | Exact McNemar on circuit-level correctness + paired bootstrap of metric differences, Holm-adjusted |
| DerivedAnchor Wilson margin always assumed 1024 shots | Real shot count passed in |

## Headline (8192 shots, full suite of 18 faulty / 6 correct)

- **Derived anchor:** recall 0.668 [0.446, 0.886], precision 1.000, false-failure 0.000.
  Circuit level: 12/18 faults caught [0.41, 0.87]; 0/6 correct circuits failed [0.00, 0.46].
- On the 14 *detectable* faults: recall 0.859 [0.652, 1.000].
- The mid-semester point estimates replicate (0.667 / 1.000 / 0.000). The intervals are much wider than reported.

## Claims to make

1. Zero false failures with perfect alarm precision across 2,160 runs per shot budget, while still catching 12 of 18 injected faults.
2. The probe matters: without ZKC the same volume model fails essentially every correct run (FF 0.998).
3. 4 of 18 faults are measurement-invisible (TVD = 0 from the correct output). No computational-basis oracle can exceed recall 14/18 = 0.778. Report recall on the detectable subset alongside the full suite.
4. Derived anchor matches the best data-driven statistical baselines (Wilson/Hoeffding with held-out calibration) **without needing reference runs of the correct circuit** on the device.

## Claims NOT to make

- "Significantly better than Hoeffding/Wilson/fixed." After pairing and Holm correction, no circuit-level comparison is significant (all p_holm = 1). With 24 circuits there is very little power.
- "False-failure rate is 0." Only 6 correct circuits, so the exact upper bound is 0.46.
- "More seeds/shots tighten the result." Going from 1024 to 8192 shots moves recall from 11/18 to 12/18. The interval width comes from the number of circuits.

## Honest weaknesses found

- **Golden-reference prediction interval** (a new, stronger baseline: reference runs of the correct circuit, threshold = μ − z·s·√(1+1/m)) beats the derived anchor on recall (paired diff −0.057 [−0.164, −0.001]) at a small FF cost (0.013). The derived anchor's argument has to be that it needs no reference runs.
- **Missed detectable faults:** `qaoa_wrong_problem` (target mass 0.39 vs 0.62 ideal; caught in only 5/90 runs) and `qft_missing_h` (the fault *raises* the target probability, which a one-sided "metric > threshold" test cannot see).
- The derived anchor uses the whole-Bell-circuit probe loss ε (~0.064) as a per-gate error rate, which makes it too lenient on deeper circuits. This is the likely cause of the `qaoa_wrong_problem` miss.

## To make the evaluation conference-grade

1. Grow the suite: ≥ 20 correct circuits and ≥ 60 faults (for example random Pauli/gate mutations per family). This is the only thing that narrows the CIs.
2. Use a two-sided or distributional test (for example TVD/chi-square against the noise-attenuated ideal distribution) so that faults which raise the target probability are caught.
3. Calibrate ε per gate (divide the Bell-probe loss by its 2-qubit-gate volume, or use backend gate errors) and rerun.
4. Add a second backend (FakeSherbrooke: `--backend fake_sherbrooke`) and real-device runs.
