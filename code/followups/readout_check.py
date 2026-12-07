"""PROTOCOL_READOUT_v1.0.md: is the follow-up 3 departure the other qubits' readout?

usage:
  python readout_check.py check      builds the circuits on ibm_kingston, sends nothing
  python readout_check.py collect    collection (refused until the protocol is anchored in Bitcoin)
  python readout_check.py recover --job ID
  python readout_check.py analyze
  python readout_check.py selftest   analysis on a simulated chip (no real data read)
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
from qiskit.circuit import ParameterVector
from qiskit.transpiler import generate_preset_pass_manager

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_followups as A  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "PROTOCOL_READOUT_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
DATA = ROOT / "data" / "F3check"
BACKEND, ACCOUNT, MARGIN, SHOTS = "ibm_kingston", 3, 60, 100
SETS = {"Z": 200, "X": 200, "R": 400, "H": 600}
SEED = 20261207


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def circuits(backend):
    n = backend.num_qubits
    pm = generate_preset_pass_manager(optimization_level=1, backend=backend, initial_layout=list(range(n)))
    th = ParameterVector("t", n)
    qr = QuantumCircuit(n)
    for i in range(n):
        qr.rx(th[i], i)
    qr.measure_all()
    ph = ParameterVector("p", 1)
    qh = QuantumCircuit(n)
    qh.h(range(n)); qh.rz(ph[0], 0); qh.measure_all()
    out = {}
    for name, qc in (("rx", qr), ("h", qh)):
        isa = pm.run(qc)
        if isa.layout.final_index_layout() != list(range(n)):
            sys.exit("Unexpected qubit layout")
        out[name] = isa
    # bound parameter order of the compiled rx circuit must be t[0..n-1]
    assert [p.name for p in out["rx"].parameters] == [f"t[{i}]" for i in range(n)]
    return out


def parameter_sets(n, k):
    rng = np.random.default_rng(SEED + k)
    R = rng.integers(0, 2, (SETS["R"], n)).astype(np.int8)
    return {"Z": np.zeros((SETS["Z"], n)), "X": np.full((SETS["X"], n), np.pi), "R": R * np.pi,
            "H": np.zeros((SETS["H"], 1))}, R


def require_seal():
    out = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in out.stdout + out.stderr:
        sys.exit("Refused: the readout protocol is not anchored in a Bitcoin block yet.")


def result_with_retries(job, tries=5):
    for t in range(tries):
        try:
            return job.result()
        except Exception as e:
            print(f"  download failed ({type(e).__name__}), retry {t + 1}/{tries}", flush=True)
            time.sleep(30)
    raise RuntimeError("download failed after retries")


def save(job, n, k, R, isas, cal, sub, recovered=False):
    from collect import now
    res = result_with_retries(job)
    out = DATA / f"{k:04d}_{job.job_id()}"
    out.mkdir(parents=True)
    for i, c in enumerate(("Z", "X", "R", "H")):
        v = np.asarray(res[i].data.meas)
        v = v.reshape(-1, n)  # parameter set by parameter set, shot by shot
        assert v.shape == (SETS[c] * SHOTS, n), (c, v.shape)
        np.save(out / f"{c}.npy", v.astype(np.complex64))
    np.save(out / "R_strings.npy", R)
    (out / "calibration.json").write_text(json.dumps(cal, default=str))
    try:
        metrics = job.metrics()
    except Exception as e:
        metrics = {"error": type(e).__name__}
    meta = {"protocol": "readout v1.0", "backend": BACKEND, "account": ACCOUNT, "job_id": job.job_id(),
            "submitted_utc": sub, "finished_utc": now(), "sets": SETS, "shots_per_set": SHOTS, "seed": SEED + k,
            "meas_type": "kerneled", "recovered_after_failed_download": recovered, "metrics": metrics,
            "circuits_qasm3": {c: qasm3.dumps(v) for c, v in isas.items()},
            "sha256": {f: sha(out / f) for f in ("Z.npy", "X.npy", "R.npy", "H.npy", "R_strings.npy", "calibration.json")}}
    (out / "job.json").write_text(json.dumps(meta, indent=1, default=str))
    print(f"  saved {out.name}, billed {metrics.get('usage', {}).get('qpu_charge_time_seconds') if isinstance(metrics, dict) else metrics} s", flush=True)


def collect(dry=False):
    from collect import connect, now, remaining_seconds
    from qiskit_ibm_runtime import SamplerV2
    s = connect(ACCOUNT)
    b = s.backend(BACKEND)
    n = b.num_qubits
    isas = circuits(b)
    print("circuits:", {k: dict(v.count_ops()) for k, v in isas.items()}, "quota left:", remaining_seconds(s)[0])
    if dry:
        return
    DATA.mkdir(parents=True, exist_ok=True)
    k = len([p for p in DATA.iterdir() if p.is_dir()])
    while True:
        left = remaining_seconds(s)[0]
        if left is not None and left < MARGIN:
            print(f"Stopping: {left} s of quota left."); break
        ps, R = parameter_sets(n, k)
        props = b.properties(refresh=True)
        cal = props.to_dict() if props else None
        sampler = SamplerV2(mode=b)
        sampler.options.execution.meas_type = "kerneled"
        sub = now()
        job = sampler.run([(isas["rx"], ps["Z"], SHOTS), (isas["rx"], ps["X"], SHOTS),
                           (isas["rx"], ps["R"], SHOTS), (isas["h"], ps["H"], SHOTS)])
        print(f"[check job {k}] sent {job.job_id()}", flush=True)
        save(job, n, k, R, isas, cal, sub)
        k += 1


def recover(job_id):
    from collect import connect
    s = connect(ACCOUNT)
    b = s.backend(BACKEND)
    n = b.num_qubits
    k = len([p for p in DATA.iterdir() if p.is_dir()])
    _, R = parameter_sets(n, k)
    job = s.job(job_id)
    props = b.properties(refresh=True)
    save(job, n, k, R, circuits(b), props.to_dict() if props else None,
         str(job.metrics().get("timestamps", {}).get("created")), recovered=True)


def analyze(jobs):
    """jobs: iterable of dicts Z, X, R, H (complex, (shots, q)) and R_strings ((400, q) 0/1)."""
    hist = None
    for job in jobs:
        q = job["H"].shape[1]
        if hist is None:
            hist = {c: np.zeros((q, len(A.EDGES) - 1)) for c in ("Z", "X", "R0", "R1", "H")}
        c0, c1, sg = A.geometry(job["Z"], job["X"])
        prep = np.repeat(job["R_strings"], SHOTS, axis=0).astype(bool)  # (40,000, q): prepared state per shot
        pos = {c: A.project(job[c], c0, c1, sg)[0] for c in ("Z", "X", "R", "H")}
        for j in range(q):
            for c in ("Z", "X", "H"):
                hist[c][j] += np.histogram(pos[c][:, j], A.EDGES)[0]
            hist["R0"][j] += np.histogram(pos["R"][~prep[:, j], j], A.EDGES)[0]
            hist["R1"][j] += np.histogram(pos["R"][prep[:, j], j], A.EDGES)[0]
    q = hist["H"].shape[0]
    thr = 0.01 / q
    t_same = [A.mixture_test(hist["Z"][j], hist["X"][j], hist["H"][j]) for j in range(q)]
    t_rand = [A.mixture_test(hist["R0"][j], hist["R1"][j], hist["H"][j]) for j in range(q)]
    d_same = [j for j in range(q) if t_same[j]["p"] < thr]
    d_rand = [j for j in range(q) if t_rand[j]["p"] < thr]
    if len(d_same) < 5:
        verdict = "inconclusive (the effect does not show on this machine at this sample size)"
    elif len(d_rand) <= max(2, 0.2 * len(d_same)):
        verdict = "H_readout supported"
    elif len(d_rand) >= 0.5 * len(d_same):
        verdict = "H_candidate kept"
    else:
        verdict = "partly explained"
    return {"D_same": d_same, "D_random": d_rand, "verdict": verdict,
            "T_same": [{"qubit": j, **t_same[j]} for j in range(q)], "T_random": [{"qubit": j, **t_rand[j]} for j in range(q)]}


def load():
    for f in sorted(DATA.iterdir()):
        if f.is_dir():
            d = {c: np.load(f / f"{c}.npy") for c in ("Z", "X", "R", "H")}
            d["R_strings"] = np.load(f / "R_strings.npy")
            yield d


def selftest():
    rng = np.random.default_rng(1)
    q = 24

    def chip(states, alpha):
        """Readout: center 0 or 1+0.2j, noise 0.15, plus a shift alpha * (share of OTHER qubits in 1 - 0.5)
        on the readout axis for qubits 0..11 (they 'share a readout line' with everyone)."""
        others = (states.sum(1, keepdims=True) - states) / (q - 1)
        shift = np.zeros(states.shape); shift[:, :12] = alpha * (others[:, :12] - 0.5)
        base = states * (1 + 0.2j)
        return base + shift * (1 + 0.2j) + rng.normal(0, .15, states.shape) + 1j * rng.normal(0, .15, states.shape)

    def job(alpha, extra_mid=False):
        Rs = rng.integers(0, 2, (SETS["R"], q))
        st = {"Z": np.zeros((20000, q)), "X": np.ones((20000, q)), "R": np.repeat(Rs, SHOTS, 0),
              "H": (rng.random((60000, q)) < .5).astype(float)}
        d = {c: chip(st[c], alpha) for c in st}
        if extra_mid:  # a true non-mixture on qubit 20: 2% of H shots in the middle
            m = rng.random(60000) < .02; d["H"][m, 20] = 0.5 + 0.1j + rng.normal(0, .15, m.sum())
        d["R_strings"] = Rs
        return d

    r = analyze([job(0.15) for _ in range(3)])
    print("simulated shared readout (qubits 0-11):", "D_same", r["D_same"], "| D_random", r["D_random"], "|", r["verdict"])
    r = analyze([job(0.0, extra_mid=True) for _ in range(3)])
    print("simulated true non-mixture on qubit 20, no shared readout:", "D_same", r["D_same"], "| D_random", r["D_random"], "|", r["verdict"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["check", "collect", "recover", "analyze", "selftest"])
    ap.add_argument("--job")
    a = ap.parse_args()
    if a.what == "selftest":
        selftest()
    elif a.what == "check":
        collect(dry=True)
    elif a.what == "analyze":
        res = analyze(load())
        out = ROOT / "data" / "analysis" / "followups"; out.mkdir(parents=True, exist_ok=True)
        (out / "F3check.json").write_text(json.dumps(res, indent=1))
        print("D_same:", len(res["D_same"]), res["D_same"]); print("D_random:", len(res["D_random"]), res["D_random"])
        print("Verdict:", res["verdict"])
    else:
        require_seal()
        collect() if a.what == "collect" else recover(a.job)
