"""Diagnostic for follow-up 3 (descriptive): does the analog position of a qubit depend on the
0/1 state of its chip neighbours in the same shot? For every chip edge (i, j), on H shots: mean
residual of j when i reads 1 minus when i reads 0 (residual = position minus own cloud center,
centered per job and cloud), as a z score. Also: share of the 3c residual links that are chip neighbours."""
import sys, json, math
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "followups"))
import analyze_followups as A
ROOT = Path(__file__).resolve().parents[2]
first = sorted((ROOT / "data/F3").iterdir())[0]
edges = sorted(A.chip_edges(first / "calibration.json"))
dirs = edges + [(j, i) for i, j in edges]
S = {e: [0.0, 0.0, 0, 0, 0.0, 0.0] for e in dirs}  # sum1, sum0, n1, n0, sq1, sq0
for job in A.load_f3():
    c0, c1, sg = A.geometry(job["Z"], job["X"])
    pos, _ = A.project(job["H"], c0, c1, sg)
    bit = pos > .5; res = pos - bit
    for v in (0, 1):
        m = bit == v; mean = (res * m).sum(0) / np.maximum(m.sum(0), 1); res = np.where(m, res - mean, res)
    for (i, j) in dirs:
        b = bit[:, i]; r = res[:, j]
        s = S[(i, j)]; s[0] += r[b].sum(); s[1] += r[~b].sum(); s[2] += b.sum(); s[3] += (~b).sum()
        s[4] += (r[b] ** 2).sum(); s[5] += (r[~b] ** 2).sum()
z = {}
for e, (s1, s0, n1, n0, q1, q0) in S.items():
    m1, m0 = s1 / n1, s0 / n0; v1, v0 = q1 / n1 - m1 ** 2, q0 / n0 - m0 ** 2
    z[e] = (m1 - m0) / math.sqrt(v1 / n1 + v0 / n0)
zz = np.array(list(z.values()))
thr = A.stats.norm.isf(0.01 / len(zz) / 2)
print(f"chip edges (both directions): {len(zz)}; neighbour state shifts the analog position significantly on {int((abs(zz) > thr).sum())} (threshold |z| > {thr:.1f}); median |z| {np.median(abs(zz)):.1f}")
r = json.loads((ROOT / "data/analysis/followups/F3.json").read_text())
dep = set(r["3a_summary"]["qubits_departing"])
strong = {}
for (i, j), v in z.items():
    strong[j] = max(strong.get(j, 0), abs(v))
sd = [strong.get(q, 0) for q in dep]; so = [strong.get(q, 0) for q in range(156) if q not in dep]
print(f"strongest neighbour effect per qubit, median |z|: 3a-departing qubits {np.median(sd):.1f}, others {np.median(so):.1f}")
links = r["3c"]["pair_links"]
nb = sum(l["neighbours"] for l in links); bs = sum(l["bits_significant"] for l in links)
print(f"3c residual links: {len(links)}, chip neighbours {nb}, also significant in the bits {bs}")
zs = sorted(abs(l["z_residual"]) for l in links)
print("3c |z| quartiles:", [round(zs[int(k * (len(zs) - 1))], 1) for k in (0, .25, .5, .75, 1)])
json.dump({"neighbour_shift_z": {f"{i}-{j}": v for (i, j), v in z.items()}}, open(ROOT / "data/diagnostics/F3_neighbours.json", "w"))
