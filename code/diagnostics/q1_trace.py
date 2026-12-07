"""Diagnostic (protocol v1.1, rule 4 and section 8), run after the primary Q1 analysis:
which qubits carry the correlations, and are they physical neighbours on the chip?"""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy import stats
ROOT = Path(__file__).resolve().parents[2]
folders = sorted(p for p in (ROOT / "data" / "Q1").iterdir() if p.is_dir())
q = 156; n = 0; s = np.zeros(q); cross = np.zeros((q, q))
la = np.zeros(q); lb = np.zeros(q); lc = np.zeros(q); m = 0
job_ones = []
for f in folders:
    x = np.load(f / "bits.npy").astype(np.float64)
    n += len(x); s += x.sum(0); cross += x.T @ x
    a, b = x[:-1], x[1:]; m += len(a); la += a.sum(0); lb += b.sum(0); lc += (a * b).sum(0)
    job_ones.append(x.sum(0) / len(x))
mean = s / n; cov = cross / n - np.outer(mean, mean); sd = np.sqrt(np.diag(cov))
corr = cov / np.outer(sd, sd)
thr = 0.01 / 12402
iu = np.triu_indices(q, 1); r = corr[iu]; p = 2 * stats.norm.sf(np.abs(r) * math.sqrt(n))
cal = json.loads((folders[0] / "calibration.json").read_text())
gates = cal.get("gates", [])
edges = {tuple(sorted(g["qubits"])) for g in gates if len(g.get("qubits", [])) == 2}
ro = {i: [x["value"] for x in cal["qubits"][i] if x["name"] == "readout_error"][0] for i in range(q)}
print("Significant qubit pairs (Bonferroni):")
for k in np.argsort(p):
    if p[k] >= thr: break
    i, j = int(iu[0][k]), int(iu[1][k])
    print(f"  {i:3d}-{j:3d}  r={r[k]:+.4f}  neighbours_on_chip={(i, j) in edges}  readout_err {ro[i]:.3f}/{ro[j]:.3f}")
ma, mb = la / m, lb / m
# lag-1 correlation per qubit (bits are 0/1, so the variance is mean*(1-mean))
lr = (lc / m - ma * mb) / np.sqrt(ma * (1 - ma) * mb * (1 - mb)); lp = 2 * stats.norm.sf(np.abs(lr) * math.sqrt(m))
print("Significant shot-to-shot (lag-1) qubits:", [(int(i), round(float(lr[i]), 4), round(ro[int(i)], 3)) for i in np.flatnonzero(lp < thr)])
jo = np.array(job_ones)
print("Overall fraction of 1s, part 1 (jobs 0-19) vs part 2 (jobs 20-25): %.4f vs %.4f" % (jo[:20].mean(), jo[20:].mean()))
