"""Tests for the product layer: verdict explanations, run history, exports and
the /api/v1 endpoints of the web console."""
import csv
import io

import pytest

from src.qfa_verify.explain import explain_verdict
from src.qfa_verify.report_export import run_to_markdown, runs_to_csv
from src.qfa_verify.run_store import RunStore


def _report(verdict="pass", value=0.48, threshold=0.31, comparison=">", spec_t=0.45,
            satisfies=True, noise=0.0):
    return {
        "verdict": verdict, "metric_value": value, "threshold": threshold,
        "calibration_loss": 0.02, "shots": 1024, "adversarial_noise": noise,
        "spec": f"F(prob(|111>) {comparison} {spec_t})", "metric_type": "probability",
        "anchor_method": "derived",
        "spec_parsed": {"operator": "F", "predicate": {"type": "probability", "bases": ["111"],
                                                       "basis": "111", "comparison": comparison,
                                                       "threshold": spec_t}},
        "anchor_details": {"method": "derived", "n_2q": 2, "width": 3, "effective_volume": 2.3,
                           "survival": 0.95, "p_ideal": spec_t, "expected": 0.43, "margin": 0.03,
                           "p_uniform": 0.125, "expected_upper": 0.44, "margin_upper": 0.03,
                           "p_ideal_source": "spec", "bound": "upper" if comparison == "<" else "lower",
                           "ideal_check": {"p_ideal_self": 0.5, "satisfies_spec": satisfies}},
    }


# ---------------------------------------------------------------- explain
def test_explain_pass_is_consistent_with_numbers():
    ex = explain_verdict(_report())
    assert ex["headline"].startswith("PASS")
    assert "0.4800" in ex["headline"] and "0.3100" in ex["headline"]
    assert ex["margin"]["gap"] == pytest.approx(0.17)
    assert ex["margin"]["strength"] == "clear"
    assert ex["margin"]["shots_to_flip"] == 175
    assert "fell" in ex["flip"]
    titles = [s["title"] for s in ex["steps"]]
    assert titles[0] == "Read the specification" and titles[-1] == "Run and compare"


def test_explain_fail_with_noise_blames_injected_noise():
    ex = explain_verdict(_report(verdict="fail", value=0.01, noise=0.3))
    assert ex["headline"].startswith("FAIL")
    assert "noise you injected" in ex["summary"]
    assert any(s["title"] == "Inject extra noise" for s in ex["steps"])


def test_explain_flags_spec_unreachable_by_ideal_circuit():
    ex = explain_verdict(_report(verdict="fail", value=0.48, threshold=0.49, spec_t=0.7,
                                 satisfies=False))
    assert any("perfect, noiseless run" in c for c in ex["caveats"])
    assert "does not meet the specification" in ex["summary"]
    assert ex["margin"]["strength"] == "marginal"
    assert any("rerun" in c for c in ex["caveats"])


def test_explain_upper_bound_direction():
    ex = explain_verdict(_report(value=0.01, threshold=0.12, comparison="<", spec_t=0.05))
    assert "at or below" in ex["headline"]
    assert ex["margin"]["gap"] == pytest.approx(0.11)
    assert "rose" in ex["flip"]


# ------------------------------------------------------------ store/export
def _run(i=0, verdict="pass"):
    r = _report(verdict=verdict)
    r.update(circuit="ghz", circuit_name="GHZ state", backend="fake_brisbane", metric="probability",
             target="111", counts={"111": 490, "000": 500, "011": 34}, num_qubits=3,
             label=f"run {i}")
    r["explanation"] = explain_verdict(r)
    return r


def test_run_store_roundtrip(tmp_path):
    s = RunStore(tmp_path / "runs.db")
    a = s.save(_run(1))
    b = s.save(_run(2, verdict="fail"))
    assert s.count() == 2
    assert s.get(a["id"])["label"] == "run 1"
    assert [r["id"] for r in s.list()] == [b["id"], a["id"]]
    assert [r["id"] for r in s.list(verdict="fail")] == [b["id"]]
    assert s.delete(a["id"]) and not s.delete(a["id"])
    assert s.get(a["id"]) is None


