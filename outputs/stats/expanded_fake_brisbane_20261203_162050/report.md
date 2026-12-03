# Rigorous benchmark results (expanded suite)

Generated 20261203_162050 on `fake_brisbane` (Aer noise model). 12 test seeds x 2 reps per circuit per shot budget; data-driven baselines calibrated on 6 separate seeds. Intervals are 95%. Bootstrap B = 5000.

Bell-probe loss eps over test seeds: mean 0.0648, range [0.0605, 0.0723].

Suite: 37 correct programs, 163 faulty circuits, of which 133 change the ideal measured distribution (TVD > 0). 30 faults are measurement-invisible; no computational-basis oracle can exceed recall 133/163 = 0.816 on the full suite. 10 equivalent mutants (same unitary up to phase) are not bugs and are reported separately.

## How to read the intervals

- **Pooled (cluster bootstrap)**: run-level metric over all seeds and reps; the CI resamples *circuits* (stratified correct/buggy), because runs of the same circuit are not independent.
- **Circuit-level (exact)**: majority verdict per circuit, Clopper-Pearson CI with n = number of circuits. More seeds cannot narrow it, only more circuits can.


## 1024 shots


### Full suite (163 faulty, 37 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.760 [0.693, 0.822] | 0.993 [0.985, 1.000] | 0.023 [0.000, 0.052] | 0.861 [0.816, 0.900] | 123/163 [0.68, 0.82] | 0/37 [0.00, 0.09] |
| Calibrated survival anchor (ours) | 0.779 [0.712, 0.840] | 0.998 [0.995, 1.000] | 0.008 [0.001, 0.017] | 0.875 [0.831, 0.912] | 127/163 [0.71, 0.84] | 0/37 [0.00, 0.09] |
| Derived anchor, compiled volume (ablation) | 0.623 [0.550, 0.695] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.768 [0.709, 0.820] | 102/163 [0.55, 0.70] | 0/37 [0.00, 0.09] |
| Differential-probe anchor (ablation) | 0.928 [0.890, 0.962] | 0.835 [0.817, 0.855] | 0.810 [0.697, 0.911] | 0.879 [0.856, 0.900] | 152/163 [0.88, 0.97] | 29/37 [0.62, 0.90] |
| Heuristic anchor (CLI, legacy) | 0.770 [0.703, 0.830] | 0.977 [0.949, 1.000] | 0.081 [0.000, 0.189] | 0.861 [0.817, 0.901] | 126/163 [0.70, 0.83] | 3/37 [0.02, 0.22] |
| No-ZKC ablation | 0.964 [0.936, 0.988] | 0.816 [0.808, 0.827] | 0.955 [0.891, 0.995] | 0.884 [0.869, 0.897] | 156/163 [0.91, 0.98] | 36/37 [0.86, 1.00] |
| Fixed 0.15 | 0.313 [0.245, 0.387] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.477 [0.394, 0.558] | 51/163 [0.24, 0.39] | 0/37 [0.00, 0.09] |
| Hoeffding (held-out cal.) | 0.723 [0.654, 0.790] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.839 [0.791, 0.883] | 118/163 [0.65, 0.79] | 0/37 [0.00, 0.09] |
| Wilson (held-out cal.) | 0.734 [0.664, 0.801] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.847 [0.798, 0.889] | 119/163 [0.66, 0.80] | 0/37 [0.00, 0.09] |
| Golden-reference PI (held-out cal.) | 0.790 [0.725, 0.849] | 0.990 [0.986, 0.994] | 0.035 [0.023, 0.050] | 0.879 [0.837, 0.915] | 128/163 [0.71, 0.85] | 0/37 [0.00, 0.09] |

### Detectable faults only (133 faulty, 37 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.930 [0.885, 0.970] | 0.993 [0.985, 1.000] | 0.023 [0.000, 0.050] | 0.961 [0.936, 0.981] | 123/133 [0.87, 0.96] | 0/37 [0.00, 0.09] |
| Calibrated survival anchor (ours) | 0.947 [0.902, 0.977] | 0.998 [0.995, 1.000] | 0.008 [0.001, 0.017] | 0.972 [0.948, 0.988] | 126/133 [0.89, 0.98] | 0/37 [0.00, 0.09] |
| Derived anchor, compiled volume (ablation) | 0.764 [0.693, 0.831] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.866 [0.818, 0.908] | 102/133 [0.69, 0.84] | 0/37 [0.00, 0.09] |
| Differential-probe anchor (ablation) | 0.987 [0.967, 0.999] | 0.814 [0.795, 0.837] | 0.810 [0.693, 0.911] | 0.892 [0.878, 0.907] | 132/133 [0.96, 1.00] | 29/37 [0.62, 0.90] |
| Heuristic anchor (CLI, legacy) | 0.936 [0.892, 0.974] | 0.976 [0.948, 1.000] | 0.081 [0.000, 0.189] | 0.956 [0.929, 0.979] | 125/133 [0.88, 0.97] | 3/37 [0.02, 0.22] |
| No-ZKC ablation | 0.992 [0.977, 1.000] | 0.789 [0.781, 0.800] | 0.955 [0.891, 0.995] | 0.879 [0.868, 0.888] | 132/133 [0.96, 1.00] | 36/37 [0.86, 1.00] |
| Fixed 0.15 | 0.384 [0.301, 0.466] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.555 [0.463, 0.636] | 51/133 [0.30, 0.47] | 0/37 [0.00, 0.09] |
| Hoeffding (held-out cal.) | 0.886 [0.832, 0.937] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.939 [0.908, 0.967] | 118/133 [0.82, 0.94] | 0/37 [0.00, 0.09] |
| Wilson (held-out cal.) | 0.899 [0.847, 0.947] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.947 [0.917, 0.973] | 119/133 [0.83, 0.94] | 0/37 [0.00, 0.09] |
| Golden-reference PI (held-out cal.) | 0.954 [0.916, 0.985] | 0.990 [0.986, 0.994] | 0.035 [0.021, 0.050] | 0.971 [0.951, 0.988] | 127/133 [0.90, 0.98] | 0/37 [0.00, 0.09] |

### Equivalent mutants (not bugs; should PASS)

| Strategy | FAIL runs [Wilson CI] |
|---|---|
| Derived anchor (ours) | 0/240 [0.000, 0.016] |
| Calibrated survival anchor (ours) | 0/240 [0.000, 0.016] |
| Derived anchor, compiled volume (ablation) | 0/240 [0.000, 0.016] |
| Differential-probe anchor (ablation) | 237/240 [0.964, 0.996] |
| Heuristic anchor (CLI, legacy) | 0/240 [0.000, 0.016] |
| No-ZKC ablation | 240/240 [0.984, 1.000] |
| Fixed 0.15 | 0/240 [0.000, 0.016] |
| Hoeffding (held-out cal.) | 0/240 [0.000, 0.016] |
| Wilson (held-out cal.) | 0/240 [0.000, 0.016] |
| Golden-reference PI (held-out cal.) | 7/240 [0.014, 0.059] |

### Recall by effect size (TVD from correct output), detectable faults

