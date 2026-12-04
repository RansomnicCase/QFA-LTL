# TempoQ: Noise-Adaptive Statistical Verification for NISQ Executions

TempoQ (built on the QFA-LTL method: quantum finite automata + linear temporal logic) is a research framework for **testing noisy quantum circuit executions against temporal statistical specifications**. It synthesizes adaptive pass/fail oracles from a calibration probe (ZKC), a volume-based noise anchor, and Linear Temporal Logic (LTL) properties evaluated over measurement windows — then characterizes which circuit faults are detectable from measurement statistics alone.

> **BE Capstone, CPG 2026-325**: Department of Computer Science and Engineering, Thapar Institute of Engineering and Technology, Patiala. Mentor: Dr. Ajay Kumar. Team: Yash Agnihotri, Chirag Bagga, Akshat Aggarwal, Gursimar Singh.
> Built on Bhatia & Kumar, *On relation between linear temporal logic and quantum finite automata*, Journal of Logic, Language and Information 29(2), 2020.
> **Submission material** (report, presentation, poster, video): [`final material/`](final%20material/).

**Positioning note.** This is *not* on-chip verification (no ancilla automata, no mid-circuit measurement). All verification machinery runs classically: the automaton compiler is exact statevector tracking, and the LTL monitor consumes measurement histograms. The research contribution is the *noise-adaptive statistical oracle*: deciding whether a circuit's **measured behavior** satisfies a temporal specification under real device noise — the question classical equivalence checking (ideal unitary correctness) does not answer.

---

## Table of Contents

