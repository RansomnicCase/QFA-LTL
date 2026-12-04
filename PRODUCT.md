# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

TempoQ serves two audiences equally. Quantum verification researchers use the console to run and compare experiments under different noise conditions. Students and evaluators use the web demo to try the research method and understand its output through a real circuit run.

## Product Purpose

TempoQ tests whether measured behavior from a noisy quantum circuit satisfies a temporal statistical specification. The Verification Console makes the same verifier used by the CLI available in a browser. A first-time user can start with a reference circuit and interpret the resulting evidence. A researcher can configure a run and retain the exact report for comparison.

## Positioning

The verifier runs a Bell-state calibration probe on the circuit's mapped qubits and combines the estimated loss with circuit volume to derive an adaptive safety anchor. It compares the measured metric against that anchor in the direction specified by the LTL predicate. The web console uses Qiskit Aer with simulated IBM backend noise models. Classical equivalence checking addresses ideal circuit correctness, a different question from the measured behavior studied here.

## Operating Context

Typical use starts with a reference circuit, its LTL property, and a backend noise model. Users can adjust the property, metric, target override, and adversarial noise, then read the verdict alongside the measured value, adaptive anchor, calibration loss, and measurement distribution. The console exposes the response as JSON. Researchers can also use `verify.py` and repository benchmark scripts outside the console.

## Capabilities and Constraints

- The console offers GHZ state, Bernstein–Vazirani, phase estimation, and a seven-qubit adversarial ansatz. Custom configuration edits the specification for a supported base circuit.
- Supported metrics are probability, parity, and expectation. The browser offers Fake Brisbane and Fake Sherbrooke backend models.
- The console uses the existing FastAPI `POST /api/verify` contract and `UniversalVerifier`. Preserve the existing APIs and verification logic during frontend work.
- The LTL property supplies the target basis and comparison direction when applicable. An explicit target can override the basis. The current summed-basis syntax can fail in the web verifier without an explicit target override. Treat this as a current implementation limitation.

## Brand Commitments

Use the TempoQ name. Preserve the research framing and use the supplied websites as craftsmanship benchmarks for original work.

## Evidence on Hand

- `README.md` describes the method, project structure, experiments, and known limitations.
- `docs/archive/README_WEB.md` documents the web entry point. `webapp/app.py` and `webapp/static/` define the current browser workflow.
- `examples/` contains the source circuits. `verify.py`, the benchmark scripts, and `results.csv` provide research and CLI context.

## Product Principles

- Give first-time users a meaningful result with the supplied presets.
- Keep experimental inputs and exact results available for repeat use and comparison.
- Explain the relation between observed behavior, the noise-derived anchor, and the verdict.
- Ground claims about execution and progress in what the backend reports.