def test_exports(tmp_path):
    run = RunStore(tmp_path / "runs.db").save(_run(3))
    md = run_to_markdown(run)
    assert md.startswith("# QFA-LTL verification report: PASS")
    assert "## How the verdict was reached" in md and "| `000` | 500 |" in md
    rows = list(csv.DictReader(io.StringIO(runs_to_csv([run]))))
    assert rows[0]["verdict"] == "pass" and rows[0]["strength"] == "clear"


# --------------------------------------------------------------------- API
@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from webapp.product_api import build_router

    app = FastAPI()
    app.include_router(build_router(RunStore(tmp_path_factory.mktemp("db") / "runs.db")))
    return TestClient(app)


def test_health_and_catalog(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    cat = client.get("/api/v1/catalog").json()
    ghz = next(p for p in cat["presets"] if p["id"] == "ghz")
    assert ghz["spec"] == "F(prob(|111>) > 0.45)"  # reachable: ideal GHZ gives 0.5
    assert {s["id"] for s in cat["scenarios"]} >= {"bv-clean", "ghz-bug"}


def test_inspect_qasm(client):
    bell = 'OPENQASM 2.0; include "qelib1.inc"; qreg q[2]; creg c[2]; h q[0]; cx q[0],q[1]; measure q -> c;'
    r = client.post("/api/v1/circuits/inspect", json={"qasm": bell}).json()
    assert r["circuit"]["num_qubits"] == 2 and r["circuit"]["two_qubit_gates"] == 1
    probs = {o["state"]: o["probability"] for o in r["ideal"]["top_outcomes"]}
    assert probs == pytest.approx({"00": 0.5, "11": 0.5})
    assert r["diagram"]["qubits"] == 2 and r["diagram"]["layers"][0][0]["name"] == "h"
    assert r["suggested_spec"] in ("F(prob(|00>) > 0.45)", "F(prob(|11>) > 0.45)")


@pytest.mark.parametrize("body,code", [
    ({"qasm": "not qasm"}, 422),
    ({"qasm": 'OPENQASM 2.0; include "qelib1.inc"; qreg q[2]; h q[0];', "spec": "F(prob(|1>) > 0.4)"}, 422),
    ({"circuit": "nope"}, 400),
    ({"circuit": "ghz", "backend": "ibm_real"}, 400),
    ({"scenario": "nope"}, 400),
    ({"circuit": "ghz", "shots": 5}, 422),
])
def test_run_validation(client, body, code):
    assert client.post("/api/v1/runs", json=body).status_code == code


def test_scenario_run_history_and_export(client):
    r = client.post("/api/v1/runs", json={"scenario": "ghz-bug"})
    assert r.status_code == 200, r.text
    run = r.json()
    assert run["verdict"] == run["expected_verdict"] == "fail"
    for key in ("circuit", "verdict", "metric_value", "threshold", "calibration_loss", "counts"):
        assert key in run  # superset of POST /api/verify
    assert run["explanation"]["headline"].startswith("FAIL")

    hist = client.get("/api/v1/runs").json()
    assert hist["runs"][0]["id"] == run["id"]
    assert client.get(f"/api/v1/runs/{run['id']}").json()["qasm"].startswith("OPENQASM")
    md = client.get(f"/api/v1/runs/{run['id']}/export?format=md")
    assert md.status_code == 200 and "FAIL" in md.text
    assert "attachment" in md.headers["content-disposition"]
    assert client.get("/api/v1/runs/export.csv").text.startswith("id,created_at")
    assert client.delete(f"/api/v1/runs/{run['id']}").status_code == 200
    assert client.get(f"/api/v1/runs/{run['id']}").status_code == 404
