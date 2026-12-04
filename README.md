<div align="center">

# TempoQ

**Noise-adaptive pass/fail verification of quantum circuits against temporal specifications**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Qiskit 1.x](https://img.shields.io/badge/qiskit-1.x-6929C4?logo=qiskit&logoColor=white)](https://www.ibm.com/quantum/qiskit)
[![FastAPI](https://img.shields.io/badge/web%20console-FastAPI-009688?logo=fastapi&logoColor=white)](webapp/)
[![Tests: 207 passing](https://img.shields.io/badge/tests-207%20passing-2ea44f)](tests/)
[![IBM hardware](https://img.shields.io/badge/validated%20on-ibm__fez%20%C2%B7%20ibm__marrakesh-052FAD?logo=ibm&logoColor=white)](#results)
[![Capstone CPG 2026-325](https://img.shields.io/badge/BE%20capstone-CPG%202026--325-f2b33d)](final%20material/)
[![Live demo](https://img.shields.io/badge/live%20demo-tempoq.onrender.com-46E3B7?logo=render&logoColor=white)](https://tempoq.onrender.com/)

<img src="docs/images/tempoq-landing.jpg" alt="TempoQ landing page: Quantum tests that know how noisy the chip is today" width="100%">

</div>

A quantum circuit is run thousands of times, and its output is a probability distribution that shifts with the hardware's noise from one day to the next. A fixed pass mark therefore fails correct programs on a noisy day and lets real bugs through on a quiet one. **TempoQ measures the device first, then sets the pass mark for this run.** It checks a circuit's measured behaviour against a Linear Temporal Logic (LTL) property and returns a verdict with a plain-language explanation.

TempoQ is built on **QFA-LTL**, our method that extends the relation between LTL and quantum finite automata established by Bhatia & Kumar (*Journal of Logic, Language and Information* 29(2), 2020) to noisy executions.

> **BE Capstone, CPG 2026-325.** Department of Computer Science and Engineering, Thapar Institute of Engineering and Technology, Patiala.
> **Mentor:** Dr. Ajay Kumar. **Team:** Yash Agnihotri, Chirag Bagga, Akshat Aggarwal, Gursimar Singh.
> **Submission material** (report, presentation, poster, video): [`final material/`](final%20material/)

---

## Contents

- [At a glance](#at-a-glance)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Web console](#web-console)
- [Command-line usage](#command-line-usage)
- [Results](#results)
- [Repository layout](#repository-layout)
- [Known limitations](#known-limitations)
- [Citation](#citation)

---

## At a glance

| | |
|---|---|
| **Correct programs failed** (210-circuit benchmark, calibrated anchor) | **0 of 37** |
| **Bug-detection recall** (all 163 faults / 133 detectable faults) | **0.781** / **0.949** |
| **Real IBM hardware** (ibm_fez + ibm_marrakesh, 120 verdicts each) | **77.8%** recall, **93–100%** alarm precision |
| **Compiler accuracy** vs Qiskit statevector | max error **8.9 × 10⁻¹⁶** |
| **Automated tests** | **207**, all passing |

The calibrated anchor is significantly better than held-out Wilson and Hoeffding thresholds (exact McNemar, Holm-corrected p = 0.047 and 0.027) and statistically ties a golden-reference oracle, without needing to run a known-correct circuit on the device. Full results are in the [final report](final%20material/report/TempoQ_Capstone_Final_Report.pdf).

---

## How it works

```
  LTL spec ──► parse ──► target states, direction, threshold
                                │
  Bell-state probe ──► device loss ε ──► adaptive anchor ◄── exact ideal probability
  (on the device, before the run)          │                (circuit → automaton compiler)
                                           ▼
  Circuit runs ──► shots grouped into windows ──► counter-free monitor ──► PASS / FAIL + explanation
```

1. **Specification.** Properties are written in a restricted LTL fragment over measured probabilities: `F`, `G`, `F<=k` and `G<=k`, for example `F(prob(|11>) > 0.85)` or `G(prob(|00>) < 0.1)`. The fragment is proved star-free, so a counter-free automaton monitors it exactly.
2. **Calibration (ZKC).** A 4096-shot Bell-state probe estimates the device's loss ε for this run.
3. **Adaptive anchor.** The pass mark combines ε, the circuit's two-qubit volume, the exact ideal probability and a Wilson sampling margin. The ideal value comes from the spec or a known-correct reference, never from the circuit under test, so the anchor cannot adapt to a bug.

   ```
   f      = (1 − ε)^V,      V = (#2q gates in the transpiled circuit) + 0.1 × width
   '>' :  anchor = p_ideal · f − Wilson95(p_ideal · f, shots)
   '<' :  anchor = p_ideal · f + p_unif · (1 − f) + Wilson95(·, shots)
   ```

   The **calibrated survival anchor** refines this by fitting per-gate and per-bit loss on unrelated programs.
4. **Temporal monitoring.** Shots are grouped into windows; each window emits a satisfaction letter and the monitor automaton reads the resulting word.
5. **Verdict.** PASS or FAIL, how far from the anchor (in standard errors), what would flip it, and which caveats apply.

All verification runs classically on measurement data: TempoQ is not on-chip verification and not equivalence checking. It answers a different question: *is the noisy measured behaviour of this circuit acceptable?*

---

## Quick start

```bash
git clone https://github.com/RansomnicCase/QFA-LTL.git
cd QFA-LTL
pip install -e .                      # Python ≥ 3.10

python3 -m uvicorn webapp.app:app --port 8001
# open http://127.0.0.1:8001
```

Or with Docker:

```bash
docker compose up                     # then open http://localhost:8001
```

> If your shell exports a global `PYTHONPATH` from another environment, unset it first: `env -u PYTHONPATH python3 ...`

---

## Web console

**Live demo: [tempoq.onrender.com](https://tempoq.onrender.com/)** (simulator only, free hosting). The first visit after a quiet spell takes about a minute to wake up, and each check takes about a minute on the free tier. Run it locally for instant results.

<img src="docs/images/tempoq-console.jpg" alt="TempoQ console catching a GHZ circuit with a missing CNOT" width="100%">

- **`/`** is the landing page: the problem, the method, hardware results and links into each guided demo.
- **`/app`** is the verification console: pick a preset circuit (GHZ, Bernstein–Vazirani, phase estimation, 7-qubit stress) or paste your own OpenQASM 2.0 (up to 12 qubits), write an LTL spec and run.
- **Guided demos:** `/app?demo=<id>` runs one of five seeded stories (clean pass, injected errors caught, real bug caught, impossible spec flagged, upper-bound property).
- **Explanations, history and export:** every run says why it passed or failed, is saved with an ID, and can be downloaded as Markdown, JSON or CSV. See [`docs/API_V1.md`](docs/API_V1.md) for the `/api/v1` REST API.

The console calls the same `UniversalVerifier` engine as the CLI.

---

## Command-line usage

**Verify a circuit against a spec.** The spec supplies the target basis states and the comparison direction.

```bash
python3 verify.py \
    --circuit examples/ghz.qasm \
    --spec "F(prob(|000>) + prob(|111>) > 0.5)" \
    --metric parity
```

**Inject noise** (stochastic Pauli errors) to stress the verdict:

```bash
python3 verify.py --circuit examples/ghz.qasm \
    --spec "F(prob(|000>) + prob(|111>) > 0.5)" --metric parity --noise 0.1 --seed 42
```

**Reproduce the benchmarks:**

```bash
python3 run_benchmarks.py --seed 42 --shots 1024 --reps 5     # original 24-circuit suite
python3 run_rigorous_benchmark.py --suite expanded             # 210-circuit suite with statistics
python3 run_ibm_hardware.py --dry-run                          # hardware path, no IBM account needed
```

**Run the tests:**

```bash
pip install -r requirements-dev.txt
pytest
```

---

## Results

**Simulation, 210 circuits** (8 algorithm families: 37 correct programs, 163 faulty variants, 10 equivalent mutants; FakeBrisbane noise model, 4096 shots):

| Oracle | Recall (all faults) | Recall (detectable) | Correct programs failed |
|---|---|---|---|
| **Calibrated survival anchor (ours)** | **0.781** [0.71, 0.84] | **0.949** | **0 / 37** |

**Real IBM hardware** (24 circuits × 5 reps × 1024 shots per device, derived anchor, 3 December 2026):

| | ibm_marrakesh | ibm_fez |
|---|---|---|
| Bell-probe loss ε | 0.032 | 0.053 |
| Correct runs failed | 5 / 30 (all 6-qubit GHZ) | **0 / 30** |
| Recall (all faulty runs) | 77.8% | 77.8% |
| Recall (count-observable faults) | 92.9% | 92.9% |
| Alarm precision | 93.3% | 100% |

Bernstein–Vazirani, Deutsch–Jozsa and Grover were perfect on both devices. Write-ups: [`paper/expanded_benchmark_results.md`](paper/expanded_benchmark_results.md), [`paper/statistics_results.md`](paper/statistics_results.md) and the final report.

---

## Repository layout

```
QFA-LTL/
├── final material/          Submitted report, presentation, poster, video
├── src/qfa_verify/          The library
│   ├── engine.py              UniversalVerifier: calibration probe, anchor, verdict
│   ├── thresholds.py          Derived, cut-point and calibrated anchors
│   ├── ltl/                   LTL grammar and parser
│   ├── qfa/                   Circuit → automaton compiler, spec automata, product construction
│   ├── monitoring/            Windowed temporal monitor
│   ├── ibm/                   Aer (fake backends) and IBM Runtime execution
│   ├── experiments/           Benchmark suites, statistics, orchestration
│   └── explain.py, run_store.py, report_export.py   Product features
├── webapp/                  FastAPI landing page, console and /api/v1
├── tests/                   pytest suite (207 tests)
├── examples/                Example circuits (GHZ, BV-10, QPE, Ising, 7-qubit stress)
├── analysis/                Plots, sensitivity analysis, Streamlit dashboard
├── outputs/                 Recorded benchmark and hardware results
├── paper/                   Research-paper draft and benchmark write-ups
├── report/                  LaTeX source of the capstone report
├── docs/                    API reference, images, archived docs
├── verify.py                CLI entry point
└── run_*.py                 Experiment runners (benchmarks, hardware, studies)
```

---

## Known limitations

1. **Some faults are invisible to measurement.** 30 of the 163 faults (18%) preserve the measured distribution, such as QFT phase errors and GHZ entanglement-structure mutations. No computational-basis oracle can catch them; phase-sensitive probes are future work.
2. **Hardware validation is small-scale.** The 24-circuit suite ran on two IBM devices; the 210-circuit suite and the calibrated anchor are validated in simulation only.
3. **One weak family.** Under the calibrated anchor, QAOA still false-fails 38% of its runs because its RZZ interactions compile differently from CNOT circuits; a per-gate-type noise model is the next step.
4. **A negative result.** A layout-aware probe that measures the circuit's own qubits *lowered* hardware recall by about ten points, so the device-wide probe stays the default.
5. **Theory is partial.** The LTL fragment is proved star-free and the false-failure probability of the cut-point is bounded; a full soundness theorem for the calibrated anchor is open.

---

## Citation

```bibtex
@misc{tempoq2026,
  title  = {TempoQ: Noise-Adaptive Temporal Verification of Quantum Circuits (QFA-LTL)},
  author = {Agnihotri, Yash and Bagga, Chirag and Aggarwal, Akshat and Singh, Gursimar},
  year   = {2026},
  note   = {BE Capstone Project CPG 2026-325, Thapar Institute of Engineering and Technology, Patiala. Mentor: Dr. Ajay Kumar},
  url    = {https://github.com/RansomnicCase/QFA-LTL}
}
```

Built on: A. S. Bhatia and A. Kumar, *On relation between linear temporal logic and quantum finite automata*, Journal of Logic, Language and Information 29(2), pp. 109–120, 2020.
