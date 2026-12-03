"""Refresh the browser's source-circuit diagrams from the verifier's presets.

Run from the repository root with python -m webapp.export_circuit_diagrams.
"""
import json
from pathlib import Path

from qiskit.converters import circuit_to_dag

from verify import load_circuit
from webapp.app import EXAMPLE_CIRCUITS, REPO_ROOT


def describe_circuit(source):
    circuit = load_circuit(source)
    layers = []
    for layer in circuit_to_dag(circuit).layers():
        operations = []
        for node in layer["graph"].op_nodes():
            operation = {
                "name": node.op.name,
                "qubits": [circuit.find_bit(qubit).index for qubit in node.qargs],
                "bits": [circuit.find_bit(bit).index for bit in node.cargs],
            }
            # The stress fixture binds new random angles when loaded per run.
            # Its diagram describes only the stable circuit topology.
            if node.op.params and source.suffix == ".qasm":
                operation["parameters"] = [float(value) for value in node.op.params]
            operations.append(operation)
        layers.append(operations)
    return {
        "qubits": circuit.num_qubits,
        "bits": circuit.num_clbits,
        "source": str(source.relative_to(REPO_ROOT)),
        "layers": layers,
    }


if __name__ == "__main__":
    circuits = {
        name: describe_circuit(preset["path"])
        for name, preset in EXAMPLE_CIRCUITS.items()
    }
    destination = Path(__file__).with_name("static") / "circuits.json"
    destination.write_text(json.dumps(circuits, separators=(",", ":")) + "\n")