| Strategy | TVD (0.00, 0.05] n=1 | TVD (0.05, 0.20] n=2 | TVD (0.20, 0.50] n=58 | TVD (0.50, 1.00] n=72 |
|---|---|---|---|---|
| Derived anchor (ours) | 0.000 | 0.479 | 0.876 | 1.000 |
| Calibrated survival anchor (ours) | 0.000 | 0.979 | 0.897 | 1.000 |
| Derived anchor, compiled volume (ablation) | 0.000 | 0.479 | 0.638 | 0.884 |
| Differential-probe anchor (ablation) | 1.000 | 1.000 | 0.969 | 1.000 |
| Heuristic anchor (CLI, legacy) | 0.000 | 0.500 | 0.888 | 1.000 |
| No-ZKC ablation | 1.000 | 1.000 | 0.983 | 1.000 |
| Fixed 0.15 | 0.000 | 0.000 | 0.000 | 0.709 |
| Hoeffding (held-out cal.) | 0.000 | 0.000 | 0.807 | 0.986 |
| Wilson (held-out cal.) | 0.000 | 0.000 | 0.821 | 1.000 |
| Golden-reference PI (held-out cal.) | 0.792 | 1.000 | 0.897 | 1.000 |

### By algorithm family (full suite, pooled runs)

| Family | faulty / correct | Derived anchor (ours) recall / FF | Calibrated survival anchor (ours) recall / FF | Derived anchor, compiled volume (ablation) recall / FF | Golden-reference PI (held-out cal.) recall / FF | Wilson (held-out cal.) recall / FF |
|---|---|---|---|---|---|---|
| adder | 25 / 5 | 0.64 / 0.00 | 0.64 / 0.00 | 0.63 / 0.00 | 0.65 / 0.08 | 0.64 / 0.00 |
| bv | 23 / 5 | 0.87 / 0.00 | 0.87 / 0.00 | 0.86 / 0.00 | 0.88 / 0.03 | 0.87 / 0.00 |
| dj | 28 / 6 | 0.82 / 0.00 | 0.82 / 0.00 | 0.82 / 0.00 | 0.82 / 0.05 | 0.82 / 0.00 |
| ghz | 27 / 6 | 0.70 / 0.00 | 0.74 / 0.02 | 0.61 / 0.00 | 0.74 / 0.02 | 0.70 / 0.00 |
| grover | 30 / 7 | 0.94 / 0.12 | 0.93 / 0.01 | 0.54 / 0.00 | 0.93 / 0.01 | 0.75 / 0.00 |
| qaoa | 3 / 1 | 1.00 / 0.00 | 1.00 / 0.12 | 0.49 / 0.00 | 1.00 / 0.04 | 1.00 / 0.00 |
| qft | 3 / 1 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 |
| qpe | 24 / 6 | 0.62 / 0.00 | 0.71 / 0.00 | 0.37 / 0.00 | 0.75 / 0.03 | 0.67 / 0.00 |

### Derived anchor (ours) vs others (paired, same runs, full suite)

| Other | Circuits only ours gets right | Only other right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Calibrated survival anchor (ours) | 0 | 4 | 0.125 (0.75) | -0.019 [-0.040, -0.002] | 0.015 [-0.008, 0.042] |
| Derived anchor, compiled volume (ablation) | 21 | 0 | 9.54e-07 (7.63e-06) | 0.137 [0.089, 0.188] | 0.023 [0.000, 0.050] |
| Differential-probe anchor (ablation) | 29 | 29 | 1 (1) | -0.168 [-0.224, -0.116] | -0.787 [-0.887, -0.671] |
| Heuristic anchor (CLI, legacy) | 3 | 3 | 1 (1) | -0.010 [-0.023, -0.000] | -0.059 [-0.133, 0.000] |
| No-ZKC ablation | 36 | 33 | 0.81 (1) | -0.204 [-0.266, -0.147] | -0.932 [-0.980, -0.865] |
| Fixed 0.15 | 72 | 0 | 4.24e-22 (3.81e-21) | 0.447 [0.371, 0.525] | 0.023 [0.000, 0.050] |
| Hoeffding (held-out cal.) | 7 | 2 | 0.18 (0.898) | 0.038 [0.007, 0.073] | 0.023 [0.000, 0.050] |
| Wilson (held-out cal.) | 6 | 2 | 0.289 (1) | 0.026 [-0.001, 0.058] | 0.023 [0.000, 0.050] |
| Golden-reference PI (held-out cal.) | 0 | 5 | 0.0625 (0.438) | -0.029 [-0.053, -0.010] | -0.012 [-0.039, 0.019] |

### Calibrated survival anchor (ours) vs others (paired, same runs, full suite)

| Other | Circuits only ours gets right | Only other right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Derived anchor (ours) | 4 | 0 | 0.125 (0.625) | 0.019 [0.002, 0.040] | -0.015 [-0.042, 0.008] |
| Derived anchor, compiled volume (ablation) | 25 | 0 | 5.96e-08 (4.77e-07) | 0.156 [0.104, 0.212] | 0.008 [0.001, 0.017] |
| Differential-probe anchor (ablation) | 29 | 25 | 0.683 (1) | -0.149 [-0.203, -0.099] | -0.802 [-0.902, -0.685] |
| Heuristic anchor (CLI, legacy) | 5 | 1 | 0.219 (0.875) | 0.009 [-0.012, 0.030] | -0.073 [-0.176, 0.006] |
| No-ZKC ablation | 36 | 29 | 0.457 (1) | -0.185 [-0.246, -0.129] | -0.947 [-0.988, -0.880] |
| Fixed 0.15 | 76 | 0 | 2.65e-23 (2.38e-22) | 0.466 [0.388, 0.545] | 0.008 [0.001, 0.017] |
| Hoeffding (held-out cal.) | 9 | 0 | 0.00391 (0.0273) | 0.056 [0.026, 0.093] | 0.008 [0.001, 0.017] |
| Wilson (held-out cal.) | 8 | 0 | 0.00781 (0.0469) | 0.045 [0.018, 0.078] | 0.008 [0.001, 0.017] |
| Golden-reference PI (held-out cal.) | 0 | 1 | 1 (1) | -0.010 [-0.022, -0.003] | -0.027 [-0.044, -0.011] |

### Per-circuit fail rate (derived / calibrated)

