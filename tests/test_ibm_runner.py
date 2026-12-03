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
