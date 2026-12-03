"""IBMRunner hardware path, exercised with qiskit-ibm-runtime local testing
mode (SamplerV2 on FakeBrisbane). No token or credits needed."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from qiskit import QuantumCircuit
from src.qfa_verify.ibm.runner import IBMRunner


def _bell(measure=True):
    qc = QuantumCircuit(2, 2) if measure else QuantumCircuit(2)
    qc.h(0)
    qc.cx(0, 1)
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def test_execute_benchmark_returns_one_result_per_rep(tmp_path):
    runner = IBMRunner(local_testing=True, seed=7, manifest_dir=str(tmp_path))
    res = runner.execute_benchmark({"bell_correct": _bell(), "nomeas_correct": _bell(False)},
                                   backend_name="fake_brisbane", shots=256, reps=2)
    assert [r.circuit_name for r in res] == ["bell_correct"] * 2 + ["nomeas_correct"] * 2
    for r in res:
        assert r.success and sum(r.counts.values()) == 256
        assert all(" " not in k for k in r.counts)
    bell = res[0].counts
    assert (bell.get("00", 0) + bell.get("11", 0)) / 256 > 0.8
    assert runner.last_manifest_path and Path(runner.last_manifest_path).exists()


def test_jobs_are_chunked(tmp_path):
    runner = IBMRunner(local_testing=True, seed=7, manifest_dir=str(tmp_path))
    runner.MAX_PUBS_PER_JOB = 3
    res = runner.execute_benchmark({"bell_correct": _bell()}, backend_name="fake_brisbane",
                                   shots=64, reps=7)
    assert len(res) == 7 and len({r.job_id for r in res}) == 3


def test_zkc_probe_loss_in_range():
    eps = IBMRunner(local_testing=True, seed=7).run_zkc_probe("fake_brisbane", shots=1024)
    assert 0.001 <= eps < 0.3


def test_manifest_records_calibration_and_stats(tmp_path):
    import json
    runner = IBMRunner(local_testing=True, seed=7, manifest_dir=str(tmp_path))
    res = runner.execute_benchmark({"bell_correct": _bell()}, backend_name="fake_brisbane",
                                   shots=64, reps=1)
    m = json.loads(Path(runner.last_manifest_path).read_text())
    st = m["circuit_stats"]["bell_correct"]
    assert st["n_2q"] >= 1 and len(st["physical_qubits"]) == 2
    cal = m["calibration"]
    assert set(cal["qubits"]) == {str(q) for q in st["physical_qubits"]}
    assert cal["mean_2q_error"] is not None and cal["mean_readout_error"] is not None
    assert "qiskit" in m["qiskit_versions"]
    counts = json.loads(Path(runner.last_manifest_path.replace("_jobs.json", "_counts.json")).read_text())
    assert counts[0]["counts"] == res[0].counts


def test_layout_probes_one_job_per_call(tmp_path):
    runner = IBMRunner(local_testing=True, seed=7, manifest_dir=str(tmp_path))
    eps = runner.run_zkc_probes("fake_brisbane", [[0, 1], [1, 2], [0, 1]], shots=512)
    assert set(eps) == {(0, 1), (1, 2)}
    assert all(0.001 <= e < 0.3 for e in eps.values())
    assert runner.last_probe_job_id


def test_layout_mode_uses_circuit_edges_and_executed_volume(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from src.qfa_verify.experiments.orchestrator import SafetyOrchestrator
    o = SafetyOrchestrator(backend="fake_brisbane", use_ibm=True, seed=7,
                           ibm_local_testing=True, probe_mode="layout")
    o.runner.manifest_dir = str(tmp_path)
    layout_eval = o.run_full_suite(backends=["fake_brisbane"], shots=256, reps=1,
                                   strategy="derived", seed=7)
    per_algo = o.probe_report["per_algo"]
    stats = o.runner.last_circuit_stats
    for algo, info in per_algo.items():
        assert info["edges"] == stats[f"{algo}_correct"]["two_q_edges"]
    # Every probed edge belongs to some correct circuit's layout.
    used = {tuple(e) for n, s in stats.items() if n.endswith("_correct") for e in s["two_q_edges"]}
    assert set(o.probe_report["edge_eps"]) == used
    device_eval = o.evaluate_last_run("device")
    assert len(device_eval) == len(layout_eval) == 24
    assert o.probe_mode == "layout"  # restored after re-scoring
    assert "device_eps" in o.probe_report


def test_executed_volume_counts_isa_two_qubit_gates():
    from qiskit import QuantumCircuit
    from src.qfa_verify.experiments.orchestrator import SafetyOrchestrator
    from src.qfa_verify.thresholds import count_2q_gates
    o = SafetyOrchestrator(backend="fake_brisbane", use_ibm=True, ibm_local_testing=True,
                           probe_mode="layout")
    o.runner.last_circuit_stats = {"ghz_correct": {"ops": {"ecr": 14, "rz": 3}, "two_q_edges": []}}
    logical = QuantumCircuit(6)
    v = o._executed_volume_circuit("ghz", logical)
    assert count_2q_gates(v) == 14 and v.num_qubits == 6
    o.probe_mode = "device"
    assert o._executed_volume_circuit("ghz", logical) is None


def test_default_probe_mode_is_device():
    from src.qfa_verify.experiments.orchestrator import SafetyOrchestrator
    o = SafetyOrchestrator(backend="fake_brisbane", use_ibm=True, ibm_local_testing=True)
    assert o.probe_mode == "device"


def test_calibrated_hardware_driver_dry_run(tmp_path, monkeypatch):
    """run_ibm_calibrated.py end to end on FakeBrisbane, original suite."""
    import json, runpy
    monkeypatch.chdir(tmp_path)
    script = str(Path(__file__).parent.parent / "run_ibm_calibrated.py")
    monkeypatch.setattr(sys, "argv", [script, "--dry-run", "--suite", "original", "--shots", "256"])
    runpy.run_path(script, run_name="__main__")
    out = next((tmp_path / "outputs" / "experiments").glob("fake_brisbane_calibrated_original_*.json"))
    data = json.loads(out.read_text())
    assert len(data["calibration_runs"]) == 6          # one per correct program
    assert {r["strategy"] for r in data["records"]} == {"calibrated", "derived"}
    assert len(data["records"]) == 2 * 24
    s = data["summary"]["calibrated"]
    assert s["false_failures"][1] == 6 and s["recall"][1] + s["equivalent_flagged"][1] == 18
    # calibration runs are never scored
    assert all(not r["circuit"].endswith("__cal") for r in data["records"])
