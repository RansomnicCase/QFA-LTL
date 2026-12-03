# Rigorous benchmark results

Generated 20261203_075102 on `fake_brisbane` (Aer noise model). 30 test seeds x 3 reps per circuit per shot budget; data-driven baselines calibrated on 10 separate seeds. Intervals are 95%. Bootstrap B = 5000.

ZKC probe loss eps over test seeds: mean 0.0642, range [0.0569, 0.0723].

Suite: 6 correct, 18 faulty circuits; 14 faults change the ideal measured distribution (TVD > 0). Measurement-invisible faults: ghz_decoherence, ghz_wrong_entanglement, qft_missing_swap, qft_wrong_phase. No computational-basis oracle can exceed recall 14/18 = 0.778 on the full suite.

## How to read the intervals

- **Pooled (cluster bootstrap)**: run-level metric over all seeds and reps; the CI resamples *circuits* (stratified correct/buggy), because runs of the same circuit are not independent.
- **Circuit-level (exact)**: majority verdict per circuit, Clopper-Pearson CI with n = number of circuits. This is the conservative headline: more seeds cannot narrow it, only more circuits can.


## 1024 shots


### Full suite (18 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.638 [0.419, 0.836] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.779 [0.590, 0.911] | 11/18 [0.36, 0.83] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 0.887 [0.720, 1.000] | 0.889 [0.779, 1.000] | 0.331 [0.000, 0.665] | 0.888 [0.778, 0.972] | 16/18 [0.65, 0.99] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.757 [0.750, 0.769] | 0.965 [0.902, 1.000] | 0.861 [0.857, 0.869] | 18/18 [0.81, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.556 [0.333, 0.778] | 0.909 [0.750, 1.000] | 0.167 [0.000, 0.500] | 0.690 [0.462, 0.848] | 10/18 [0.31, 0.78] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.561 [0.338, 0.783] | 0.999 [0.996, 1.000] | 0.002 [0.000, 0.006] | 0.719 [0.506, 0.878] | 10/18 [0.31, 0.78] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.632 [0.419, 0.836] | 0.999 [0.997, 1.000] | 0.002 [0.000, 0.006] | 0.774 [0.590, 0.910] | 11/18 [0.36, 0.83] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.731 [0.518, 0.896] | 0.987 [0.976, 0.993] | 0.030 [0.015, 0.050] | 0.840 [0.678, 0.941] | 13/18 [0.47, 0.90] | 0/6 [0.00, 0.46] |

### Detectable faults only (14 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.821 [0.616, 0.994] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.901 [0.762, 0.997] | 11/14 [0.49, 0.95] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 0.998 [0.993, 1.000] | 0.875 [0.777, 1.000] | 0.331 [0.000, 0.665] | 0.932 [0.873, 1.000] | 14/14 [0.77, 1.00] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.707 [0.700, 0.721] | 0.965 [0.902, 1.000] | 0.829 [0.824, 0.838] | 14/14 [0.77, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.571 [0.286, 0.786] | 0.889 [0.692, 1.000] | 0.167 [0.000, 0.500] | 0.696 [0.444, 0.880] | 8/14 [0.29, 0.82] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.714 [0.500, 0.929] | 0.999 [0.996, 1.000] | 0.002 [0.000, 0.006] | 0.833 [0.666, 0.963] | 10/14 [0.42, 0.92] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.806 [0.611, 0.971] | 0.999 [0.997, 1.000] | 0.002 [0.000, 0.006] | 0.892 [0.758, 0.985] | 11/14 [0.49, 0.95] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.929 [0.786, 1.000] | 0.987 [0.976, 0.993] | 0.030 [0.015, 0.050] | 0.957 [0.872, 0.996] | 13/14 [0.66, 1.00] | 0/6 [0.00, 0.46] |

### Derived anchor vs baselines (paired, same runs, full suite)

