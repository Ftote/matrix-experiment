"""Collects quantum bits from IBM Quantum hardware (protocol v1.1, section 3.1).

usage: python collect.py --backend ibm_kingston --dataset Q1 --jobs N [--shots S]
       python collect.py --backend ibm_kingston --dataset pilot --jobs 1 --shots 10000

Circuit: a Hadamard gate on every qubit of the machine, then a measurement of
every qubit. Qubit i of the circuit is pinned to physical qubit i, so the bit
in column i of every saved matrix comes from physical qubit i.

For each job, in data/<dataset>/<job index>_<job id>/:
  bits.npy         uint8 matrix (shots, qubits) of 0 and 1, column i = physical qubit i
  packed.npy       the bit array exactly as IBM returned it (packed bytes)
  calibration.json the machine's calibration data at submission time
  job.json         backend, job id, UTC times, shots, qubit mapping, quantum
                   seconds billed, transpiled circuit, SHA-256 of every file

Jobs are sent one at a time; each is fully saved before the next is sent.
Before sending, the script checks the remaining free quota and stops if the
next job could exceed it. It never uses paid access.
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, qasm3
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

ROOT = Path(__file__).resolve().parent.parent
SECRET = ROOT / "secret"


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def connect(account=1):
    """Account 1 uses secret/ibm-api-key.txt, account N > 1 uses secret/ibm-api-key-N.txt.
    The instance CRN file is optional: without it, the free (Open) instance is picked."""
    suffix = "" if account == 1 else f"-{account}"
    token = (SECRET / f"ibm-api-key{suffix}.txt").read_text(encoding="utf-8-sig").strip()
    crn_file = SECRET / f"ibm-instance-crn{suffix}.txt"
    crn = crn_file.read_text(encoding="utf-8-sig").strip() if crn_file.exists() else None
    return QiskitRuntimeService(channel="ibm_quantum_platform", token=token, instance=crn)


def build_circuit(backend):
    n = backend.num_qubits
    qc = QuantumCircuit(n)
    qc.h(range(n))
    qc.measure_all()
    pm = generate_preset_pass_manager(optimization_level=1, backend=backend,
                                      initial_layout=list(range(n)))
    isa = pm.run(qc)
    # check the pinning: circuit qubit i must sit on physical qubit i
    layout = isa.layout.final_index_layout()
    if layout != list(range(n)):
        sys.exit(f"Unexpected qubit layout: {layout[:10]}...")
    return isa


def unpack(bit_array, n):
    """Packed IBM bit array -> (shots, n) matrix, column i = classical bit i = physical qubit i."""
    packed = bit_array.array  # (shots, ceil(n/8)), big endian, last bit = classical bit 0
    bits = np.unpackbits(packed, axis=1)[:, -n:][:, ::-1]
    return packed, np.ascontiguousarray(bits, dtype=np.uint8)


def remaining_seconds(service):
    u = service.usage()
    return u.get("usage_remaining_seconds"), u


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True)
    ap.add_argument("--dataset", required=True, help="Q1, Q2 or pilot")
    ap.add_argument("--jobs", type=int, required=True)
    ap.add_argument("--shots", type=int, default=100_000)
    ap.add_argument("--account", type=int, default=1, help="1: secret/ibm-api-key.txt, N: secret/ibm-api-key-N.txt")
    ap.add_argument("--max-seconds-per-job", type=float, default=60,
                    help="the script stops if the free quota left is below this")
    a = ap.parse_args()

    service = connect(a.account)
    backend = service.backend(a.backend)
    n = backend.num_qubits
    out_root = ROOT / "data" / a.dataset
    out_root.mkdir(parents=True, exist_ok=True)
    start_index = len([p for p in out_root.iterdir() if p.is_dir()])
    isa = build_circuit(backend)
    sampler = SamplerV2(mode=backend)

    for k in range(a.jobs):
        left, _ = remaining_seconds(service)
        if left is not None and left < a.max_seconds_per_job:
            print(f"Stopping: {left} s of free quota left, below the {a.max_seconds_per_job} s safety margin.")
            break
        props = backend.properties(refresh=True)
        calibration = props.to_dict() if props else None
        submitted = now()
        job = sampler.run([isa], shots=a.shots)
        print(f"[{a.dataset} job {start_index + k}] sent {job.job_id()} on {a.backend}, {a.shots} shots", flush=True)
        result = job.result()
        finished = now()
        packed, bits = unpack(result[0].data.meas, n)
        assert bits.shape == (a.shots, n)

        folder = out_root / f"{start_index + k:04d}_{job.job_id()}"
        folder.mkdir()
        np.save(folder / "packed.npy", packed)
        np.save(folder / "bits.npy", bits)
        (folder / "calibration.json").write_text(json.dumps(calibration, default=str))
        try:
            metrics = job.metrics()
        except Exception as e:
            metrics = {"error": type(e).__name__}
        meta = {
            "protocol": "v1.1",
            "dataset": a.dataset,
            "backend": a.backend,
            "job_id": job.job_id(),
            "ibm_account": a.account,
            "submitted_utc": submitted,
            "finished_utc": finished,
            "shots": a.shots,
            "qubits": n,
            "column_i_is_physical_qubit_i": True,
            "metrics": metrics,
            "transpiled_circuit_qasm3": qasm3.dumps(isa),
            "sha256": {f: sha256_file(folder / f) for f in ("packed.npy", "bits.npy", "calibration.json")},
        }
        (folder / "job.json").write_text(json.dumps(meta, indent=2, default=str))
        ones = bits.mean()
        print(f"  saved {folder.name}: {bits.size:,} bits, fraction of 1s {ones:.4f}, "
              f"billed {metrics.get('usage', {}).get('qpu_charge_time_seconds') if isinstance(metrics, dict) else '?'} s",
              flush=True)
        time.sleep(1)

    left, usage = remaining_seconds(service)
    print(f"Free quota left: {left} s of {usage.get('usage_limit_seconds')} s")


if __name__ == "__main__":
    main()