| Circuit | Class | Mutation | TVD | derived fail rate | calibrated fail rate |
|---|---|---|---|---|---|
| add-0p3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-0p3_m0 | logic | delete x@1 | 1.000 | 1.000 | 1.000 |
| add-0p3_m1 | invisible | swap control/target cx@4 | 0.000 | 0.000 | 0.000 |
| add-0p3_m2 | invisible | retarget x q3->q1@1 | 0.000 | 0.000 | 0.000 |
| add-0p3_m3 | invisible | insert z q1@3 | 0.000 | 0.000 | 0.000 |
| add-0p3_m4 | logic | replace x->z@1 | 1.000 | 1.000 | 1.000 |
| add-1p1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-1p1_m0 | invisible | insert z q1@5 | 0.000 | 0.000 | 0.000 |
| add-1p1_m1 | logic | replace x->h@0 | 0.500 | 1.000 | 1.000 |
| add-1p1_m2 | logic | delete ccx@2 | 1.000 | 1.000 | 1.000 |
| add-1p1_m3 | logic | retarget x q0->q3@0 | 1.000 | 1.000 | 1.000 |
| add-1p1_m4 | invisible | swap control/target cx@3 | 0.000 | 0.000 | 0.000 |
| add-1p2_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-1p2_m0 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| add-1p2_m1 | invisible | delete cx@3 | 0.000 | 0.000 | 0.000 |
| add-1p2_m2 | logic | replace x->z@0 | 1.000 | 1.000 | 1.000 |
| add-1p2_m3 | invisible | insert h q1@5 | 0.000 | 0.000 | 0.000 |
| add-1p2_m4 | invisible | retarget x q3->q1@1 | 0.000 | 0.000 | 0.000 |
| add-2p3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-2p3_m0 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| add-2p3_m1 | logic | insert h q1@2 | 0.500 | 1.000 | 1.000 |
| add-2p3_m2 | invisible | delete ccx@3 | 0.000 | 0.000 | 0.000 |
| add-2p3_m3 | logic | retarget x q3->q0@2 | 1.000 | 1.000 | 1.000 |
| add-2p3_m4 | logic | replace x->h@0 | 0.500 | 1.000 | 1.000 |
| add-3p1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-3p1_m0 | logic | replace x->z@2 | 1.000 | 1.000 | 1.000 |
| add-3p1_m1 | logic | retarget x q0->q1@0 | 1.000 | 1.000 | 1.000 |
| add-3p1_m2 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| add-3p1_m3 | logic | insert x q2@1 | 1.000 | 1.000 | 1.000 |
| add-3p1_m4 | logic | delete x@2 | 1.000 | 1.000 | 1.000 |
| bv-s1001_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s1001_m0 | logic | delete cx@6 | 1.000 | 1.000 | 1.000 |
| bv-s1001_m1 | logic | replace h->z@11 | 0.500 | 1.000 | 1.000 |
| bv-s1001_m2 | logic | retarget h q1->q0@9 | 0.750 | 1.000 | 1.000 |
| bv-s1001_m3 | logic | insert h q4@0 | 0.500 | 1.000 | 1.000 |
| bv-s1001_m4 | logic | swap control/target cx@7 | 1.000 | 1.000 | 1.000 |
| bv-s101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s101_m0 | logic | delete h@7 | 0.500 | 1.000 | 1.000 |
| bv-s101_m1 | invisible | insert z q1@10 | 0.000 | 0.000 | 0.000 |
| bv-s101_m2 | logic | replace h->x@4 | 0.500 | 1.000 | 1.000 |
| bv-s101_m3 | logic | retarget h q1->q2@2 | 0.750 | 1.000 | 1.000 |
| bv-s101_m4 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| bv-s110101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s110101_m0 | logic | swap control/target cx@10 | 1.000 | 1.000 | 1.000 |
| bv-s110101_m1 | logic | retarget h q4->q1@5 | 0.750 | 1.000 | 1.000 |
| bv-s110101_m2 | logic | replace h->z@14 | 0.500 | 1.000 | 1.000 |
| bv-s110101_m3 | invisible | insert h q6@18 | 0.000 | 0.000 | 0.000 |
| bv-s110101_m4 | logic | delete h@17 | 0.500 | 1.000 | 1.000 |
| bv-s11010_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s11010_m0 | logic | replace h->x@1 | 0.500 | 1.000 | 1.000 |
| bv-s11010_m1 | logic | retarget h q3->q2@13 | 0.750 | 1.000 | 1.000 |
| bv-s11010_m2 | invisible | insert z q0@15 | 0.000 | 0.000 | 0.000 |
| bv-s11010_m3 | logic | swap control/target cx@7 | 1.000 | 1.000 | 1.000 |
| bv-s11010_m4 | logic | delete h@5 | 0.500 | 1.000 | 1.000 |
| bv_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv_missing_hadamard | logic | missing_hadamard | 0.937 | 1.000 | 1.000 |
| bv_wrong_cnot | logic | wrong_cnot | 1.000 | 1.000 | 1.000 |
| bv_wrong_secret | logic | wrong_secret | 1.000 | 1.000 | 1.000 |
| dj2-bal11_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj2-bal11_m0 | logic | replace x->z@0 | 1.000 | 1.000 | 1.000 |
| dj2-bal11_m1 | logic | retarget h q1->q0@7 | 0.750 | 1.000 | 1.000 |
| dj2-bal11_m2 | logic | insert h q0@0 | 0.500 | 1.000 | 1.000 |
| dj2-bal11_m3 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| dj2-bal11_m4 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| dj3-bal101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj3-bal101_m0 | logic | retarget h q3->q1@4 | 0.750 | 1.000 | 1.000 |
| dj3-bal101_m1 | logic | insert z q3@6 | 1.000 | 1.000 | 1.000 |
| dj3-bal101_m2 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| dj3-bal101_m3 | logic | replace h->x@9 | 0.500 | 1.000 | 1.000 |
| dj3-bal101_m4 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| dj3-const1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj3-const1_m0 | invisible | retarget x q3->q0@5 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m1 | invisible | delete x@5 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m2 | invisible | insert z q3@0 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m3 | logic | replace h->t@8 | 0.500 | 1.000 | 1.000 |
| dj3-const1_m4 | logic | retarget h q1->q3@2 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj4-bal1011_m0 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_m1 | logic | retarget h q3->q0@4 | 0.750 | 1.000 | 1.000 |
| dj4-bal1011_m2 | logic | swap control/target cx@8 | 1.000 | 1.000 | 1.000 |
| dj4-bal1011_m3 | logic | replace h->x@3 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_m4 | invisible | insert z q2@3 | 0.000 | 0.000 | 0.000 |
| dj4-const0_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj4-const0_m0 | logic | retarget h q2->q3@3 | 0.750 | 1.000 | 1.000 |
| dj4-const0_m1 | logic | replace h->t@6 | 0.500 | 1.000 | 1.000 |
| dj4-const0_m2 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| dj4-const0_m3 | invisible | insert x q1@5 | 0.000 | 0.000 | 0.000 |
| dj4-const0_m4 | logic | retarget x q4->q1@0 | 1.000 | 1.000 | 1.000 |
| dj_constant_function | logic | constant_function | 1.000 | 1.000 | 1.000 |
| dj_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj_incomplete_oracle | logic | incomplete_oracle | 1.000 | 1.000 | 1.000 |
| dj_wrong_measurement | logic | wrong_measurement | 0.750 | 1.000 | 1.000 |
| ghz3-star_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz3-star_m0 | logic | delete cx@2 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m1 | logic | swap control/target cx@2 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m2 | invisible | insert z q2@2 | 0.000 | 0.000 | 0.000 |
| ghz3-star_m3 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m4 | logic | replace h->t@0 | 0.500 | 0.000 | 0.000 |
| ghz4-chain_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz4-chain_m0 | logic | swap control/target cx@1 | 0.500 | 1.000 | 1.000 |
| ghz4-chain_m1 | logic | insert x q1@4 | 1.000 | 1.000 | 1.000 |
| ghz4-chain_m2 | logic | delete cx@1 | 0.500 | 1.000 | 1.000 |
| ghz4-chain_m3 | logic | replace h->z@0 | 0.500 | 0.000 | 0.000 |
| ghz4-chain_m4 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz5-star_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz5-star_m0 | logic | insert x q1@5 | 1.000 | 1.000 | 1.000 |
| ghz5-star_m1 | logic | delete cx@2 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m2 | logic | swap control/target cx@3 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m3 | logic | retarget h q0->q3@0 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m4 | logic | replace h->s@0 | 0.500 | 0.000 | 0.000 |
| ghz6-chain_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz6-chain_m0 | logic | delete cx@3 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m1 | logic | replace h->z@0 | 0.500 | 0.000 | 0.000 |
| ghz6-chain_m2 | logic | swap control/target cx@3 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m3 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m4 | logic | insert x q2@0 | 1.000 | 1.000 | 1.000 |
| ghz7-star_correct | correct |  | 0.000 | 0.000 | 0.083 |
| ghz7-star_m0 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz7-star_m1 | invisible | insert z q4@5 | 0.000 | 0.000 | 0.083 |
| ghz7-star_m2 | logic | replace h->x@0 | 0.500 | 0.000 | 0.000 |
| ghz7-star_m3 | logic | swap control/target cx@5 | 0.500 | 1.000 | 1.000 |
| ghz7-star_m4 | logic | delete cx@1 | 0.500 | 1.000 | 1.000 |
| ghz_correct | correct |  | 0.000 | 0.000 | 0.042 |
| ghz_decoherence | noise | decoherence | 0.000 | 0.000 | 0.958 |
| ghz_missing_cnot | logic | missing_cnot | 0.500 | 1.000 | 1.000 |
| grover2q-m00_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m00_m0 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| grover2q-m00_m1 | logic | replace x->s@6 | 1.000 | 1.000 | 1.000 |
| grover2q-m00_m3 | invisible | retarget x q1->q0@13 | 0.000 | 0.000 | 0.000 |
| grover2q-m00_m4 | logic | insert h q1@13 | 0.500 | 1.000 | 1.000 |
| grover2q-m01_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m01_m1 | logic | delete x@8 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m2 | logic | retarget x q1->q0@8 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m3 | logic | replace x->y@11 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m4 | logic | insert z q1@7 | 1.000 | 1.000 | 1.000 |
| grover2q-m10_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m10_m0 | logic | delete cz@3 | 0.750 | 1.000 | 1.000 |
| grover2q-m10_m1 | logic | replace h->y@1 | 0.500 | 1.000 | 1.000 |
| grover2q-m10_m3 | logic | insert x q0@7 | 1.000 | 1.000 | 1.000 |
| grover2q-m10_m4 | logic | retarget x q0->q1@4 | 1.000 | 1.000 | 1.000 |
| grover3q-m011_correct | correct |  | 0.000 | 0.250 | 0.000 |
| grover3q-m011_m0 | logic | insert z q1@35 | 0.937 | 1.000 | 1.000 |
| grover3q-m011_m1 | logic | delete h@8 | 0.727 | 1.000 | 1.000 |
| grover3q-m011_m2 | logic | retarget h q2->q0@14 | 0.844 | 1.000 | 1.000 |
| grover3q-m011_m3 | logic | replace h->s@40 | 0.406 | 1.000 | 1.000 |
| grover3q-m011_m4 | logic | insert z q1@24 | 0.562 | 1.000 | 1.000 |
| grover3q-m101_correct | correct |  | 0.000 | 0.333 | 0.042 |
| grover3q-m101_m0 | logic | delete h@42 | 0.406 | 1.000 | 1.000 |
| grover3q-m101_m1 | logic | insert x q0@16 | 0.562 | 1.000 | 1.000 |
| grover3q-m101_m2 | logic | replace h->z@20 | 0.406 | 1.000 | 1.000 |
| grover3q-m101_m3 | logic | retarget x q2->q0@13 | 0.937 | 1.000 | 1.000 |
| grover3q-m101_m4 | logic | delete h@28 | 0.719 | 1.000 | 1.000 |
| grover3q-m110_correct | correct |  | 0.000 | 0.250 | 0.000 |
| grover3q-m110_m0 | logic | insert z q0@30 | 0.937 | 1.000 | 1.000 |
| grover3q-m110_m1 | invisible | retarget x q0->q1@3 | 0.000 | 0.167 | 0.000 |
| grover3q-m110_m2 | logic | delete h@4 | 0.383 | 1.000 | 1.000 |
| grover3q-m110_m3 | logic | replace h->z@30 | 0.406 | 1.000 | 1.000 |
| grover3q-m110_m4 | logic | insert z q1@10 | 0.562 | 1.000 | 1.000 |
| grover_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover_missing_diffusion | logic | missing_diffusion | 0.750 | 1.000 | 1.000 |
| grover_wrong_angle | logic | wrong_angle | 0.146 | 0.958 | 1.000 |
| grover_wrong_oracle | logic | wrong_oracle | 1.000 | 1.000 | 1.000 |
| qaoa_correct | correct |  | 0.000 | 0.000 | 0.125 |
| qaoa_insufficient_depth | logic | insufficient_depth | 0.514 | 1.000 | 1.000 |
| qaoa_wrong_gamma | logic | wrong_gamma | 0.589 | 1.000 | 1.000 |
| qaoa_wrong_problem | logic | wrong_problem | 0.808 | 1.000 | 1.000 |
| qft_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qft_missing_h | logic | missing_h | 0.500 | 0.000 | 0.000 |
| qft_missing_swap | invisible | missing_swap | 0.000 | 0.000 | 0.000 |
| qft_wrong_phase | invisible | wrong_phase | 0.000 | 0.000 | 0.000 |
| qpe3-k1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k1_m0 | logic | replace h->y@8 | 0.500 | 1.000 | 1.000 |
| qpe3-k1_m1 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| qpe3-k1_m2 | logic | angle x1.5 cp@11 | 0.038 | 0.000 | 0.000 |
| qpe3-k1_m4 | logic | insert x q3@1 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k3_m0 | logic | retarget h q2->q1@13 | 0.750 | 1.000 | 1.000 |
| qpe3-k3_m1 | logic | insert z q0@4 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_m3 | logic | delete cp@6 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_m4 | logic | replace h->y@10 | 0.500 | 1.000 | 1.000 |
| qpe3-k5_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k5_m0 | invisible | insert x q3@8 | 0.000 | 0.000 | 0.000 |
| qpe3-k5_m1 | logic | retarget h q1->q0@10 | 0.750 | 1.000 | 1.000 |
| qpe3-k5_m3 | logic | replace h->t@2 | 0.500 | 1.000 | 1.000 |
| qpe3-k5_m4 | invisible | angle x1.1 cp@12 | 0.000 | 0.000 | 0.000 |
| qpe3-k6_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k6_m0 | logic | delete x@0 | 1.000 | 1.000 | 1.000 |
| qpe3-k6_m1 | logic | replace h->x@8 | 0.500 | 1.000 | 1.000 |
| qpe3-k6_m2 | invisible | angle x0.5 cp@11 | 0.000 | 0.000 | 0.000 |
| qpe3-k6_m4 | invisible | insert x q1@3 | 0.000 | 0.000 | 0.000 |
| qpe4-k11_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe4-k11_m0 | logic | angle x1.5 cp@12 | 0.146 | 0.000 | 0.958 |
| qpe4-k11_m1 | logic | retarget h q0->q3@11 | 0.963 | 1.000 | 1.000 |
| qpe4-k11_m3 | invisible | insert z q2@0 | 0.000 | 0.000 | 0.000 |
| qpe4-k11_m4 | logic | replace h->z@20 | 0.500 | 0.375 | 1.000 |
| qpe4-k5_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe4-k5_m0 | logic | replace h->s@20 | 0.500 | 0.417 | 1.000 |
| qpe4-k5_m2 | invisible | angle x1.5 cp@18 | 0.000 | 0.000 | 0.000 |
| qpe4-k5_m3 | logic | insert h q3@10 | 0.927 | 1.000 | 1.000 |
| qpe4-k5_m4 | logic | retarget x q4->q0@0 | 1.000 | 1.000 | 1.000 |

