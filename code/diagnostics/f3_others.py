"""Diagnostic for follow-up 3 (descriptive): does a qubit's analog position depend on the 0/1
state of the OTHER qubits of the same shot (any qubit, not only chip neighbours, e.g. qubits
sharing a readout line)? Pass 1: for each qubit j, linear fit of its H residual on the centered
bits of the 155 others (pooled over jobs). Pass 2: test 3a again with that predicted
shift removed from Z, X and H alike, each circuit with its own bits. If the departures vanish, they come from the readout of the others."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "followups"))
import analyze_followups as A
from scipy import stats
ROOT = Path(__file__).resolve().parents[2]
q = 156

def prep(job):
    c0, c1, sg = A.geometry(job["Z"], job["X"])
    pos, _ = A.project(job["H"], c0, c1, sg)
    bit = (pos > .5).astype(np.float64); res = pos - bit
    for v in (0, 1):
        m = bit == v; mean = (res * m).sum(0) / np.maximum(m.sum(0), 1); res = np.where(m, res - mean, res)
    return c0, c1, sg, pos, bit - bit.mean(0), res

BB = np.zeros((q, q)); BR = np.zeros((q, q)); RR = np.zeros(q); n = 0
for job in A.load_f3():
    *_, Bc, R = prep(job)
    BB += Bc.T @ Bc; BR += Bc.T @ R; RR += (R * R).sum(0); n += len(R)
beta = np.zeros((q, q)); r2 = np.zeros(q); F = np.zeros(q)
for j in range(q):
    o = [i for i in range(q) if i != j]
    b = np.linalg.solve(BB[np.ix_(o, o)], BR[o, j]); beta[o, j] = b
    ss = b @ BR[o, j]; r2[j] = ss / RR[j]
    F[j] = (ss / (q - 1)) / ((RR[j] - ss) / (n - q))
pF = stats.f.sf(F, q - 1, n - q)
print(f"qubits whose analog residual depends on the others' bits (p < 0.01/156): {int((pF < 0.01/156).sum())} of 156; median share of residual variance explained {np.median(r2):.2e}, max {r2.max():.2e} (qubit {int(r2.argmax())})")
hz = np.zeros((q, 52)); hx = np.zeros((q, 52)); hh = np.zeros((q, 52)); hc = np.zeros((q, 52)); hzc = np.zeros((q, 52)); hxc = np.zeros((q, 52))
for job in A.load_f3():
    c0, c1, sg, pos, Bc, R = prep(job)
    pz, _ = A.project(job["Z"], c0, c1, sg); px, _ = A.project(job["X"], c0, c1, sg)
    mu = (pos > .5).mean(0)  # H mean bits, the reference point of the fit
    corr = pos - Bc @ beta
    pz_c = pz - ((pz > .5) - mu) @ beta; px_c = px - ((px > .5) - mu) @ beta  # same correction, each circuit's own bits
    for j in range(q):
        hz[j] += np.histogram(pz[:, j], A.EDGES)[0]; hx[j] += np.histogram(px[:, j], A.EDGES)[0]
        hh[j] += np.histogram(pos[:, j], A.EDGES)[0]; hc[j] += np.histogram(corr[:, j], A.EDGES)[0]
        hzc[j] += np.histogram(pz_c[:, j], A.EDGES)[0]; hxc[j] += np.histogram(px_c[:, j], A.EDGES)[0]
thr = 0.01 / q
before = [j for j in range(q) if A.mixture_test(hz[j], hx[j], hh[j])["p"] < thr]
after = [j for j in range(q) if A.mixture_test(hzc[j], hxc[j], hc[j])["p"] < thr]
print(f"3a departing qubits: {len(before)} as analyzed; {len(after)} once the effect of the other qubits' bits is removed")
print("still departing:", after)
json.dump({"r2": r2.tolist(), "p": pF.tolist(), "departing_after": after}, open(ROOT / "data/diagnostics/F3_others.json", "w"))
