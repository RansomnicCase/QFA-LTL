# Expanded benchmark: 210 circuits (Dec 2026)

Full tables: [`outputs/stats/expanded_fake_brisbane_20261203_150810/report.md`](../outputs/stats/expanded_fake_brisbane_20261203_150810/report.md). Reproduce with
`python run_rigorous_benchmark.py --suite expanded --seeds 12 --cal-seeds 6 --reps 2 --shots 1024 4096`
(FakeBrisbane noise, ~45 min on 4 cores). Suite code: `src/qfa_verify/experiments/expanded_suite.py`.

## What changed

| | Original suite | Expanded suite |
|---|---|---|
| Correct programs | 6 | **37** (6 original + 31 new) |
| Faulty circuits | 18 hand-written | **163** (18 hand-written + 145 generated) |
| Detectable faults (TVD > 0) | 14 | **133** |
| Measurement-invisible faults | 4 | 30 |
| Equivalent mutants (not bugs) | 0 (ghz_wrong_entanglement was miscounted as a bug) | 10, scored separately |
| Families | 6 | 8 (+ quantum phase estimation, reversible adder) |

New correct programs: Grover 2q (3 marked states) and 3q (3 marked states, 2 iterations), Bernstein-Vazirani with 3–6-bit secrets, Deutsch-Jozsa (balanced and constant, 2–4 bits), GHZ of widths 3–7 (star and chain), 3- and 4-bit QPE (these exercise the inverse QFT, so QFT faults become visible) and a reversible 2-bit adder.

Generated mutants: 5 per program, from 6 standard quantum mutation operators (gate deletion, 1q gate replacement, gate insertion, control/target swap, qubit retargeting, angle perturbation by ×0.9/1.1/0.5/1.5/−1). The RNG is seeded, so the suite is reproducible.

**Ground truth comes from the exact statevector, never from noisy runs.** A mutant is *logic* if its ideal output distribution differs from the correct program's (TVD > 1e-9). It is *invisible* if TVD = 0 but the unitary differs, and *equivalent* if the unitary is equal up to global phase. `tests/test_expanded_suite.py` checks every label.

## Headline (4096 shots, 12 seeds × 2 reps, full suite 163 faulty / 37 correct)

| Strategy | Recall [95% CI] | False-failure [95% CI] | Circuit-level recall | Circuit-level FF |
|---|---|---|---|---|
| Derived anchor (ours) | 0.766 [0.700, 0.828] | 0.052 [0.000, 0.115] | 126/163 [0.70, 0.83] | 2/37 [0.01, 0.18] |
| Golden-reference PI | 0.791 [0.727, 0.851] | 0.035 [0.021, 0.051] | 128/163 [0.71, 0.85] | 0/37 [0.00, 0.09] |
| Wilson (held-out cal.) | 0.732 [0.663, 0.798] | 0.000 | 119/163 [0.66, 0.80] | 0/37 [0.00, 0.09] |
| Fixed 0.15 | 0.313 [0.239, 0.380] | 0.000 | 51/163 [0.24, 0.39] | 0/37 [0.00, 0.09] |

On the 133 detectable faults, the derived anchor's recall is 0.935 [0.890, 0.972]. At 1024 shots its FF is 0/37 (exact upper bound 0.095) and its recall is 0.760 [0.693, 0.822].

**The intervals are now usable.** The recall CI width fell from ~0.45 (24 circuits) to ~0.13. The FF upper bound with zero failures fell from 0.46 to 0.09.

## What the data now supports

1. **Derived anchor ≫ fixed threshold.** It is right on 75 circuits where the fixed threshold is wrong, against 2 the other way. Exact McNemar p = 4e-20 (Holm 3e-19). Recall difference is +0.45 [0.37, 0.52].
2. **Derived anchor ≥ data-driven statistical baselines without needing reference runs.** Its recall is higher than held-out-calibrated Wilson (+0.035 [0.008, 0.066]) and Hoeffding (+0.042 [0.013, 0.077]). These recall gains are significant by paired bootstrap but not by circuit-level McNemar after Holm (p_holm 0.66–0.90). Wilson and Hoeffding need reference runs of every correct circuit on the device; the derived anchor needs only the ideal oracle and one Bell probe.
3. **The ZKC probe is essential.** Without it, 35/37 correct programs fail (FF 0.95), and all 10 equivalent mutants fail too.
4. **Equivalent mutants pass.** The derived anchor passes all 240 runs of the 10 equivalent mutants (0/240 FAIL, upper 0.016).
5. **Detectability ceiling.** 30 of 163 faults (18%) cannot be seen by any computational-basis check. Most are phase-only mutations (Z insertions before measurement, phase changes in QPE/DJ).

## New weaknesses the larger suite exposed (be upfront in the paper)

- **Deep circuits break the derived anchor's FF guarantee.** All of the derived anchor's false failures are the three 3-qubit Grover programs (25–71% of their runs). The anchor's volume V counts a Toffoli as one 2-qubit gate, but after transpilation it is ~6 ECRs (37 two-qubit gates in total), so the model predicts too little decay. More shots make it worse (0/37 FF at 1024 shots, 2/37 at 4096): the threshold tightens around a biased expectation. This is **model bias, not sampling noise**. Fix: compute V on the transpiled circuit, and recalibrate ε per gate. Do not use the whole Bell loss, which is too pessimistic per ECR.
- **The differential-probe model (from `spec_eval`) is far too optimistic when used as a p_ideal anchor.** Using it, 32/37 correct programs fail at 4096 shots. Its per-gate error (~0.002) and per-bit readout error (~0.012) come from a single coupled pair. The model ignores 1-qubit gates, idling and crosstalk, so the observed success rate on a correct circuit sits a few points below its prediction. It works for `spec_cutpoint` only because spec thresholds sit far below the expected value. Kept here as an ablation.
- **Golden-reference PI still edges out the derived anchor** on recall (−0.025 [−0.049, −0.005]). Its FF (0.035) is not significantly different. The paper's argument has to be cost, since our method needs no device runs of the reference circuit, not accuracy.
- **Small effect sizes are rare in this suite.** Only 3 detectable mutants have TVD < 0.2, so the recall-vs-TVD curve is thin at the low end. A targeted set of small-angle mutants would fill it.
- `qft_correct` has a uniform output, so a target-mass test can never catch its faults. QPE replaces it as the QFT-sensitive family.

## Suggested next steps

1. Use the transpiled 2-qubit count for V in the derived anchor, and rerun. This is cheap because records can be rescored without new simulation if V is the only change.
2. Add a second backend (`--backend fake_sherbrooke`).
3. Run a hardware subset with `run_ibm_hardware.py`.