| Baseline | Circuits only derived gets right | Only baseline right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Heuristic anchor (CLI, legacy) | 2 | 5 | 0.453 (1) | -0.249 [-0.465, -0.081] | -0.331 [-0.665, 0.000] |
| No-ZKC ablation | 6 | 7 | 1 (1) | -0.362 [-0.581, -0.164] | -0.965 [-1.000, -0.902] |
| Fixed 0.15 | 5 | 3 | 0.727 (1) | 0.083 [-0.220, 0.362] | -0.167 [-0.500, 0.000] |
| Hoeffding (held-out cal.) | 1 | 0 | 1 (1) | 0.077 [-0.007, 0.212] | -0.002 [-0.006, 0.000] |
| Wilson (held-out cal.) | 1 | 1 | 1 (1) | 0.006 [-0.055, 0.088] | -0.002 [-0.006, 0.000] |
| Golden-reference PI (held-out cal.) | 0 | 2 | 0.5 (1) | -0.093 [-0.225, -0.008] | -0.030 [-0.050, -0.015] |

### Per-circuit fail rate, derived anchor

| Circuit | Faulty? | TVD from correct | Fail rate [Wilson CI] |
|---|---|---|---|
| bv_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| bv_missing_hadamard | yes | 0.937 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_cnot | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_secret | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_constant_function | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| dj_incomplete_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_wrong_measurement | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_decoherence | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_missing_cnot | yes | 0.500 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_wrong_entanglement | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_missing_diffusion | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| grover_wrong_angle | yes | 0.146 | 86/90 = 0.956 [0.891, 0.983] |
| grover_wrong_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qaoa_insufficient_depth | yes | 0.287 | 44/90 = 0.489 [0.388, 0.590] |
| qaoa_wrong_gamma | yes | 0.519 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_wrong_problem | yes | 0.472 | 4/90 = 0.044 [0.017, 0.109] |
| qft_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_h | yes | 0.500 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_swap | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_wrong_phase | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |

## 4096 shots


### Full suite (18 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.661 [0.444, 0.877] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.796 [0.615, 0.935] | 12/18 [0.41, 0.87] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 0.889 [0.722, 1.000] | 0.890 [0.782, 1.000] | 0.330 [0.000, 0.663] | 0.889 [0.779, 0.974] | 16/18 [0.65, 0.99] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.751 [0.750, 0.753] | 0.994 [0.983, 1.000] | 0.858 [0.857, 0.859] | 18/18 [0.81, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.556 [0.333, 0.778] | 0.909 [0.750, 1.000] | 0.167 [0.000, 0.500] | 0.690 [0.480, 0.848] | 10/18 [0.31, 0.78] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.556 [0.333, 0.778] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.714 [0.500, 0.875] | 10/18 [0.31, 0.78] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.621 [0.403, 0.833] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.766 [0.575, 0.909] | 11/18 [0.36, 0.83] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.727 [0.509, 0.894] | 0.983 [0.970, 0.994] | 0.037 [0.013, 0.061] | 0.836 [0.670, 0.940] | 13/18 [0.47, 0.90] | 0/6 [0.00, 0.46] |

### Detectable faults only (14 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.850 [0.644, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.919 [0.783, 1.000] | 12/14 [0.57, 0.98] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 1.000 [1.000, 1.000] | 0.876 [0.779, 1.000] | 0.330 [0.000, 0.663] | 0.934 [0.876, 1.000] | 14/14 [0.77, 1.00] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.701 [0.700, 0.704] | 0.994 [0.983, 1.000] | 0.824 [0.824, 0.826] | 14/14 [0.77, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.571 [0.286, 0.786] | 0.889 [0.667, 1.000] | 0.167 [0.000, 0.500] | 0.696 [0.444, 0.880] | 8/14 [0.29, 0.82] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.714 [0.500, 0.929] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.833 [0.667, 0.963] | 10/14 [0.42, 0.92] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.798 [0.590, 0.989] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.888 [0.742, 0.994] | 11/14 [0.49, 0.95] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.929 [0.786, 1.000] | 0.983 [0.971, 0.994] | 0.037 [0.013, 0.061] | 0.955 [0.870, 0.996] | 13/14 [0.66, 1.00] | 0/6 [0.00, 0.46] |

