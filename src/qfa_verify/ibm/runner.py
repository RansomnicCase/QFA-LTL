from qiskit_ibm_runtime import QiskitRuntimeService, Session, Sampler
from qiskit import transpile, QuantumCircuit
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import json
import os

@dataclass
class IBMJobResult:
    circuit_name: str
    backend_name: str
    job_id: str
    counts: Dict[str, int]
    shots: int
    timestamp: str
    success: bool
    error_message: Optional[str] = None

# Local stand-ins for real devices. With local_testing=True, IBMRunner sends
# the exact same SamplerV2 job to one of these (run on Aer by
# qiskit-ibm-runtime's local testing mode) instead of the cloud, so the
# hardware code path can be exercised without a token or credits.
_LOCAL_FAKE_BACKENDS = ("fake_brisbane", "fake_sherbrooke")


def _load_fake_backend(name: str):
    from qiskit_ibm_runtime.fake_provider import FakeBrisbane, FakeSherbrooke
    return {"fake_brisbane": FakeBrisbane, "fake_sherbrooke": FakeSherbrooke}[name]()


def _library_versions() -> Dict[str, str]:
    from importlib.metadata import version, PackageNotFoundError
    out = {}
    for pkg in ("qiskit", "qiskit-ibm-runtime", "qiskit-aer"):
        try:
            out[pkg] = version(pkg)
        except PackageNotFoundError:
            pass
    return out