* [Key Innovations](#key-innovations)
* [System Architecture](#system-architecture)
* [Project Structure](#project-structure)
* [Web App Demo](#web-app-demo)
* [Installation and Setup](#installation-and-setup)
* [Usage](#usage)

  * [Basic Verification](#1-basic-verification)
  * [Adversarial Stress Testing](#2-adversarial-stress-testing)
  * [Batch Benchmarking](#3-batch-benchmarking)
* [Experimental Validation](#experimental-validation)
* [Known Limitations](#known-limitations)
* [Research Status](#research-status)
* [Dependencies](#dependencies)
* [Citation](#citation)

---

## Key Innovations

* **Zero-Knowledge Calibration (ZKC)**
  A pre-execution Bell-state probe on the *physical qubits* the circuit maps to. Measures actual device fidelity on the target layout before the circuit runs, and produces a per-run noise estimate ε.

* **Derived Adaptive Anchor**
  A circuit-specific threshold derived from the probe, a per-gate depolarizing model and the shot budget. `verify.py` and the Phase-1 experiments use the same formula:
  ```
  f      = (1 - ε)^V,             V = (#2q gates in the transpiled circuit) + 0.1 × width
  '>' :  Anchor = p_ideal · f − Wilson95(p_ideal · f, shots)
  '<' :  Anchor = p_ideal · f + p_unif · (1 − f) + Wilson95(·, shots)
  ```
  `p_ideal` is what a *correct* circuit achieves: by default the spec's own threshold `t`, or the exact noiseless value of a known-correct circuit passed with `--reference`. It is never taken from the circuit under test, so the anchor cannot adapt to a bug. `p_unif` is the metric on the fully depolarized output. The CLI also reports a static check (the noiseless value of the circuit under test against the spec). The old heuristic `max(0.10, (1 − ε)^V × 0.98)` is still available with `--anchor legacy`.

* **LTL as the Source of Truth**
  The spec is parsed and enforced: `F(prob(|b1> + |b2>) > t)`, `G(prob(|00>) < t)`, and bounded variants. The predicate supplies the target basis states, the comparison direction, and the semantic threshold. Multi-basis (parity-style) predicates are supported.

* **Windowed Temporal Monitoring**
  LTL properties are evaluated over measurement traces as *windowed Bernoulli estimates*: each time step is a window of shots, and the predicate is the empirical fraction of shots in the target bases compared per the spec operator. This gives `F`, `G`, `F<=k`, `G<=k` well-defined semantics on real histograms.

* **Exact Circuit→Automaton Compiler with Truncation Bound**
  The `CircuitQFA` compiler performs exact statevector tracking with per-gate amplitude transitions, validated against Qiskit's statevector simulator (max |Δp| ≈ 9e-16 over randomized circuits). State truncation is bounded and tracked (`truncation_error`), giving a provable handle on the approximation.

* **Adversarial Noise Injection**
  Controlled stochastic Pauli (X/Y/Z) error injection for robustness boundary analysis.

* **Fault Detectability Characterization**
  The benchmark suite is a taxonomy: for each algorithm class, we characterize which injected faults are detectable from measurement statistics and which are *measurement-invisible* (e.g., phase errors in QFT, distribution-preserving GHZ mutations). See [Known Limitations](#known-limitations).

---

## System Architecture

1. **Specification** — LTL properties define what "acceptable measured behavior" means.
2. **Calibration** — ZKC probe runs on the mapped physical qubits; estimates noise ε.
3. **Thresholding** — the derived anchor is computed from ε, circuit volume, p_ideal and the shot budget.
4. **Execution** — Aer simulator with fake-backend noise models, or real IBM Quantum hardware through IBM Runtime (`run_ibm_hardware.py`).
5. **Verdict** — metric (probability / parity / expectation) vs anchor, direction from the spec; structured JSON report.

```
verify.py
├── UniversalVerifier (engine.py)
│   ├── ZKC probe (calibration)
│   ├── Adaptive anchor (volume scaling)
│   ├── Adversarial noise injection (optional)
│   └── LTL spec parsing (parser.py) → target/direction
├── SimulatorRunner / IBMRunner (ibm/runner.py) — Aer + FakeBrisbane/FakeSherbrooke noise models, or real IBM devices
├── SafetyOrchestrator (experiments/orchestrator.py) — 24-circuit suite, thresholds, report
├── BenchmarkSuite (experiments/benchmarks.py) — 6 algorithms × (correct + 3 faults)
├── LTL machinery — parser → spec automaton → temporal monitor / product construction
└── analysis/ — visualizer (confusion matrix, pass rates), sensitivity (ROC-style), Streamlit dashboard
```

---

## Project Structure

```
QFA-LTL/
├── verify.py                 # CLI entry point (spec-driven verification)
├── run_benchmarks.py         # 24-circuit benchmark suite runner (seeded)
├── run_comparison_study.py   # Adaptive-vs-fixed threshold study
├── stress_test.sh            # Noise boundary sweep (seeded)
├── src/qfa_verify/
│   ├── engine.py             # UniversalVerifier: ZKC, anchor, verdict
│   ├── ltl/parser.py         # LTL grammar (Lark) incl. multi-basis predicates
│   ├── qfa/
│   │   ├── circuit_compiler.py    # Exact statevector-tracking automaton
│   │   ├── spec_automaton.py      # F/G/F<=k/G<=k automata + violating states
│   │   └── product_construction.py# Circuit × Spec product, reachability
│   ├── monitoring/temporal_monitor.py  # Windowed Bernoulli LTL monitoring
│   ├── oracle/generator.py   # Auto-generated deployable test oracles
│   ├── noise/ibm_backend.py  # Noise profiles + Wilson-score threshold calc
│   ├── ibm/runner.py         # Aer (fake backend) and IBM Runtime execution
│   └── experiments/          # BenchmarkSuite + SafetyOrchestrator
├── analysis/                 # visualizer.py, sensitivity.py, app.py (Streamlit)
├── webapp/                   # FastAPI verification console + landing page
├── tests/                    # pytest suite
├── examples/                 # GHZ, BV-10, QPE, Ising, 7q variational, Grover oracle
├── paper/                    # Paper drafts and benchmark write-ups
├── report/                   # Capstone report (LaTeX source)
└── final material/           # Submitted report, presentation, poster, video
```

---

## Web App — Verification Console

A FastAPI-powered **Verification Console** ships in `webapp/`. One HTML shell (`webapp/static/index.html`) plus vanilla JS/CSS — no build step — talks to the real backend at `POST /api/verify` (same `UniversalVerifier` engine as `verify.py`).

**Quick start (macOS/Linux):**

```bash
python3 -m uvicorn webapp.app:app --host 127.0.0.1 --port 8001
```

Open **http://127.0.0.1:8001/** for the TempoQ landing page (problem, method, hardware results, links into each guided demo). The console itself lives at **http://127.0.0.1:8001/app**: pick a preset circuit (GHZ, BV-10, QPE, 7-qubit stress), then click **Run verification**. `/app?demo=<scenario id>` runs a guided demo on load, and older console links such as `/?api=...` redirect to `/app`.

What the console does:
- **Real example circuits** from `examples/` — GHZ, Bernstein–Vazirani, phase estimation, adversarial ansatz.
- **Full verifier pipeline** — Zero-Knowledge Calibration probe, adaptive safety anchor, circuit execution, verdict.
- **LTL spec editor** with metric/backend/noise controls; the parsed spec is authoritative for target basis and threshold direction.
- **Measurement histogram** with target-state highlighting.

The older standalone HTML exports (`QFA-LTL Verifier*.html`) and the simple `/api/run` toy demo have been removed — use the webapp server above.

**One-command setup with Docker:**

```bash
docker compose up        # then open http://localhost:8001
```

**Product API (`/api/v1`)** — see [`docs/API_V1.md`](docs/API_V1.md):
- **Verdict explanations**: every run says in plain language why it passed or failed, how close it was (in standard errors), what would flip it, and which caveats apply (e.g. a spec that even a noiseless run cannot meet).
- **Run history and export**: runs are saved with an ID; list, reopen, delete, and download them as Markdown, JSON or CSV.
- **Demo scenarios**: five seeded one-click stories (clean pass, injected errors caught, real bug caught, impossible spec flagged, upper-bound property).
- **Bring your own circuit**: paste OpenQASM 2.0 (up to 12 qubits) and preview its ideal output before running.
- Drop-in for the current console: open `http://127.0.0.1:8001/app?api=/api/v1/runs` to save every console run to history.

---

## Installation and Setup

### Requirements

* Python ≥ 3.10
* Qiskit ≥ 1.0, Qiskit Aer, Qiskit IBM Runtime
* lark, graphviz, matplotlib, seaborn, pandas

### Clone and Configure

```bash
git clone https://github.com/RansomnicCase/QFA-LTL.git
cd QFA-LTL

# Recommended: editable install (makes `qfa_verify` importable everywhere)
pip install -e .

# Alternative: manual PYTHONPATH (project root for src.* imports,
# plus src/ for top-level qfa_verify imports)
export PYTHONPATH=$PYTHONPATH:$(pwd):$(pwd)/src
mkdir -p outputs
```

> Note: if your shell exports a global PYTHONPATH (e.g. from another tool's venv),
> unset it before running: `env -u PYTHONPATH .venv/bin/python ...`

---

## Usage

### 1. Basic Verification

The LTL spec is authoritative: it supplies the target basis state(s) and the comparison direction.

```bash
python3 verify.py \
    --circuit examples/ghz.qasm \
    --spec "F(prob(|000>) + prob(|111>) > 0.5)" \
    --metric parity \
    --target "000, 111"
```

(`--target` is optional — without it, basis states come from the spec predicate.)

### 2. Adversarial Stress Testing

```bash
python3 verify.py \
    --circuit examples/ghz.qasm \
    --spec "F(prob(|000>) + prob(|111>) > 0.5)" \
    --metric parity \
    --target "000, 111" \
    --noise 0.1 \
    --seed 42
```

### 3. Batch Benchmarking

The full 24-circuit suite (6 algorithms × correct + 3 injected faults), seeded and reproducible:

```bash
python3 run_benchmarks.py --seed 42 --shots 1024 --reps 5
```

Generates `outputs/experiments/*.json` plus a per-algorithm confusion report.

---

## Experimental Validation

Current honest baseline (seed 42, 24-circuit suite, 5 reps, fake_brisbane noise model, 120 tests):

| Metric | Value |
|---|---|
| False-failure rate (correct circuits failed) | **0.0%** (30/30 pass) |
| Bug-detection recall | 77.8% (70/90) |
| Alarm precision (FAIL ⇒ truly buggy) | **100.0%** |
| Compiler agreement vs Qiskit statevector | max \|Δp\| = 8.9e-16 (896 states) |
| Temporal monitor semantics | windowed Bernoulli, operator-aware |

The 20 missed faults are *measurement-invisible by construction* (see below) — the framework detects exactly the class that measurement statistics can detect, with zero false alarms.

**Expanded suite (210 circuits, simulation, 4096 shots).** With the calibrated survival anchor: recall 0.781 and a per-run false-failure rate of 0.020, significantly ahead of the held-out Wilson and Hoeffding baselines after Holm correction and level with a golden-reference oracle. The remaining weak spot is QAOA, which still false-fails 38% of its runs. Details: [`paper/expanded_benchmark_results.md`](paper/expanded_benchmark_results.md).

**Real IBM hardware (24 circuits × 5 reps, derived anchor).** ibm_fez: false failures 0/30, recall 68.9%, precision 100%. ibm_marrakesh: false failures 5/30 (all GHZ, traced to the probe running on different qubits than the circuit), recall 74.4%, precision 93.1%. BV, DJ and Grover were perfect on both devices.

---

## Known Limitations

1. **Measurement-invisible faults.** Faults that preserve the target-basis probability distribution cannot be detected from measurement statistics alone. Demonstrated classes: QFT phase errors and missing SWAPs (uniform magnitude spectrum preserved), GHZ entanglement-structure mutations (parity distribution preserved). Detection of these requires phase-sensitive probes (rotated bases, entanglement witnesses) — an open research direction.
2. **Hardware validation is small-scale.** The 24-circuit suite has run on real IBM devices (ibm_marrakesh and ibm_fez, 5 reps each; see Experimental Validation above), but the larger 210-circuit suite and the calibrated anchor are so far validated in simulation only, and the ZKC drift study on hardware is still open.
3. **One weak family under the calibrated anchor.** QAOA still false-fails 38% of its runs, and GHZ-6/7 fail 17–21%: these programs have more compiled two-qubit gates than the rest of their family, so a per-gate-type noise model (RZZ vs CX) is the next step.
4. **Statistics need more circuits, not more reps.** The benchmarks report 95% confidence intervals (12 seeds × 2 reps, paired bootstrap and Holm-corrected McNemar tests), but circuit-level intervals only narrow as the suite grows, so the 210-circuit suite should keep growing.
5. **Formal theory is partial.** The supported LTL fragment is proved star-free, so every monitor is a counter-free automaton (via the LTL–automata results restated in Bhatia & Kumar), but anchor soundness and the truncation bound are not yet stated as theorems.

---

## Research Status

This is an active research project being prepared for submission to a 2027 venue. The proposed contribution, stated honestly:

> **A noise-adaptive statistical test-oracle synthesis framework for NISQ executions** — ZKC calibration probes → volume-based anchors → LTL temporal monitoring over measurement windows — with a characterized fault-detectability frontier.

Not claimed: on-chip quantum automata verification, post-classical-scale verification, or equivalence checking. The framework targets the complementary question: *is the noisy measured behavior of this circuit acceptable?*

---

## Dependencies

* Python ≥ 3.10
* Qiskit ≥ 1.0, Qiskit Aer, Qiskit IBM Runtime
* lark, graphviz, matplotlib, seaborn, pandas
* (analysis dashboard) streamlit, plotly

---

## Citation

If you utilize this framework in your research, please cite:

> Agnihotri, Y., Bagga, C., Aggarwal, A., & Singh, G. (2026). *TempoQ (QFA-LTL): Hardware-Aware Temporal Verification for NISQ Systems.* BE Capstone Project (CPG 2026-325), Thapar Institute of Engineering and Technology, Patiala. Mentor: Dr. Ajay Kumar.

---

**Note:** This project is the BE capstone of group CPG 2026-325 and is being prepared as a research paper.