## 4096 shots


### Full suite (163 faulty, 37 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.766 [0.700, 0.828] | 0.985 [0.967, 1.000] | 0.052 [0.000, 0.115] | 0.862 [0.818, 0.901] | 126/163 [0.70, 0.83] | 2/37 [0.01, 0.18] |
| Calibrated survival anchor (ours) | 0.781 [0.714, 0.842] | 0.994 [0.987, 1.000] | 0.020 [0.000, 0.046] | 0.875 [0.832, 0.913] | 127/163 [0.71, 0.84] | 0/37 [0.00, 0.09] |
| Derived anchor, compiled volume (ablation) | 0.632 [0.556, 0.706] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.775 [0.715, 0.828] | 104/163 [0.56, 0.71] | 0/37 [0.00, 0.09] |
| Differential-probe anchor (ablation) | 0.941 [0.904, 0.973] | 0.829 [0.812, 0.848] | 0.856 [0.742, 0.950] | 0.881 [0.859, 0.901] | 154/163 [0.90, 0.97] | 32/37 [0.71, 0.95] |
| Heuristic anchor (CLI, legacy) | 0.770 [0.704, 0.833] | 0.977 [0.950, 1.000] | 0.081 [0.000, 0.189] | 0.861 [0.817, 0.901] | 126/163 [0.70, 0.83] | 3/37 [0.02, 0.22] |
| No-ZKC ablation | 0.962 [0.932, 0.988] | 0.817 [0.808, 0.828] | 0.950 [0.883, 0.998] | 0.883 [0.867, 0.898] | 156/163 [0.91, 0.98] | 35/37 [0.82, 0.99] |
| Fixed 0.15 | 0.313 [0.239, 0.380] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.477 [0.386, 0.551] | 51/163 [0.24, 0.39] | 0/37 [0.00, 0.09] |
| Hoeffding (held-out cal.) | 0.724 [0.656, 0.791] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.840 [0.792, 0.883] | 118/163 [0.65, 0.79] | 0/37 [0.00, 0.09] |
| Wilson (held-out cal.) | 0.732 [0.663, 0.798] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.845 [0.797, 0.888] | 119/163 [0.66, 0.80] | 0/37 [0.00, 0.09] |
| Golden-reference PI (held-out cal.) | 0.791 [0.727, 0.851] | 0.990 [0.985, 0.994] | 0.035 [0.021, 0.051] | 0.880 [0.838, 0.915] | 128/163 [0.71, 0.85] | 0/37 [0.00, 0.09] |