class IBMRunner:
    """Runs benchmark circuits on real IBM Quantum hardware via SamplerV2.

    Credentials, in order of preference:
      1. ``token`` (+ optional ``instance``) passed in,
      2. an account saved with ``QiskitRuntimeService.save_account(...)``,
      3. the ``QISKIT_IBM_TOKEN`` / ``QISKIT_IBM_INSTANCE`` env vars.
    Set ``local_testing=True`` to run the same Sampler path on a fake backend.
    """

    # GUESS: a safe number of PUBs per job. IBM caps a job by total
    # circuits x shots and payload size; 24 circuits x 5 reps = 120 PUBs fits
    # comfortably, but split bigger batches so one job never gets rejected.
    MAX_PUBS_PER_JOB = 100

    def __init__(self, token=None, instance=None, seed: Optional[int] = None,
                 channel: str = "ibm_quantum_platform", local_testing: bool = False,
                 optimization_level: int = 1, manifest_dir: str = "outputs/ibm_runs"):
        self.seed = seed
        self.service = None
        self.local_testing = local_testing
        self.optimization_level = optimization_level
        self.manifest_dir = manifest_dir
        self.last_manifest_path: Optional[str] = None
        self.last_circuit_stats: Dict[str, Dict] = {}
        self.last_probe_job_id: Optional[str] = None
        if local_testing:
            print("🧪 IBMRunner in local testing mode (SamplerV2 on fake backends, no credits used)")
            return
        token = token or os.environ.get("QISKIT_IBM_TOKEN")
        instance = instance or os.environ.get("QISKIT_IBM_INSTANCE")
        try:
            if token:
                self.service = QiskitRuntimeService(channel=channel, token=token, instance=instance)
            else:
                # Falls back to a saved account (~/.qiskit/qiskit-ibm.json).
                self.service = QiskitRuntimeService(channel=channel, instance=instance)
            print(f"✅ Connected to IBM")
        except Exception as e:
            print(f"❌ IBM Connection Failed: {e}")

    # ------------------------------------------------------------------ backend
    def get_backend(self, backend_name: str):
        """Resolve a backend. 'least_busy' picks the least busy real device."""
        if self.local_testing:
            name = backend_name if backend_name in _LOCAL_FAKE_BACKENDS else "fake_brisbane"
            return _load_fake_backend(name)
        if self.service is None:
            raise RuntimeError("IBM Service not initialized. Pass a token, save an account, "
                               "or use SimulatorRunner / local_testing=True.")
        if backend_name in (None, "", "least_busy"):
            return self.service.least_busy(operational=True, simulator=False)
        if backend_name.startswith("fake_"):
            raise ValueError(f"'{backend_name}' is a simulator backend; use SimulatorRunner "
                             "or IBMRunner(local_testing=True) for it.")
        return self.service.backend(backend_name)

    def _sampler(self, backend, shots: int):
        sampler = Sampler(mode=backend)
        sampler.options.default_shots = shots
        if self.local_testing and self.seed is not None:
            sampler.options.simulator.seed_simulator = self.seed
        # GUESS: no error suppression (dynamical decoupling / twirling) so that
        # hardware numbers are comparable to the Aer noise-model baseline.
        # Turn on via sampler.options.dynamical_decoupling.enable = True.
        return sampler

    def _to_isa(self, circuits: Dict[str, QuantumCircuit], backend) -> Dict[str, QuantumCircuit]:
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        pm = generate_preset_pass_manager(backend=backend,
                                          optimization_level=self.optimization_level,
                                          seed_transpiler=self.seed)
        isa = {}
        for name, qc in circuits.items():
            if qc.num_clbits == 0 or not any(i.operation.name == "measure" for i in qc.data):
                # Sampler needs measurements; mirror Aer's behaviour of
                # sampling every qubit when a circuit forgot to measure.
                qc = qc.copy()
                qc.measure_all()
            isa[name] = pm.run(qc)
        return isa

    # ---------------------------------------------------------------- execution
    def execute_benchmark(self, circuits: Dict[str, QuantumCircuit], backend_name: str,
                          shots: int = 1024, reps: int = 1, **kwargs) -> List[IBMJobResult]:
        """Run every circuit ``reps`` times and return one IBMJobResult per run.

        Circuits are transpiled once to the device's ISA, then all
        (circuit, rep) pairs are sent as PUBs in as few Sampler jobs as
        possible, so the whole benchmark waits in the queue once. Job ids are
        written to a manifest before waiting, so a run interrupted while
        queued can be picked up later with ``collect_results(manifest)``.
        """
        backend = self.get_backend(backend_name)
        resolved_name = backend.name
        isa = self._to_isa(circuits, backend)
        sampler = self._sampler(backend, shots)

        labels = [(name, i) for name in isa for i in range(reps)]
        chunks = [labels[k:k + self.MAX_PUBS_PER_JOB]
                  for k in range(0, len(labels), self.MAX_PUBS_PER_JOB)]

        submitted = []
        for chunk in chunks:
            pubs = [(isa[name],) for name, _ in chunk]
            job = sampler.run(pubs, shots=shots)
            submitted.append((job, chunk))
            print(f"📤 Submitted job {job.job_id()} to {resolved_name} ({len(pubs)} circuits x {shots} shots)")

        circuit_stats = {name: self._circuit_stats(qc) for name, qc in isa.items()}
        # Kept so the layout-aware ZKC probe can measure noise on exactly the
        # qubit pairs each circuit runs on.
        self.last_circuit_stats = circuit_stats
        used_qubits = sorted({q for st in circuit_stats.values() for q in st["physical_qubits"]})
        calibration = self._calibration_snapshot(backend, used_qubits, circuit_stats)
        self.last_manifest_path = self._write_manifest(
            resolved_name, shots, submitted,
            extra={"reps": reps, "optimization_level": self.optimization_level,
                   "seed": self.seed, "circuit_stats": circuit_stats,
                   "calibration": calibration})

        results: List[IBMJobResult] = []
        for job, chunk in submitted:
            results.extend(self._collect_job(job, chunk, resolved_name, shots))
        self._write_results(results)
        return results

    # ------------------------------------------------------ reproducibility
    @staticmethod
    def _circuit_stats(isa_qc: QuantumCircuit) -> Dict:
        """Size of the circuit as it actually runs on the device."""
        ops = dict(isa_qc.count_ops())
        n_2q = sum(1 for inst in isa_qc.data
                   if inst.operation.num_qubits == 2 and inst.operation.name != "barrier")
        layout = getattr(isa_qc, "layout", None)
        try:
            physical = list(layout.final_index_layout()) if layout is not None else []
        except Exception:
            physical = []
        two_q_edges = sorted({tuple(isa_qc.find_bit(q).index for q in inst.qubits)
                              for inst in isa_qc.data
                              if inst.operation.num_qubits == 2 and inst.operation.name != "barrier"})
        return {"depth": isa_qc.depth(), "size": isa_qc.size(), "n_2q": n_2q,
                "logical_width": len(physical) or isa_qc.num_qubits,
                "physical_qubits": physical, "two_q_edges": [list(e) for e in two_q_edges],
                "ops": {k: int(v) for k, v in ops.items()}}

    @staticmethod
    def _calibration_snapshot(backend, qubits: List[int], circuit_stats: Dict) -> Dict:
        """Device calibration at submission time, for the qubits/edges used.

        Hardware drifts between calibrations, so the numbers reported next to
        a result have to be the ones that were live when it ran.
        """
        snap = {"taken_at": datetime.now().isoformat(), "qubits": {}, "two_q_gates": {}}
        try:
            target = backend.target
            for q in qubits:
                entry = {}
                try:
                    props = backend.qubit_properties(q)
                    entry["t1_us"] = props.t1 * 1e6 if props and props.t1 else None
                    entry["t2_us"] = props.t2 * 1e6 if props and props.t2 else None
                except Exception:
                    pass
                try:
                    entry["readout_error"] = target["measure"][(q,)].error
                except Exception:
                    entry["readout_error"] = None
                snap["qubits"][str(q)] = entry
            edges = {tuple(e) for st in circuit_stats.values() for e in st["two_q_edges"]}
            two_q_names = [n for n in ("ecr", "cz", "cx") if n in target.operation_names]
            for e in sorted(edges):
                for n in two_q_names:
                    props = target[n].get(e)
                    if props is not None:
                        snap["two_q_gates"][f"{n}_{e[0]}_{e[1]}"] = props.error
            ro = [v["readout_error"] for v in snap["qubits"].values() if v.get("readout_error") is not None]
            g2 = [v for v in snap["two_q_gates"].values() if v is not None]
            snap["mean_readout_error"] = sum(ro) / len(ro) if ro else None
            snap["mean_2q_error"] = sum(g2) / len(g2) if g2 else None
        except Exception as e:
            snap["error"] = str(e)
        return snap

    def _write_results(self, results: List[IBMJobResult]) -> Optional[str]:
        """Raw counts next to the manifest: the data a reviewer would ask for."""
        if not self.last_manifest_path:
            return None
        path = self.last_manifest_path.replace("_jobs.json", "_counts.json")
        try:
            with open(path, "w") as f:
                json.dump([asdict(r) for r in results], f, indent=2)
            return path
        except OSError as e:
            print(f"⚠️ Could not write raw counts: {e}")
            return None

    def collect_results(self, manifest_path: str) -> List[IBMJobResult]:
        """Fetch results for jobs recorded in a manifest (e.g. after a timeout)."""
        if self.service is None:
            raise RuntimeError("collect_results needs a connected IBM service.")
        with open(manifest_path) as f:
            manifest = json.load(f)
        results: List[IBMJobResult] = []
        for entry in manifest["jobs"]:
            job = self.service.job(entry["job_id"])
            chunk = [tuple(x) for x in entry["pubs"]]
            results.extend(self._collect_job(job, chunk, manifest["backend"], manifest["shots"]))
        self.last_manifest_path = manifest_path
        self._write_results(results)
        return results

    def _collect_job(self, job, chunk, backend_name: str, shots: int) -> List[IBMJobResult]:
        job_id = job.job_id()
        try:
            result = job.result()
        except Exception as e:
            print(f"❌ Job {job_id} failed: {e}")
            return [IBMJobResult(circuit_name=name, backend_name=backend_name,
                                 job_id=job_id, counts={}, shots=shots,
                                 timestamp=datetime.now().isoformat(), success=False,
                                 error_message=str(e)) for name, _ in chunk]
        out = []
        for (name, _rep), pub_result in zip(chunk, result):
            # join_data() merges all classical registers into one bitstring,
            # in the same order as Aer's get_counts() (minus the spaces).
            counts = pub_result.join_data().get_counts()
            out.append(IBMJobResult(circuit_name=name, backend_name=backend_name,
                                    job_id=job_id, counts=dict(counts), shots=shots,
                                    timestamp=datetime.now().isoformat(), success=True))
        return out

    def _write_manifest(self, backend_name: str, shots: int, submitted,
                        extra: Optional[Dict] = None) -> Optional[str]:
        try:
            os.makedirs(self.manifest_dir, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(self.manifest_dir, f"{backend_name}_{stamp}_jobs.json")
            with open(path, "w") as f:
                manifest = {"backend": backend_name, "shots": shots,
                            "local_testing": self.local_testing,
                            "qiskit_versions": _library_versions(),
                            "jobs": [{"job_id": job.job_id(), "pubs": [list(c) for c in chunk]}
                                     for job, chunk in submitted]}
                manifest.update(extra or {})
                json.dump(manifest, f, indent=2, default=str)
            return path
        except OSError as e:
            print(f"⚠️ Could not write job manifest: {e}")
            return None

    # ----------------------------------------------------------- ZKC probe
    def run_zkc_probes(self, backend_name: str, edges: List[List[int]],
                       shots: int = 4096) -> Dict[tuple, float]:
        """Bell-state ZKC probe on each physical qubit pair, in ONE job.

        Returns {(a, b): ε} with ε = 1 - P(00 or 11). This is the
        layout-aware probe: noise is measured on the couplers a circuit
        actually uses, not on an arbitrary pair of the chip, so a circuit
        placed on worse-than-average qubits gets a correspondingly lenient
        threshold (and vice versa).
        """
        edges = [tuple(e) for e in dict.fromkeys(tuple(e) for e in edges)]
        if not edges:
            return {}
        backend = self.get_backend(backend_name)
        pubs = []
        for a, b in edges:
            probe = QuantumCircuit(2)
            probe.h(0)
            probe.cx(0, 1)
            probe.measure_all()
            pubs.append((transpile(probe, backend, initial_layout=[a, b],
                                   optimization_level=self.optimization_level,
                                   seed_transpiler=self.seed),))
        job = self._sampler(backend, shots).run(pubs, shots=shots)
        print(f"📤 Submitted layout-aware ZKC probe job {job.job_id()} to {backend.name} "
              f"({len(pubs)} qubit pairs x {shots} shots)")
        out = {}
        for edge, pub_result in zip(edges, job.result()):
            counts = pub_result.join_data().get_counts()
            total = sum(counts.values()) or 1
            fidelity = (counts.get("00", 0) + counts.get("11", 0)) / total
            out[edge] = float(max(0.001, 1.0 - fidelity))
        self.last_probe_job_id = job.job_id()
        return out

    def run_zkc_probe(self, backend_name: str, shots: int = 4096,
                      physical_qubits: Optional[List[int]] = None) -> float:
        """Bell-state ZKC probe on the device; returns measured loss ε = 1 - F."""
        backend = self.get_backend(backend_name)
        probe = QuantumCircuit(2)
        probe.h(0)
        probe.cx(0, 1)
        probe.measure_all()
        layout = physical_qubits[:2] if physical_qubits else None
        if layout is None:
            # GUESS: without a layout, use the first coupled pair, matching the
            # simulator probe's initial_layout=[0, 1] as closely as possible.
            cmap = getattr(backend, "coupling_map", None)
            edges = list(cmap.get_edges()) if cmap is not None else []
            layout = list(edges[0]) if edges else [0, 1]
        t_probe = transpile(probe, backend, initial_layout=layout,
                            optimization_level=self.optimization_level,
                            seed_transpiler=self.seed)
        job = self._sampler(backend, shots).run([(t_probe,)], shots=shots)
        print(f"📤 Submitted ZKC probe job {job.job_id()} to {backend.name}")
        counts = job.result()[0].join_data().get_counts()
        total = sum(counts.values()) or 1
        fidelity = (counts.get("00", 0) + counts.get("11", 0)) / total
        return float(max(0.001, 1.0 - fidelity))

class SimulatorRunner(IBMRunner):
    def __init__(self, seed: Optional[int] = None):
        self.seed = seed
        try:
            from qiskit_ibm_runtime.fake_provider import FakeBrisbane, FakeSherbrooke
        except:
            from qiskit.providers.fake_provider import FakeBrisbane, FakeSherbrooke
            
        self.backends = {'fake_brisbane': FakeBrisbane(), 'fake_sherbrooke': FakeSherbrooke()}
        print("⚠️ Using Local Simulator (Aer + Noise Model)")
    
    def execute_benchmark(self, circuits: Dict[str, QuantumCircuit], backend_name: str = 'fake_brisbane', shots: int = 1024, reps: int = 1, **kwargs) -> List[IBMJobResult]:
        from qiskit_aer import AerSimulator
        target_backend = self.backends.get(backend_name, self.backends['fake_brisbane'])
        sim = AerSimulator.from_backend(target_backend)

        # Seed transpiler and simulator per (circuit, rep) so that runs are
        # reproducible from `self.seed` and repetitions are independent draws
        # (a single shared seed_simulator correlates the reps' shot noise, and
        # an unseeded transpiler makes layouts vary from run to run).
        import numpy as np

        def _sub_seed(*parts):
            return int(np.random.SeedSequence([int(p) for p in parts]).generate_state(1)[0])

        results = []
        for ci, (name, qc) in enumerate(circuits.items()):
            for i in range(reps):
                if self.seed is None:
                    t_qc = transpile(qc, sim)
                    job = sim.run(t_qc, shots=shots)
                else:
                    t_qc = transpile(qc, sim, seed_transpiler=_sub_seed(self.seed, ci, i, 0))
                    job = sim.run(t_qc, shots=shots, seed_simulator=_sub_seed(self.seed, ci, i, 1))
                counts = job.result().get_counts()
                results.append(IBMJobResult(
                    circuit_name=name, backend_name=backend_name, job_id=f"sim_{name}_{i}",
                    counts=counts, shots=shots, timestamp=datetime.now().isoformat(), success=True
                ))
        return results