### Derived anchor vs baselines (paired, same runs, full suite)

| Baseline | Circuits only derived gets right | Only baseline right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Heuristic anchor (CLI, legacy) | 2 | 4 | 0.688 (1) | -0.228 [-0.443, -0.056] | -0.330 [-0.667, 0.000] |
| No-ZKC ablation | 6 | 6 | 1 (1) | -0.339 [-0.560, -0.123] | -0.994 [-1.000, -0.983] |
| Fixed 0.15 | 6 | 3 | 0.508 (1) | 0.106 [-0.172, 0.390] | -0.167 [-0.500, 0.000] |
| Hoeffding (held-out cal.) | 2 | 0 | 0.5 (1) | 0.106 [0.000, 0.261] | 0.000 [0.000, 0.000] |
| Wilson (held-out cal.) | 1 | 0 | 1 (1) | 0.040 [-0.005, 0.125] | 0.000 [0.000, 0.000] |
| Golden-reference PI (held-out cal.) | 0 | 1 | 1 (1) | -0.065 [-0.179, -0.002] | -0.037 [-0.061, -0.013] |

### Per-circuit fail rate, derived anchor

| Circuit | Faulty? | TVD from correct | Fail rate [Wilson CI] |
|---|---|---|---|
| bv_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| bv_missing_hadamard | yes | 0.937 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_cnot | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_secret | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_constant_function | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| dj_incomplete_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_wrong_measurement | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_decoherence | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_missing_cnot | yes | 0.500 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_wrong_entanglement | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_missing_diffusion | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| grover_wrong_angle | yes | 0.146 | 90/90 = 1.000 [0.959, 1.000] |
| grover_wrong_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qaoa_insufficient_depth | yes | 0.287 | 80/90 = 0.889 [0.807, 0.939] |
| qaoa_wrong_gamma | yes | 0.519 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_wrong_problem | yes | 0.472 | 1/90 = 0.011 [0.002, 0.060] |
| qft_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_h | yes | 0.500 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_swap | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_wrong_phase | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |

## 8192 shots


### Full suite (18 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.668 [0.446, 0.886] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.801 [0.617, 0.940] | 12/18 [0.41, 0.87] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 0.889 [0.722, 1.000] | 0.889 [0.778, 1.000] | 0.333 [0.000, 0.667] | 0.889 [0.778, 0.973] | 16/18 [0.65, 0.99] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.750 [0.750, 0.751] | 0.998 [0.994, 1.000] | 0.857 [0.857, 0.858] | 18/18 [0.81, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.556 [0.333, 0.778] | 0.909 [0.727, 1.000] | 0.167 [0.000, 0.500] | 0.690 [0.462, 0.875] | 10/18 [0.31, 0.78] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.556 [0.333, 0.778] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.714 [0.500, 0.875] | 10/18 [0.31, 0.78] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.617 [0.394, 0.833] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.763 [0.566, 0.909] | 11/18 [0.36, 0.83] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.725 [0.504, 0.891] | 0.994 [0.987, 0.998] | 0.013 [0.004, 0.026] | 0.838 [0.669, 0.941] | 13/18 [0.47, 0.90] | 0/6 [0.00, 0.46] |

### Detectable faults only (14 faulty, 6 correct)

