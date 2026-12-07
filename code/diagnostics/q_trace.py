"""Diagnostic (protocol v1.1, rule 4 and section 8), same method as q1_trace.py for any dataset:
which qubits carry the correlations and the drift, and are they neighbours on the chip
or faulty by IBM's own calibration?
usage: python diagnostics/q_trace.py Q2"""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy import stats
ROOT = Path(__file__).resolve().parents[2]
ds = sys.argv[1]
folders = sorted(p for p in (ROOT / "data" / ds).iterdir() if p.is_dir())
q = 156; n = 0; s = np.zeros(q); cross = np.zeros((q, q))
la = np.zeros(q); lb = np.zeros(q); lc = np.zeros(q); m = 0
job_ones = []; job_shots = []
for f in folders:
    x = np.load(f / "bits.npy").astype(np.float64)
    n += len(x); s += x.sum(0); cross += x.T @ x
    a, b = x[:-1], x[1:]; m += len(a); la += a.sum(0); lb += b.sum(0); lc += (a * b).sum(0)
    job_ones.append(x.sum(0)); job_shots.append(len(x))
mean = s / n; cov = cross / n - np.outer(mean, mean); sd = np.sqrt(np.diag(cov))
corr = cov / np.outer(sd, sd)
thr = 0.01 / 12402
iu = np.triu_indices(q, 1); r = corr[iu]; p = 2 * stats.norm.sf(np.abs(r) * math.sqrt(n))
cal = json.loads((folders[0] / "calibration.json").read_text())
edges = {tuple(sorted(g["qubits"])) for g in cal.get("gates", []) if len(g.get("qubits", [])) == 2}
nb = {i: sorted({b for e in edges for b in e if i in e} - {i}) for i in range(q)}
ro = {i: [x["value"] for x in cal["qubits"][i] if x["name"] == "readout_error"][0] for i in range(q)}
faulty = sorted(i for i in range(q) if ro[i] > 0.10)
print("Faulty by calibration (readout error > 10%):", [(i, round(ro[i], 3), nb[i]) for i in faulty])
print("Significant qubit pairs (Bonferroni):")
for k in np.argsort(p):
    if p[k] >= thr: break
    i, j = int(iu[0][k]), int(iu[1][k])
    print(f"  {i:3d}-{j:3d}  r={r[k]:+.4f}  p={p[k]:.1e}  neighbours_on_chip={(i, j) in edges}  readout_err {ro[i]:.3f}/{ro[j]:.3f}")
ma, mb = la / m, lb / m
lr = (lc / m - ma * mb) / np.sqrt(ma * (1 - ma) * mb * (1 - mb)); lp = 2 * stats.norm.sf(np.abs(lr) * math.sqrt(m))
print("Significant lag-1 qubits:", [(int(i), round(float(lr[i]), 4), round(ro[int(i)], 3)) for i in np.flatnonzero(lp < thr)])
ones = np.array(job_ones); shots = np.array(job_shots)
dp = np.array([stats.chi2_contingency(np.stack([ones[:, j], shots - ones[:, j]]))[1] for j in range(q)])
fr = ones / shots[:, None]
print("Drifting qubits (fraction of 1s, first 5 jobs -> last 5 jobs):")
for j in np.flatnonzero(dp < thr):
    print(f"  {j:3d}  p={dp[j]:.1e}  {fr[:5, j].mean():.4f} -> {fr[-5:, j].mean():.4f}  readout_err {ro[j]:.3f}")
print("All qubits, fraction of 1s first 5 jobs -> last 5 jobs: %.4f -> %.4f" % (fr[:5].mean(), fr[-5:].mean()))
d = fr[-5:].mean(0) - fr[:5].mean(0)
print("Qubits whose fraction of 1s went down: %d of %d" % ((d < 0).sum(), q))
