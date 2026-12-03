"""Product API (v1) for the QFA-LTL Verification Console.

Adds, without changing the existing /api/verify and /api/run contracts:

  GET    /api/v1/health                 server, engine and storage status
  GET    /api/v1/catalog                presets, demo scenarios, backends, metrics, limits
  POST   /api/v1/circuits/inspect       validate pasted OpenQASM and preview its ideal output
  POST   /api/v1/runs                   run a verification (preset, scenario or QASM), save it
  GET    /api/v1/runs                   run history, newest first
  GET    /api/v1/runs/export.csv        every stored run as CSV
  GET    /api/v1/runs/{id}              one stored run
  GET    /api/v1/runs/{id}/export       one run as json | md | csv
  DELETE /api/v1/runs/{id}              remove a run from history

POST /api/v1/runs returns a superset of the /api/verify response, so the
existing console can use it unchanged via `?api=/api/v1/runs`.

Everything runs on the local Aer simulator with IBM fake-backend noise
models. No hardware credentials are accepted or stored here.
"""
from __future__ import annotations

import random
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

# Import the Qiskit stack once, on the main thread, at startup. Importing
# qiskit_ibm_runtime lazily from a FastAPI worker thread after qiskit_aer was
# loaded in another thread segfaults (seen with Python 3.13, Aer 0.18).
from src.qfa_verify.engine import UniversalVerifier  # noqa: E402
from verify import load_circuit  # noqa: E402

from src.qfa_verify.explain import explain_verdict
from src.qfa_verify.report_export import run_to_json, run_to_markdown, runs_to_csv
from src.qfa_verify.run_store import RunStore

REPO_ROOT = Path(__file__).resolve().parent.parent
API_VERSION = "1"

SUPPORTED_BACKENDS = {
    "fake_brisbane": "IBM Brisbane noise model (127 qubits, Eagle)",
    "fake_sherbrooke": "IBM Sherbrooke noise model (127 qubits, Eagle)",
}
METRICS = {
    "probability": "Probability of one target basis state",
    "parity": "Summed probability of several target basis states",
    "expectation": "Average Z expectation over all qubits",
}

MAX_QASM_CHARS = 20_000
MAX_CUSTOM_QUBITS = 12
MIN_SHOTS, MAX_SHOTS = 128, 16_384

# Presets mirror the console's built-in circuits. Suggested specs are ones an
# ideal run of the circuit can actually meet (GHZ peaks at 0.5 on |111>).
PRESETS: Dict[str, Dict[str, Any]] = {
    "ghz": {
        "name": "GHZ state", "path": REPO_ROOT / "examples" / "ghz.qasm",
        "spec": "F(prob(|111>) > 0.45)", "metric": "probability", "target": "111",
        "about": "Three qubits entangled so the output is |000> or |111>, each half the time.",
    },
    "bv10": {
        "name": "Bernstein–Vazirani", "path": REPO_ROOT / "examples" / "bv_10.py",
        "spec": "G(prob(|1101101101>) > 0.5)", "metric": "probability", "target": "1101101101",
        "about": "Recovers a hidden 10-bit string in one query; ideally always outputs it.",
    },
    "qpe": {
        "name": "Phase estimation", "path": REPO_ROOT / "examples" / "qpe_complex.qasm",
        "spec": "F(prob(|100>) > 0.1)", "metric": "parity", "target": "100,010",
        "about": "Estimates the phase of a controlled rotation into a 3-bit register.",
    },
    "stress7": {
        "name": "Adversarial ansatz", "path": REPO_ROOT / "examples" / "stress_7q.py",
        "spec": "G(prob(|0000000>) > 0.1)", "metric": "expectation", "target": "",
        "about": "A random seven-qubit variational circuit with dense entanglement.",
    },
}

_GHZ_BUGGY = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[3];
creg c[3];
h q[0];
cx q[0], q[1];
// bug: the second CNOT is missing, so q[2] is never entangled
measure q -> c;
"""

_BELL = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q -> c;
"""