| Strategy | Recall (pooled) | Precision (pooled) | False-failure (pooled) | F1 (pooled) | Recall k/n [exact CI] | False-fail k/n [exact CI] |
|---|---|---|---|---|---|---|
| Derived anchor (ours) | 0.859 [0.652, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.924 [0.789, 1.000] | 12/14 [0.57, 0.98] | 0/6 [0.00, 0.46] |
| Heuristic anchor (CLI, legacy) | 1.000 [1.000, 1.000] | 0.875 [0.778, 1.000] | 0.333 [0.000, 0.667] | 0.933 [0.875, 1.000] | 14/14 [0.77, 1.00] | 2/6 [0.04, 0.78] |
| No-ZKC ablation | 1.000 [1.000, 1.000] | 0.700 [0.700, 0.701] | 0.998 [0.994, 1.000] | 0.824 [0.824, 0.824] | 14/14 [0.77, 1.00] | 6/6 [0.54, 1.00] |
| Fixed 0.15 | 0.571 [0.286, 0.857] | 0.889 [0.700, 1.000] | 0.167 [0.000, 0.500] | 0.696 [0.444, 0.880] | 8/14 [0.29, 0.82] | 1/6 [0.00, 0.64] |
| Hoeffding (held-out cal.) | 0.714 [0.500, 0.929] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.833 [0.667, 0.963] | 10/14 [0.42, 0.92] | 0/6 [0.00, 0.46] |
| Wilson (held-out cal.) | 0.793 [0.579, 1.000] | 1.000 [1.000, 1.000] | 0.000 [0.000, 0.000] | 0.884 [0.733, 1.000] | 11/14 [0.49, 0.95] | 0/6 [0.00, 0.46] |
| Golden-reference PI (held-out cal.) | 0.929 [0.786, 1.000] | 0.994 [0.988, 0.998] | 0.013 [0.004, 0.026] | 0.960 [0.876, 0.999] | 13/14 [0.66, 1.00] | 0/6 [0.00, 0.46] |

### Derived anchor vs baselines (paired, same runs, full suite)

| Baseline | Circuits only derived gets right | Only baseline right | Exact McNemar p (Holm) | Recall diff [CI] | False-fail diff [CI] |
|---|---|---|---|---|---|
| Heuristic anchor (CLI, legacy) | 2 | 4 | 0.688 (1) | -0.221 [-0.435, -0.056] | -0.333 [-0.667, 0.000] |
| No-ZKC ablation | 6 | 6 | 1 (1) | -0.332 [-0.553, -0.115] | -0.998 [-1.000, -0.994] |
| Fixed 0.15 | 6 | 3 | 0.508 (1) | 0.112 [-0.169, 0.394] | -0.167 [-0.500, 0.000] |
| Hoeffding (held-out cal.) | 2 | 0 | 0.5 (1) | 0.112 [0.000, 0.277] | 0.000 [0.000, 0.000] |
| Wilson (held-out cal.) | 1 | 0 | 1 (1) | 0.051 [-0.004, 0.154] | 0.000 [0.000, 0.000] |
| Golden-reference PI (held-out cal.) | 0 | 1 | 1 (1) | -0.057 [-0.164, -0.001] | -0.013 [-0.026, -0.004] |

### Per-circuit fail rate, derived anchor

| Circuit | Faulty? | TVD from correct | Fail rate [Wilson CI] |
|---|---|---|---|
| bv_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| bv_missing_hadamard | yes | 0.937 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_cnot | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| bv_wrong_secret | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_constant_function | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| dj_incomplete_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| dj_wrong_measurement | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_decoherence | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| ghz_missing_cnot | yes | 0.500 | 90/90 = 1.000 [0.959, 1.000] |
| ghz_wrong_entanglement | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| grover_missing_diffusion | yes | 0.750 | 90/90 = 1.000 [0.959, 1.000] |
| grover_wrong_angle | yes | 0.146 | 90/90 = 1.000 [0.959, 1.000] |
| grover_wrong_oracle | yes | 1.000 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qaoa_insufficient_depth | yes | 0.287 | 87/90 = 0.967 [0.907, 0.989] |
| qaoa_wrong_gamma | yes | 0.519 | 90/90 = 1.000 [0.959, 1.000] |
| qaoa_wrong_problem | yes | 0.472 | 5/90 = 0.056 [0.024, 0.124] |
| qft_correct | no | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_h | yes | 0.500 | 0/90 = 0.000 [0.000, 0.041] |
| qft_missing_swap | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
| qft_wrong_phase | yes | 0.000 | 0/90 = 0.000 [0.000, 0.041] |
