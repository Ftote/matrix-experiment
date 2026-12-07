"""Collection for PROTOCOL_FOLLOWUPS_v1.0.md. Refuses to send anything until the
protocol's timestamp proof is anchored in a Bitcoin block.

usage:
  python collect_followups.py pairs --pairs 4          follow-up 2 (section 3.1)
  python collect_followups.py beforebit                follow-up 3 (section 4.1), until the quota margin
  python collect_followups.py check                    builds every circuit, sends nothing

Follow-up 2: one pair = H job on ibm_kingston (account 3) and H job on ibm_fez
(account 4), submitted back to back, then both awaited. Saved like collect.py
(bits.npy, packed.npy, calibration.json, job.json) in data/F2/pair_<k>/<backend>/.

Follow-up 3: one job on ibm_fez (account 4) with three circuits Z (20,000 shots),
X (20,000) and H (100,000), raw signal (meas_type="kerneled"), saved as complex64
in data/F3/<index>_<job id>/{Z,X,H}.npy plus calibration.json and job.json.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, qasm3
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_ibm_runtime import SamplerV2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collect import ROOT, build_circuit, connect, now, remaining_seconds, unpack  # noqa: E402

PROTOCOL = ROOT / "PROTOCOL_FOLLOWUPS_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
MARGIN = 60
SHOTS_F2 = 100_000
SHOTS_F3 = {"Z": 20_000, "X": 20_000, "H": 100_000}
BLOCK_F3 = 20_000


def require_seal():
    out = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in out.stdout + out.stderr:
        sys.exit("Refused: the follow-ups protocol is not anchored in a Bitcoin block yet.")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def calibration(backend):
    props = backend.properties(refresh=True)
    return props.to_dict() if props else None


def metrics(job):
    try:
        return job.metrics()
    except Exception as e:
        return {"error": type(e).__name__}


def circuit(backend, gate):
    """All qubits get `gate` (None, 'x' or 'h'), then are measured; qubit i pinned to physical qubit i."""
    n = backend.num_qubits
    qc = QuantumCircuit(n)
    if gate == "x":
        qc.x(range(n))
    elif gate == "h":
        qc.h(range(n))
    qc.measure_all()
    pm = generate_preset_pass_manager(optimization_level=1, backend=backend, initial_layout=list(range(n)))
    isa = pm.run(qc)
    if isa.layout.final_index_layout() != list(range(n)):
        sys.exit("Unexpected qubit layout")
    return isa


def pairs(n_pairs, dry=False):
    s3, s4 = connect(3), connect(4)
    bk, bf = s3.backend("ibm_kingston"), s4.backend("ibm_fez")
    ik, if_ = build_circuit(bk), build_circuit(bf)
    print("follow-up 2 circuits built:", ik.count_ops(), if_.count_ops())
    if dry:
        return
    root = ROOT / "data" / "F2"
    start = len(list(root.glob("pair_*"))) if root.exists() else 0
    for k in range(start, start + n_pairs):
        l3, l4 = remaining_seconds(s3)[0], remaining_seconds(s4)[0]
        if (l3 is not None and l3 < MARGIN) or (l4 is not None and l4 < MARGIN):
            print(f"Stopping: quota left {l3} s (account 3), {l4} s (account 4)."); break
        cal = {"ibm_kingston": calibration(bk), "ibm_fez": calibration(bf)}
        t_sub = {}
        t_sub["ibm_kingston"] = now(); jk = SamplerV2(mode=bk).run([ik], shots=SHOTS_F2)
        t_sub["ibm_fez"] = now(); jf = SamplerV2(mode=bf).run([if_], shots=SHOTS_F2)
        print(f"[pair {k}] sent {jk.job_id()} (kingston) and {jf.job_id()} (fez)", flush=True)
        for name, job, isa, account in (("ibm_kingston", jk, ik, 3), ("ibm_fez", jf, if_, 4)):
            res = job.result()
            packed, bits = unpack(res[0].data.meas, isa.num_qubits)
            out = root / f"pair_{k}" / name
            out.mkdir(parents=True)
            np.save(out / "packed.npy", packed); np.save(out / "bits.npy", bits)
            (out / "calibration.json").write_text(json.dumps(cal[name], default=str))
            meta = {"protocol": "followups v1.0", "followup": 2, "pair": k, "backend": name, "account": account,
                    "job_id": job.job_id(), "submitted_utc": t_sub[name], "finished_utc": now(), "shots": SHOTS_F2,
                    "metrics": metrics(job), "transpiled_circuit_qasm3": qasm3.dumps(isa),
                    "sha256": {f: sha(out / f) for f in ("packed.npy", "bits.npy", "calibration.json")}}
            (out / "job.json").write_text(json.dumps(meta, indent=1, default=str))
            print(f"  saved {name}: fraction of 1s {bits.mean():.4f}", flush=True)
    print("quota left: account 3", remaining_seconds(s3)[0], "s, account 4", remaining_seconds(s4)[0], "s")


def result_with_retries(job, tries=5):
    """The raw-signal results are large (about 280 MB); a dropped connection is retried."""
    for t in range(tries):
        try:
            return job.result()
        except Exception as e:
            print(f"  download failed ({type(e).__name__}), retry {t + 1}/{tries}", flush=True)
            time.sleep(30)
    raise RuntimeError("download failed after retries")


def save_f3(job, order, isas, cal, sub, root, k, recovered=False):
    bf_q = isas["H"].num_qubits
    res = result_with_retries(job)
    out = root / f"{k:04d}_{job.job_id()}"
    out.mkdir()
    parts = {"Z": [], "X": [], "H": []}
    for i, c in enumerate(order):
        parts[c].append(np.asarray(res[i].data.meas))
    for c in ("Z", "X", "H"):
        v = np.concatenate(parts[c])
        assert v.shape == (SHOTS_F3[c], bf_q), v.shape
        np.save(out / f"{c}.npy", v.astype(np.complex64))
    (out / "calibration.json").write_text(json.dumps(cal, default=str))
    meta = {"protocol": "followups v1.0", "followup": 3, "backend": "ibm_fez", "account": 4, "job_id": job.job_id(),
            "submitted_utc": sub, "finished_utc": now(), "shots": SHOTS_F3, "pub_order": order, "meas_type": "kerneled",
            "recovered_after_failed_download": recovered,
            "metrics": metrics(job), "circuits_qasm3": {c: qasm3.dumps(isas[c]) for c in isas},
            "sha256": {f: sha(out / f) for f in ("Z.npy", "X.npy", "H.npy", "calibration.json")}}
    (out / "job.json").write_text(json.dumps(meta, indent=1, default=str))
    print(f"  saved {out.name}, billed {meta['metrics'].get('usage', {}).get('qpu_charge_time_seconds')} s", flush=True)


def recover(job_id):
    """Re-downloads a finished follow-up 3 job whose download failed. The calibration saved is the
    current one (the one at submission time was lost with the crash); this is recorded in job.json."""
    s4 = connect(4)
    bf = s4.backend("ibm_fez")
    isas = {"Z": circuit(bf, None), "X": circuit(bf, "x"), "H": circuit(bf, "h")}
    job = s4.job(job_id)
    order = ["Z", "X"] + ["H"] * (SHOTS_F3["H"] // BLOCK_F3)
    root = ROOT / "data" / "F3"
    k = len([p for p in root.iterdir() if p.is_dir()])
    created = str(job.metrics().get("timestamps", {}).get("created"))
    save_f3(job, order, isas, calibration(bf), created, root, k, recovered=True)


def beforebit(dry=False):
    s4 = connect(4)
    bf = s4.backend("ibm_fez")
    isas = {"Z": circuit(bf, None), "X": circuit(bf, "x"), "H": circuit(bf, "h")}
    print("follow-up 3 circuits built:", {k: dict(v.count_ops()) for k, v in isas.items()})
    if dry:
        return
    root = ROOT / "data" / "F3"
    root.mkdir(parents=True, exist_ok=True)
    k = len([p for p in root.iterdir() if p.is_dir()])
    while True:
        left = remaining_seconds(s4)[0]
        if left is not None and left < MARGIN:
            print(f"Stopping: {left} s of quota left on account 4."); break
        cal = calibration(bf)
        sampler = SamplerV2(mode=bf)
        sampler.options.execution.meas_type = "kerneled"
        sub = now()
        # IBM requires the same shot count for every circuit of a job: H runs as 5 blocks of 20,000
        # right after Z and X, which gives exactly Z 20,000, X 20,000, H 100,000 in one job.
        order = ["Z", "X"] + ["H"] * (SHOTS_F3["H"] // BLOCK_F3)
        job = sampler.run([(isas[c], None, BLOCK_F3) for c in order])
        print(f"[F3 job {k}] sent {job.job_id()}", flush=True)
        save_f3(job, order, isas, cal, sub, root, k)
        k += 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["pairs", "beforebit", "check", "recover"])
    ap.add_argument("--job")
    ap.add_argument("--pairs", type=int, default=4)
    a = ap.parse_args()
    if a.what == "check":
        pairs(0, dry=True); beforebit(dry=True)
    else:
        require_seal()
        if a.what == "recover":
            recover(a.job)
        else:
            pairs(a.pairs) if a.what == "pairs" else beforebit()