# Curated demo scenarios: one click, fixed seed, known story.
SCENARIOS: List[Dict[str, Any]] = [
    {"id": "bv-clean", "title": "Clean circuit passes",
     "story": "Bernstein–Vazirani on realistic device noise. The anchor allows for the noise, so a correct circuit passes.",
     "expect": "pass",
     "request": {"circuit": "bv10", "noise": 0.0}},
    {"id": "bv-attacked", "title": "Injected errors are caught",
     "story": "The same circuit with 30% extra gate errors. The output drops below what device noise explains.",
     "expect": "fail",
     "request": {"circuit": "bv10", "noise": 0.3}},
    {"id": "ghz-bug", "title": "A real bug is caught",
     "story": "A GHZ circuit with a missing CNOT. Noise cannot explain the drop, so it fails.",
     "expect": "fail",
     "request": {"qasm": _GHZ_BUGGY, "name": "GHZ (missing CNOT)", "spec": "F(prob(|111>) > 0.45)",
                 "metric": "probability"}},
    {"id": "ghz-impossible-spec", "title": "An impossible spec is flagged",
     "story": "Asking a correct GHZ for 70% on |111> fails, and the explanation says why: even a perfect run only gives 50%.",
     "expect": "fail",
     "request": {"circuit": "ghz", "spec": "F(prob(|111>) > 0.7)"}},
    {"id": "bell-forbidden", "title": "Upper-bound property",
     "story": "A Bell pair should almost never output |01>. The anchor allows the small leak that noise causes.",
     "expect": "pass",
     "request": {"qasm": _BELL, "name": "Bell pair", "spec": "G(prob(|01>) < 0.05)",
                 "metric": "probability"}},
]
DEFAULT_SCENARIO_SEED = 7


class RunRequest(BaseModel):
    circuit: Optional[str] = Field(None, description="Preset id (ghz, bv10, qpe, stress7)")
    qasm: Optional[str] = Field(None, description="OpenQASM 2.0 source, instead of a preset")
    scenario: Optional[str] = Field(None, description="Demo scenario id; fills every other field")
    name: Optional[str] = Field(None, description="Display name for a pasted circuit")
    spec: Optional[str] = None
    metric: Optional[str] = None
    target: Optional[str] = None
    backend: str = "fake_brisbane"
    noise: float = Field(0.0, ge=0.0, le=1.0)
    shots: int = Field(1024, ge=MIN_SHOTS, le=MAX_SHOTS)
    seed: Optional[int] = None
    label: Optional[str] = Field(None, max_length=120)
    save: bool = True


class InspectRequest(BaseModel):
    qasm: str


