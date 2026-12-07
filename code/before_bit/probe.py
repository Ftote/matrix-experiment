"""Feasibility probe for the "before the bit" follow-up (not part of any dataset).

Asks IBM for the raw measurement signal (meas_type="kerneled": one complex number
per shot per qubit, before it is turned into a 0 or a 1) on a tiny job, and only
checks that it comes back and in what format. Nothing is analyzed.
usage: python before_bit/probe.py --backend ibm_fez --account 4 --shots 1000
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collect import ROOT, build_circuit, connect, now, remaining_seconds
from qiskit_ibm_runtime import SamplerV2

ap = argparse.ArgumentParser()
ap.add_argument("--backend", required=True); ap.add_argument("--account", type=int, required=True)
ap.add_argument("--shots", type=int, default=1000)
a = ap.parse_args()
service = connect(a.account)
left, _ = remaining_seconds(service)
print("quota left before:", left)
if left is not None and left < 60:
    sys.exit("Not enough free quota.")
backend = service.backend(a.backend)
isa = build_circuit(backend)
sampler = SamplerV2(mode=backend)
sampler.options.execution.meas_type = "kerneled"
job = sampler.run([isa], shots=a.shots)
print("sent", job.job_id(), flush=True)
res = job.result()
data = res[0].data
out = ROOT / "data" / "before_bit" / "probe"
out.mkdir(parents=True, exist_ok=True)
info = {"job_id": job.job_id(), "backend": a.backend, "shots": a.shots, "finished_utc": now(), "fields": {}}
for name in dir(data):
    if name.startswith("_"): continue
    v = getattr(data, name)
    if isinstance(v, np.ndarray):
        np.save(out / f"{name}.npy", v)
        info["fields"][name] = {"shape": list(v.shape), "dtype": str(v.dtype)}
try:
    info["metrics"] = job.metrics()
except Exception as e:
    info["metrics"] = {"error": type(e).__name__}
(out / "job.json").write_text(json.dumps(info, indent=1, default=str))
print(json.dumps(info["fields"]), "billed:", info["metrics"].get("usage", info["metrics"]) if isinstance(info["metrics"], dict) else "")
print("quota left after:", remaining_seconds(service)[0])
