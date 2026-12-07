"""Diagnostic for follow-up 3 (descriptive, after the primary analysis): do the 0 and 1 clouds
move during a job? Z and X run first, then H in 5 blocks of 20,000 shots. For each H block, the
median position of shots read as 0 and as 1 (should be 0 and 1 if nothing moved), and test 3a
redone with H block 1 only (closest in time to Z and X) versus block 5."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "followups"))
import analyze_followups as A
ROOT = Path(__file__).resolve().parents[2]
r = json.loads((ROOT / "data/analysis/followups/F3.json").read_text())
dep = r["3a_summary"]["qubits_departing"]
a3 = r["3a"]
print("3a departing:", len(dep), "| median middle excess (departing) %.2e, (others) %.2e" % (
    np.median([a3[q]["middle_excess"] for q in dep]), np.median([a3[q]["middle_excess"] for q in range(156) if q not in dep])))
print("   chi2/dof departing: median %.1f; w departing median %.3f" % (np.median([a3[q]["chi2"] / a3[q]["dof"] for q in dep]), np.median([a3[q]["w"] for q in dep])))
q = 156; shift0 = np.zeros((5, q)); shift1 = np.zeros((5, q)); nj = 0
hz = np.zeros((q, 52)); hx = np.zeros((q, 52)); hb = {1: np.zeros((q, 52)), 5: np.zeros((q, 52))}
for job in A.load_f3():
    c0, c1, sg = A.geometry(job["Z"], job["X"])
    pz, _ = A.project(job["Z"], c0, c1, sg); px, _ = A.project(job["X"], c0, c1, sg)
    ph, _ = A.project(job["H"], c0, c1, sg)
    for b in range(5):
        blk = ph[b * 20000:(b + 1) * 20000]
        for j in range(q):
            v = blk[:, j]; shift0[b, j] += np.median(v[v < .5]); shift1[b, j] += np.median(v[v >= .5]) - 1
    for j in range(q):
        hz[j] += np.histogram(pz[:, j], A.EDGES)[0]; hx[j] += np.histogram(px[:, j], A.EDGES)[0]
        hb[1][j] += np.histogram(ph[:20000, j], A.EDGES)[0]; hb[5][j] += np.histogram(ph[80000:, j], A.EDGES)[0]
    nj += 1
shift0 /= nj; shift1 /= nj
print("Median |shift| of the 0 cloud (in units of the 0-1 distance), H blocks 1..5:", np.round(np.median(np.abs(shift0), 1), 4))
print("Median |shift| of the 1 cloud, H blocks 1..5:                          ", np.round(np.median(np.abs(shift1), 1), 4))
thr = 0.01 / 156
for b in (1, 5):
    d = [j for j in range(q) if A.mixture_test(hz[j], hx[j], hb[b][j])["p"] < thr]
    print(f"3a with H block {b} only (20,000 shots x {nj} jobs): {len(d)} qubits depart")