def build_router(store: Optional[RunStore] = None) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["v1"])
    state: Dict[str, Any] = {"store": store}
    verifiers: Dict[str, Any] = {}
    run_lock = threading.Lock()  # global RNG + shared verifiers: one run at a time

    def get_store() -> RunStore:
        if state["store"] is None:
            state["store"] = RunStore()
        return state["store"]

    def get_verifier(backend: str):
        if backend not in verifiers:
            verifiers[backend] = UniversalVerifier(backend_name=backend)
        return verifiers[backend]

    # ---------------------------------------------------------------- utils
    def parse_qasm(src: str):
        from qiskit import QuantumCircuit
        if len(src) > MAX_QASM_CHARS:
            raise HTTPException(413, f"QASM is longer than {MAX_QASM_CHARS} characters")
        try:
            qc = QuantumCircuit.from_qasm_str(src)
        except Exception as e:  # qiskit raises several parser error types
            msg = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
            raise HTTPException(422, f"Could not parse OpenQASM 2.0: {msg}")
        if qc.num_qubits > MAX_CUSTOM_QUBITS:
            raise HTTPException(422, f"Pasted circuits are limited to {MAX_CUSTOM_QUBITS} qubits "
                                     f"(this one has {qc.num_qubits})")
        if not any(i.operation.name == "measure" for i in qc.data):
            raise HTTPException(422, "The circuit has no measurements. Add e.g. `measure q -> c;`")
        return qc

    def ideal_preview(qc, top: int = 8) -> Dict[str, Any]:
        from src.qfa_verify.ideal import IdealDistributionError, ideal_distribution
        try:
            dist = ideal_distribution(qc)
        except IdealDistributionError as e:
            return {"available": False, "reason": str(e)}
        items = sorted(((k, float(v)) for k, v in dist.items() if v > 1e-9), key=lambda kv: -kv[1])
        return {"available": True, "top_outcomes": [{"state": k, "probability": round(v, 6)}
                                                    for k, v in items[:top]]}

    def suggest_spec(preview: Dict[str, Any]) -> Optional[str]:
        if not preview.get("available") or not preview["top_outcomes"]:
            return None
        best = preview["top_outcomes"][0]
        t = max(0.05, round(best["probability"] * 0.9, 2))
        return f"F(prob(|{best['state']}>) > {t})"

    def describe_layers(qc, source: str = "pasted OpenQASM") -> Dict[str, Any]:
        """Same layer format as webapp/static/circuits.json, so the console's
        circuit trace can draw pasted circuits too."""
        from qiskit.converters import circuit_to_dag
        layers = []
        for layer in circuit_to_dag(qc).layers():
            ops = []
            for node in layer["graph"].op_nodes():
                op = {"name": node.op.name,
                      "qubits": [qc.find_bit(q).index for q in node.qargs],
                      "bits": [qc.find_bit(b).index for b in node.cargs]}
                try:
                    if node.op.params:
                        op["parameters"] = [float(v) for v in node.op.params]
                except (TypeError, ValueError):
                    pass
                ops.append(op)
            layers.append(ops)
        return {"qubits": qc.num_qubits, "bits": qc.num_clbits, "source": source, "layers": layers}

    def circuit_summary(qc) -> Dict[str, Any]:
        ops = qc.count_ops()
        return {
            "num_qubits": qc.num_qubits,
            "num_clbits": qc.num_clbits,
            "depth": qc.depth(),
            "gate_counts": {k: int(v) for k, v in ops.items()},
            "two_qubit_gates": sum(1 for i in qc.data
                                   if i.operation.num_qubits == 2 and i.operation.name != "barrier"),
        }

    # -------------------------------------------------------------- routes
    @router.get("/health")
    def health():
        info: Dict[str, Any] = {"status": "ok", "api_version": API_VERSION, "mode": "simulator"}
        try:
            import qiskit
            import qiskit_aer
            info["qiskit"] = qiskit.__version__
            info["qiskit_aer"] = qiskit_aer.__version__
        except Exception as e:  # pragma: no cover - depends on install
            info.update(status="degraded", engine_error=str(e))
        try:
            info["stored_runs"] = get_store().count()
        except Exception as e:  # pragma: no cover
            info.update(status="degraded", storage_error=str(e))
        return info

    @router.get("/catalog")
    def catalog():
        return {
            "presets": [{"id": k, "name": v["name"], "spec": v["spec"], "metric": v["metric"],
                         "target": v["target"], "about": v["about"]} for k, v in PRESETS.items()],
            "scenarios": [{k: s[k] for k in ("id", "title", "story", "expect")} for s in SCENARIOS],
            "backends": [{"id": k, "name": v} for k, v in SUPPORTED_BACKENDS.items()],
            "metrics": [{"id": k, "name": v} for k, v in METRICS.items()],
            "limits": {"max_custom_qubits": MAX_CUSTOM_QUBITS, "max_qasm_chars": MAX_QASM_CHARS,
                       "min_shots": MIN_SHOTS, "max_shots": MAX_SHOTS},
            "spec_grammar": {
                "operators": ["F(...)", "G(...)", "F<=k(...)", "G<=k(...)"],
                "predicates": ["prob(|bits>) > t", "prob(|bits>) < t"],
                "example": "G(prob(|01>) < 0.05)",
            },
        }

    @router.post("/circuits/inspect")
    def inspect_circuit(req: InspectRequest):
        qc = parse_qasm(req.qasm)
        preview = ideal_preview(qc)
        return {"circuit": circuit_summary(qc), "ideal": preview,
                "suggested_spec": suggest_spec(preview), "diagram": describe_layers(qc)}

    @router.post("/runs")
    def create_run(req: RunRequest):
        data = req.model_dump()
        scenario = None
        if req.scenario:
            scenario = next((s for s in SCENARIOS if s["id"] == req.scenario), None)
            if not scenario:
                raise HTTPException(400, f"Unknown scenario '{req.scenario}'")
            data.update(scenario["request"])
            if data.get("seed") is None:
                data["seed"] = DEFAULT_SCENARIO_SEED
            data.setdefault("label", scenario["title"])
            if not data.get("label"):
                data["label"] = scenario["title"]

        if data.get("backend") not in SUPPORTED_BACKENDS:
            raise HTTPException(400, f"Unsupported backend '{data.get('backend')}'")

        if data.get("qasm"):
            qc = parse_qasm(data["qasm"])
            circuit_id, circuit_name = "custom", (data.get("name") or "Custom circuit")[:80]
            defaults = {"spec": None, "metric": "probability", "target": ""}
        else:
            preset = PRESETS.get(data.get("circuit") or "")
            if not preset:
                raise HTTPException(400, f"Unknown circuit '{data.get('circuit')}'. "
                                         f"Choose one of {sorted(PRESETS)} or send `qasm`.")
            with run_lock:  # stress7 draws random weights from the global RNG
                if data.get("seed") is not None:
                    np.random.seed(data["seed"])
                qc = load_circuit(str(preset["path"]))
            circuit_id, circuit_name = data["circuit"], preset["name"]
            defaults = {k: preset[k] for k in ("spec", "metric", "target")}
            if data.get("spec") or data.get("metric"):
                # A user-supplied spec/metric means the preset's target no longer applies.
                defaults["target"] = ""

        spec = (data.get("spec") or defaults["spec"] or "").strip()
        if not spec:
            raise HTTPException(422, "A specification is required for a pasted circuit, "
                                     "e.g. F(prob(|11>) > 0.4)")
        metric = data.get("metric") or defaults["metric"]
        if metric not in METRICS:
            raise HTTPException(400, f"Unknown metric '{metric}'")
        target = (data.get("target") if data.get("target") is not None else "") or defaults["target"]
        target = target.strip()
        target_params = target.split(",") if "," in target else (target or None)

        seed = data.get("seed")
        t0 = time.perf_counter()
        try:
            with run_lock:
                v = get_verifier(data["backend"])
                v.shots = int(data["shots"])
                v.seed = seed
                v.runner.seed = seed
                if seed is not None:
                    random.seed(seed)
                    np.random.seed(seed)
                report = v.verify(qc, spec, metric_type=metric, target_params=target_params,
                                  adversarial_noise=float(data["noise"]))
        except HTTPException:
            raise
        except Exception as e:
            # Spec/target mistakes surface as ValueError / parser errors: user-fixable.
            raise HTTPException(422, f"{type(e).__name__}: {e}")
        elapsed = time.perf_counter() - t0

        counts = {k.replace(" ", ""): int(c) for k, c in report["counts"].items()}
        if target:
            effective_target = target
        else:
            pred = (report.get("spec_parsed") or {}).get("predicate", {})
            bases = pred.get("bases") or ([pred["basis"]] if pred.get("basis") else [])
            effective_target = ",".join(str(b) for b in bases) if metric != "expectation" else ""

        report["metric_type"] = metric
        explanation = explain_verdict(report, target=effective_target or None)

        run = {
            # --- same fields as POST /api/verify -------------------------
            "circuit": circuit_id,
            "circuit_name": circuit_name,
            "num_qubits": qc.num_qubits,
            "backend": data["backend"],
            "spec": spec,
            "metric": metric,
            "target": effective_target,
            "adversarial_noise": float(data["noise"]),
            "verdict": report["verdict"],
            "metric_value": float(report["metric_value"]),
            "threshold": float(report["threshold"]),
            "calibration_loss": float(report["calibration_loss"]),
            "counts": counts,
            # --- v1 additions ------------------------------------------
            "shots": int(data["shots"]),
            "seed": seed,
            "label": data.get("label"),
            "scenario": scenario["id"] if scenario else None,
            "expected_verdict": scenario["expect"] if scenario else None,
            "anchor_method": report.get("anchor_method"),
            "anchor_details": report.get("anchor_details"),
            "spec_parsed": report.get("spec_parsed"),
            "explanation": explanation,
            "elapsed_seconds": round(elapsed, 2),
            "mode": "simulator",
        }
        if circuit_id == "custom":
            run["qasm"] = data["qasm"]
            run["diagram"] = describe_layers(qc)
        if data.get("save", True):
            run = get_store().save(run)
        return run

    @router.get("/runs")
    def list_runs(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                  verdict: Optional[str] = Query(None, pattern="^(pass|fail)$"),
                  circuit: Optional[str] = None):
        s = get_store()
        return {"total": s.count(), "runs": s.list(limit, offset, verdict, circuit)}

    @router.get("/runs/export.csv")
    def export_all_csv(limit: int = Query(1000, ge=1, le=10000)):
        body = runs_to_csv(get_store().all_full(limit))
        return Response(body, media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="qfa-ltl-runs.csv"'})

    @router.get("/runs/{run_id}")
    def get_run(run_id: str):
        run = get_store().get(run_id)
        if not run:
            raise HTTPException(404, f"No run '{run_id}'")
        return run

    @router.get("/runs/{run_id}/export")
    def export_run(run_id: str, format: str = Query("md", pattern="^(json|md|csv)$")):
        run = get_run(run_id)
        name = f"qfa-ltl-run-{run_id}"
        if format == "json":
            return Response(run_to_json(run), media_type="application/json",
                            headers={"Content-Disposition": f'attachment; filename="{name}.json"'})
        if format == "csv":
            return Response(runs_to_csv([run]), media_type="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
        return PlainTextResponse(run_to_markdown(run), media_type="text/markdown",
                                 headers={"Content-Disposition": f'attachment; filename="{name}.md"'})

    @router.delete("/runs/{run_id}")
    def delete_run(run_id: str):
        if not get_store().delete(run_id):
            raise HTTPException(404, f"No run '{run_id}'")
        return {"deleted": run_id}

    return router


router = build_router()