### Detectable faults only (133 faulty, 37 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.935 [0.890, 0.972] | 0.985 [0.967, 1.000] | 0.052 [0.000, 0.115] | 0.959 [0.933, 0.980] | 125/133 [0.88, 0.97] | 2/37 [0.01, 0.18] |
| Calibrated survival anchor (ours) | 0.949 [0.909, 0.981] | 0.994 [0.986, 1.000] | 0.020 [0.000, 0.046] | 0.971 [0.949, 0.988] | 126/133 [0.89, 0.98] | 0/37 [0.00, 0.09] |
| Derived anchor, compiled volume (ablation) | 0.775 [0.704, 0.840] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.873 [0.826, 0.913] | 104/133 [0.70, 0.85] | 0/37 [0.00, 0.09] |
| Differential-probe anchor (ablation) | 0.992 [0.977, 1.000] | 0.806 [0.789, 0.828] | 0.856 [0.740, 0.954] | 0.890 [0.877, 0.904] | 132/133 [0.96, 1.00] | 32/37 [0.71, 0.95] |
| Heuristic anchor (CLI, legacy) | 0.936 [0.892, 0.974] | 0.976 [0.948, 1.000] | 0.081 [0.000, 0.189] | 0.956 [0.929, 0.979] | 125/133 [0.88, 0.97] | 3/37 [0.02, 0.22] |
| No-ZKC ablation | 0.992 [0.977, 1.000] | 0.790 [0.781, 0.802] | 0.950 [0.878, 0.998] | 0.880 [0.870, 0.889] | 132/133 [0.96, 1.00] | 35/37 [0.82, 0.99] |
| Fixed 0.15 | 0.383 [0.301, 0.474] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.554 [0.462, 0.643] | 51/133 [0.30, 0.47] | 0/37 [0.00, 0.09] |
| Hoeffding (held-out cal.) | 0.887 [0.827, 0.940] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.940 [0.905, 0.969] | 118/133 [0.82, 0.94] | 0/37 [0.00, 0.09] |
| Wilson (held-out cal.) | 0.897 [0.842, 0.943] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.945 [0.914, 0.971] | 119/133 [0.83, 0.94] | 0/37 [0.00, 0.09] |
| Golden-reference PI (held-out cal.) | 0.955 [0.918, 0.985] | 0.990 [0.985, 0.994] | 0.035 [0.021, 0.051] | 0.972 [0.952, 0.988] | 127/133 [0.90, 0.98] | 0/37 [0.00, 0.09] |

### Equivalent mutants (not bugs; should PASS)

| Strategy | FAIL runs [Wilson CI] |
|---|---|
| Derived anchor (ours) | 0/240 [0.000, 0.016] |
| Calibrated survival anchor (ours) | 1/240 [0.001, 0.023] |
| Derived anchor, compiled volume (ablation) | 0/240 [0.000, 0.016] |
| Differential-probe anchor (ablation) | 239/240 [0.977, 0.999] |
| Heuristic anchor (CLI, legacy) | 0/240 [0.000, 0.016] |
| No-ZKC ablation | 240/240 [0.984, 1.000] |
| Fixed 0.15 | 0/240 [0.000, 0.016] |
| Hoeffding (held-out cal.) | 0/240 [0.000, 0.016] |
| Wilson (held-out cal.) | 0/240 [0.000, 0.016] |
| Golden-reference PI (held-out cal.) | 2/240 [0.002, 0.030] |

### Recall by effect size (TVD from correct output), detectable faults

| Strategy | TVD (0.00, 0.05] n=1 | TVD (0.05, 0.20] n=2 | TVD (0.20, 0.50] n=58 | TVD (0.50, 1.00] n=72 |
|---|---|---|---|---|
| Derived anchor (ours) | 0.000 | 0.500 | 0.885 | 1.000 |
| Calibrated survival anchor (ours) | 0.000 | 1.000 | 0.900 | 1.000 |
| Derived anchor, compiled volume (ablation) | 0.000 | 0.500 | 0.649 | 0.895 |
| Differential-probe anchor (ablation) | 1.000 | 1.000 | 0.982 | 1.000 |
| Heuristic anchor (CLI, legacy) | 0.000 | 0.500 | 0.889 | 1.000 |
| No-ZKC ablation | 1.000 | 1.000 | 0.983 | 1.000 |
| Fixed 0.15 | 0.000 | 0.000 | 0.000 | 0.708 |
| Hoeffding (held-out cal.) | 0.000 | 0.000 | 0.810 | 0.986 |
| Wilson (held-out cal.) | 0.000 | 0.000 | 0.815 | 1.000 |
| Golden-reference PI (held-out cal.) | 1.000 | 1.000 | 0.897 | 1.000 |

### By algorithm family (full suite, pooled runs)

| Family | faulty / correct | Derived anchor (ours) recall / FF | Calibrated survival anchor (ours) recall / FF | Derived anchor, compiled volume (ablation) recall / FF | Golden-reference PI (held-out cal.) recall / FF | Wilson (held-out cal.) recall / FF |
|---|---|---|---|---|---|---|
| adder | 25 / 5 | 0.64 / 0.00 | 0.64 / 0.00 | 0.64 / 0.00 | 0.65 / 0.05 | 0.64 / 0.00 |
| bv | 23 / 5 | 0.87 / 0.00 | 0.87 / 0.00 | 0.87 / 0.00 | 0.88 / 0.03 | 0.87 / 0.00 |
| dj | 28 / 6 | 0.82 / 0.00 | 0.82 / 0.00 | 0.82 / 0.00 | 0.83 / 0.01 | 0.82 / 0.00 |
| ghz | 27 / 6 | 0.70 / 0.00 | 0.75 / 0.06 | 0.62 / 0.00 | 0.74 / 0.02 | 0.70 / 0.00 |
| grover | 30 / 7 | 0.95 / 0.27 | 0.93 / 0.00 | 0.56 / 0.00 | 0.94 / 0.07 | 0.74 / 0.00 |
| qaoa | 3 / 1 | 1.00 / 0.00 | 1.00 / 0.38 | 0.56 / 0.00 | 1.00 / 0.04 | 1.00 / 0.00 |
| qft | 3 / 1 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 |
| qpe | 24 / 6 | 0.64 / 0.00 | 0.71 / 0.00 | 0.38 / 0.00 | 0.76 / 0.03 | 0.67 / 0.00 |

### Derived anchor (ours) vs others (paired, same runs, full suite)

| Other | Circuits only ours gets right | Only other right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Calibrated survival anchor (ours) | 1 | 4 | 0.375 (1) | -0.015 [-0.036, 0.002] | 0.032 [-0.025, 0.100] |
| Derived anchor, compiled volume (ablation) | 22 | 2 | 3.59e-05 (0.000287) | 0.134 [0.086, 0.186] | 0.052 [0.000, 0.115] |
| Differential-probe anchor (ablation) | 30 | 28 | 0.896 (1) | -0.175 [-0.232, -0.120] | -0.804 [-0.911, -0.686] |
| Heuristic anchor (CLI, legacy) | 1 | 0 | 1 (1) | -0.004 [-0.011, 0.000] | -0.029 [-0.066, 0.000] |
| No-ZKC ablation | 33 | 30 | 0.801 (1) | -0.196 [-0.254, -0.139] | -0.899 [-0.971, -0.813] |
| Fixed 0.15 | 75 | 2 | 3.98e-20 (3.58e-19) | 0.453 [0.374, 0.524] | 0.052 [0.000, 0.115] |
| Hoeffding (held-out cal.) | 8 | 2 | 0.109 (0.766) | 0.042 [0.013, 0.077] | 0.052 [0.000, 0.115] |
| Wilson (held-out cal.) | 7 | 2 | 0.18 (1) | 0.035 [0.008, 0.066] | 0.052 [0.000, 0.115] |
| Golden-reference PI (held-out cal.) | 1 | 5 | 0.219 (1) | -0.025 [-0.049, -0.005] | 0.017 [-0.037, 0.084] |

### Calibrated survival anchor (ours) vs others (paired, same runs, full suite)

| Other | Circuits only ours gets right | Only other right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Derived anchor (ours) | 4 | 1 | 0.375 (1) | 0.015 [-0.002, 0.036] | -0.032 [-0.100, 0.025] |
| Derived anchor, compiled volume (ablation) | 23 | 0 | 2.38e-07 (1.91e-06) | 0.149 [0.097, 0.202] | 0.020 [0.000, 0.047] |
| Differential-probe anchor (ablation) | 32 | 27 | 0.603 (1) | -0.160 [-0.215, -0.107] | -0.836 [-0.931, -0.721] |
| Heuristic anchor (CLI, legacy) | 5 | 1 | 0.219 (1) | 0.011 [-0.009, 0.033] | -0.061 [-0.162, 0.020] |
| No-ZKC ablation | 35 | 29 | 0.532 (1) | -0.180 [-0.240, -0.125] | -0.930 [-0.985, -0.859] |
| Fixed 0.15 | 76 | 0 | 2.65e-23 (2.38e-22) | 0.468 [0.391, 0.541] | 0.020 [0.000, 0.047] |
| Hoeffding (held-out cal.) | 9 | 0 | 0.00391 (0.0273) | 0.058 [0.025, 0.094] | 0.020 [0.000, 0.047] |
| Wilson (held-out cal.) | 8 | 0 | 0.00781 (0.0469) | 0.050 [0.020, 0.084] | 0.020 [0.000, 0.047] |
| Golden-reference PI (held-out cal.) | 0 | 1 | 1 (1) | -0.010 [-0.025, -0.000] | -0.015 [-0.041, 0.017] |

### Per-circuit fail rate (derived / calibrated)

| Circuit | Class | Mutation | TVD | derived fail rate | calibrated fail rate |
|---|---|---|---|---|---|
| add-0p3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-0p3_m0 | logic | delete x@1 | 1.000 | 1.000 | 1.000 |
| add-0p3_m1 | invisible | swap control/target cx@4 | 0.000 | 0.000 | 0.000 |
| add-0p3_m2 | invisible | retarget x q3->q1@1 | 0.000 | 0.000 | 0.000 |
| add-0p3_m3 | invisible | insert z q1@3 | 0.000 | 0.000 | 0.000 |
| add-0p3_m4 | logic | replace x->z@1 | 1.000 | 1.000 | 1.000 |
| add-1p1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-1p1_m0 | invisible | insert z q1@5 | 0.000 | 0.000 | 0.000 |
| add-1p1_m1 | logic | replace x->h@0 | 0.500 | 1.000 | 1.000 |
| add-1p1_m2 | logic | delete ccx@2 | 1.000 | 1.000 | 1.000 |
| add-1p1_m3 | logic | retarget x q0->q3@0 | 1.000 | 1.000 | 1.000 |
| add-1p1_m4 | invisible | swap control/target cx@3 | 0.000 | 0.000 | 0.000 |
| add-1p2_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-1p2_m0 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| add-1p2_m1 | invisible | delete cx@3 | 0.000 | 0.000 | 0.000 |
| add-1p2_m2 | logic | replace x->z@0 | 1.000 | 1.000 | 1.000 |
| add-1p2_m3 | invisible | insert h q1@5 | 0.000 | 0.000 | 0.000 |
| add-1p2_m4 | invisible | retarget x q3->q1@1 | 0.000 | 0.000 | 0.000 |
| add-2p3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-2p3_m0 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| add-2p3_m1 | logic | insert h q1@2 | 0.500 | 1.000 | 1.000 |
| add-2p3_m2 | invisible | delete ccx@3 | 0.000 | 0.000 | 0.000 |
| add-2p3_m3 | logic | retarget x q3->q0@2 | 1.000 | 1.000 | 1.000 |
| add-2p3_m4 | logic | replace x->h@0 | 0.500 | 1.000 | 1.000 |
| add-3p1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| add-3p1_m0 | logic | replace x->z@2 | 1.000 | 1.000 | 1.000 |
| add-3p1_m1 | logic | retarget x q0->q1@0 | 1.000 | 1.000 | 1.000 |
| add-3p1_m2 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| add-3p1_m3 | logic | insert x q2@1 | 1.000 | 1.000 | 1.000 |
| add-3p1_m4 | logic | delete x@2 | 1.000 | 1.000 | 1.000 |
| bv-s1001_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s1001_m0 | logic | delete cx@6 | 1.000 | 1.000 | 1.000 |
| bv-s1001_m1 | logic | replace h->z@11 | 0.500 | 1.000 | 1.000 |
| bv-s1001_m2 | logic | retarget h q1->q0@9 | 0.750 | 1.000 | 1.000 |
| bv-s1001_m3 | logic | insert h q4@0 | 0.500 | 1.000 | 1.000 |
| bv-s1001_m4 | logic | swap control/target cx@7 | 1.000 | 1.000 | 1.000 |
| bv-s101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s101_m0 | logic | delete h@7 | 0.500 | 1.000 | 1.000 |
| bv-s101_m1 | invisible | insert z q1@10 | 0.000 | 0.000 | 0.000 |
| bv-s101_m2 | logic | replace h->x@4 | 0.500 | 1.000 | 1.000 |
| bv-s101_m3 | logic | retarget h q1->q2@2 | 0.750 | 1.000 | 1.000 |
| bv-s101_m4 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| bv-s110101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s110101_m0 | logic | swap control/target cx@10 | 1.000 | 1.000 | 1.000 |
| bv-s110101_m1 | logic | retarget h q4->q1@5 | 0.750 | 1.000 | 1.000 |
| bv-s110101_m2 | logic | replace h->z@14 | 0.500 | 1.000 | 1.000 |
| bv-s110101_m3 | invisible | insert h q6@18 | 0.000 | 0.000 | 0.000 |
| bv-s110101_m4 | logic | delete h@17 | 0.500 | 1.000 | 1.000 |
| bv-s11010_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv-s11010_m0 | logic | replace h->x@1 | 0.500 | 1.000 | 1.000 |
| bv-s11010_m1 | logic | retarget h q3->q2@13 | 0.750 | 1.000 | 1.000 |
| bv-s11010_m2 | invisible | insert z q0@15 | 0.000 | 0.000 | 0.000 |
| bv-s11010_m3 | logic | swap control/target cx@7 | 1.000 | 1.000 | 1.000 |
| bv-s11010_m4 | logic | delete h@5 | 0.500 | 1.000 | 1.000 |
| bv_correct | correct |  | 0.000 | 0.000 | 0.000 |
| bv_missing_hadamard | logic | missing_hadamard | 0.937 | 1.000 | 1.000 |
| bv_wrong_cnot | logic | wrong_cnot | 1.000 | 1.000 | 1.000 |
| bv_wrong_secret | logic | wrong_secret | 1.000 | 1.000 | 1.000 |
| dj2-bal11_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj2-bal11_m0 | logic | replace x->z@0 | 1.000 | 1.000 | 1.000 |
| dj2-bal11_m1 | logic | retarget h q1->q0@7 | 0.750 | 1.000 | 1.000 |
| dj2-bal11_m2 | logic | insert h q0@0 | 0.500 | 1.000 | 1.000 |
| dj2-bal11_m3 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| dj2-bal11_m4 | logic | swap control/target cx@4 | 1.000 | 1.000 | 1.000 |
| dj3-bal101_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj3-bal101_m0 | logic | retarget h q3->q1@4 | 0.750 | 1.000 | 1.000 |
| dj3-bal101_m1 | logic | insert z q3@6 | 1.000 | 1.000 | 1.000 |
| dj3-bal101_m2 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| dj3-bal101_m3 | logic | replace h->x@9 | 0.500 | 1.000 | 1.000 |
| dj3-bal101_m4 | logic | swap control/target cx@5 | 1.000 | 1.000 | 1.000 |
| dj3-const1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj3-const1_m0 | invisible | retarget x q3->q0@5 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m1 | invisible | delete x@5 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m2 | invisible | insert z q3@0 | 0.000 | 0.000 | 0.000 |
| dj3-const1_m3 | logic | replace h->t@8 | 0.500 | 1.000 | 1.000 |
| dj3-const1_m4 | logic | retarget h q1->q3@2 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj4-bal1011_m0 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_m1 | logic | retarget h q3->q0@4 | 0.750 | 1.000 | 1.000 |
| dj4-bal1011_m2 | logic | swap control/target cx@8 | 1.000 | 1.000 | 1.000 |
| dj4-bal1011_m3 | logic | replace h->x@3 | 0.500 | 1.000 | 1.000 |
| dj4-bal1011_m4 | invisible | insert z q2@3 | 0.000 | 0.000 | 0.000 |
| dj4-const0_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj4-const0_m0 | logic | retarget h q2->q3@3 | 0.750 | 1.000 | 1.000 |
| dj4-const0_m1 | logic | replace h->t@6 | 0.500 | 1.000 | 1.000 |
| dj4-const0_m2 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| dj4-const0_m3 | invisible | insert x q1@5 | 0.000 | 0.000 | 0.000 |
| dj4-const0_m4 | logic | retarget x q4->q1@0 | 1.000 | 1.000 | 1.000 |
| dj_constant_function | logic | constant_function | 1.000 | 1.000 | 1.000 |
| dj_correct | correct |  | 0.000 | 0.000 | 0.000 |
| dj_incomplete_oracle | logic | incomplete_oracle | 1.000 | 1.000 | 1.000 |
| dj_wrong_measurement | logic | wrong_measurement | 0.750 | 1.000 | 1.000 |
| ghz3-star_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz3-star_m0 | logic | delete cx@2 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m1 | logic | swap control/target cx@2 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m2 | invisible | insert z q2@2 | 0.000 | 0.000 | 0.000 |
| ghz3-star_m3 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz3-star_m4 | logic | replace h->t@0 | 0.500 | 0.000 | 0.000 |
| ghz4-chain_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz4-chain_m0 | logic | swap control/target cx@1 | 0.500 | 1.000 | 1.000 |
| ghz4-chain_m1 | logic | insert x q1@4 | 1.000 | 1.000 | 1.000 |
| ghz4-chain_m2 | logic | delete cx@1 | 0.500 | 1.000 | 1.000 |
| ghz4-chain_m3 | logic | replace h->z@0 | 0.500 | 0.000 | 0.000 |
| ghz4-chain_m4 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz5-star_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz5-star_m0 | logic | insert x q1@5 | 1.000 | 1.000 | 1.000 |
| ghz5-star_m1 | logic | delete cx@2 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m2 | logic | swap control/target cx@3 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m3 | logic | retarget h q0->q3@0 | 0.500 | 1.000 | 1.000 |
| ghz5-star_m4 | logic | replace h->s@0 | 0.500 | 0.000 | 0.000 |
| ghz6-chain_correct | correct |  | 0.000 | 0.000 | 0.000 |
| ghz6-chain_m0 | logic | delete cx@3 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m1 | logic | replace h->z@0 | 0.500 | 0.000 | 0.000 |
| ghz6-chain_m2 | logic | swap control/target cx@3 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m3 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz6-chain_m4 | logic | insert x q2@0 | 1.000 | 1.000 | 1.000 |
| ghz7-star_correct | correct |  | 0.000 | 0.000 | 0.167 |
| ghz7-star_m0 | logic | retarget h q0->q1@0 | 0.500 | 1.000 | 1.000 |
| ghz7-star_m1 | invisible | insert z q4@5 | 0.000 | 0.000 | 0.125 |
| ghz7-star_m2 | logic | replace h->x@0 | 0.500 | 0.000 | 0.208 |
| ghz7-star_m3 | logic | swap control/target cx@5 | 0.500 | 1.000 | 1.000 |
| ghz7-star_m4 | logic | delete cx@1 | 0.500 | 1.000 | 1.000 |
| ghz_correct | correct |  | 0.000 | 0.000 | 0.208 |
| ghz_decoherence | noise | decoherence | 0.000 | 0.000 | 1.000 |
| ghz_missing_cnot | logic | missing_cnot | 0.500 | 1.000 | 1.000 |
| grover2q-m00_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m00_m0 | logic | delete h@1 | 0.500 | 1.000 | 1.000 |
| grover2q-m00_m1 | logic | replace x->s@6 | 1.000 | 1.000 | 1.000 |
| grover2q-m00_m3 | invisible | retarget x q1->q0@13 | 0.000 | 0.000 | 0.000 |
| grover2q-m00_m4 | logic | insert h q1@13 | 0.500 | 1.000 | 1.000 |
| grover2q-m01_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m01_m1 | logic | delete x@8 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m2 | logic | retarget x q1->q0@8 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m3 | logic | replace x->y@11 | 1.000 | 1.000 | 1.000 |
| grover2q-m01_m4 | logic | insert z q1@7 | 1.000 | 1.000 | 1.000 |
| grover2q-m10_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover2q-m10_m0 | logic | delete cz@3 | 0.750 | 1.000 | 1.000 |
| grover2q-m10_m1 | logic | replace h->y@1 | 0.500 | 1.000 | 1.000 |
| grover2q-m10_m3 | logic | insert x q0@7 | 1.000 | 1.000 | 1.000 |
| grover2q-m10_m4 | logic | retarget x q0->q1@4 | 1.000 | 1.000 | 1.000 |
| grover3q-m011_correct | correct |  | 0.000 | 0.500 | 0.000 |
| grover3q-m011_m0 | logic | insert z q1@35 | 0.937 | 1.000 | 1.000 |
| grover3q-m011_m1 | logic | delete h@8 | 0.727 | 1.000 | 1.000 |
| grover3q-m011_m2 | logic | retarget h q2->q0@14 | 0.844 | 1.000 | 1.000 |
| grover3q-m011_m3 | logic | replace h->s@40 | 0.406 | 1.000 | 1.000 |
| grover3q-m011_m4 | logic | insert z q1@24 | 0.562 | 1.000 | 1.000 |
| grover3q-m101_correct | correct |  | 0.000 | 0.708 | 0.000 |
| grover3q-m101_m0 | logic | delete h@42 | 0.406 | 1.000 | 1.000 |
| grover3q-m101_m1 | logic | insert x q0@16 | 0.562 | 1.000 | 1.000 |
| grover3q-m101_m2 | logic | replace h->z@20 | 0.406 | 1.000 | 1.000 |
| grover3q-m101_m3 | logic | retarget x q2->q0@13 | 0.937 | 1.000 | 1.000 |
| grover3q-m101_m4 | logic | delete h@28 | 0.719 | 1.000 | 1.000 |
| grover3q-m110_correct | correct |  | 0.000 | 0.708 | 0.000 |
| grover3q-m110_m0 | logic | insert z q0@30 | 0.937 | 1.000 | 1.000 |
| grover3q-m110_m1 | invisible | retarget x q0->q1@3 | 0.000 | 0.542 | 0.000 |
| grover3q-m110_m2 | logic | delete h@4 | 0.383 | 1.000 | 1.000 |
| grover3q-m110_m3 | logic | replace h->z@30 | 0.406 | 1.000 | 1.000 |
| grover3q-m110_m4 | logic | insert z q1@10 | 0.562 | 1.000 | 1.000 |
| grover_correct | correct |  | 0.000 | 0.000 | 0.000 |
| grover_missing_diffusion | logic | missing_diffusion | 0.750 | 1.000 | 1.000 |
| grover_wrong_angle | logic | wrong_angle | 0.146 | 1.000 | 1.000 |
| grover_wrong_oracle | logic | wrong_oracle | 1.000 | 1.000 | 1.000 |
| qaoa_correct | correct |  | 0.000 | 0.000 | 0.375 |
| qaoa_insufficient_depth | logic | insufficient_depth | 0.514 | 1.000 | 1.000 |
| qaoa_wrong_gamma | logic | wrong_gamma | 0.589 | 1.000 | 1.000 |
| qaoa_wrong_problem | logic | wrong_problem | 0.808 | 1.000 | 1.000 |
| qft_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qft_missing_h | logic | missing_h | 0.500 | 0.000 | 0.000 |
| qft_missing_swap | invisible | missing_swap | 0.000 | 0.000 | 0.000 |
| qft_wrong_phase | invisible | wrong_phase | 0.000 | 0.000 | 0.000 |
| qpe3-k1_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k1_m0 | logic | replace h->y@8 | 0.500 | 1.000 | 1.000 |
| qpe3-k1_m1 | logic | delete h@3 | 0.500 | 1.000 | 1.000 |
| qpe3-k1_m2 | logic | angle x1.5 cp@11 | 0.038 | 0.000 | 0.000 |
| qpe3-k1_m4 | logic | insert x q3@1 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k3_m0 | logic | retarget h q2->q1@13 | 0.750 | 1.000 | 1.000 |
| qpe3-k3_m1 | logic | insert z q0@4 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_m3 | logic | delete cp@6 | 1.000 | 1.000 | 1.000 |
| qpe3-k3_m4 | logic | replace h->y@10 | 0.500 | 1.000 | 1.000 |
| qpe3-k5_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k5_m0 | invisible | insert x q3@8 | 0.000 | 0.000 | 0.000 |
| qpe3-k5_m1 | logic | retarget h q1->q0@10 | 0.750 | 1.000 | 1.000 |
| qpe3-k5_m3 | logic | replace h->t@2 | 0.500 | 1.000 | 1.000 |
| qpe3-k5_m4 | invisible | angle x1.1 cp@12 | 0.000 | 0.000 | 0.000 |
| qpe3-k6_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe3-k6_m0 | logic | delete x@0 | 1.000 | 1.000 | 1.000 |
| qpe3-k6_m1 | logic | replace h->x@8 | 0.500 | 1.000 | 1.000 |
| qpe3-k6_m2 | invisible | angle x0.5 cp@11 | 0.000 | 0.000 | 0.000 |
| qpe3-k6_m4 | invisible | insert x q1@3 | 0.000 | 0.000 | 0.000 |
| qpe4-k11_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe4-k11_m0 | logic | angle x1.5 cp@12 | 0.146 | 0.000 | 1.000 |
| qpe4-k11_m1 | logic | retarget h q0->q3@11 | 0.963 | 1.000 | 1.000 |
| qpe4-k11_m3 | invisible | insert z q2@0 | 0.000 | 0.000 | 0.000 |
| qpe4-k11_m4 | logic | replace h->z@20 | 0.500 | 0.667 | 1.000 |
| qpe4-k5_correct | correct |  | 0.000 | 0.000 | 0.000 |
| qpe4-k5_m0 | logic | replace h->s@20 | 0.500 | 0.667 | 1.000 |
| qpe4-k5_m2 | invisible | angle x1.5 cp@18 | 0.000 | 0.000 | 0.000 |
| qpe4-k5_m3 | logic | insert h q3@10 | 0.927 | 1.000 | 1.000 |
| qpe4-k5_m4 | logic | retarget x q4->q0@0 | 1.000 | 1.000 | 1.000 |
