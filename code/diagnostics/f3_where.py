"""Diagnostic for follow-up 3 (descriptive): where do H shots depart from the mixture?
For the most departing qubits: observed minus expected H counts per position bin, in sigma,
and the same test per job (not pooled)."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "followups"))
import analyze_followups as A
ROOT = Path(__file__).resolve().parents[2]
r = json.loads((ROOT / "data/analysis/followups/F3.json").read_text())
top = sorted(r["3a"], key=lambda d: d["p"])[:4]
qs = [d["qubit"] for d in top]
print("most departing:", [(d["qubit"], round(d["chi2"] / d["dof"], 1), f"{d['middle_excess']:+.1e}") for d in top])
H = {q: [] for q in qs}; per_job_dep = []
tot = {c: np.zeros((156, 52)) for c in "ZXH"}
for job in A.load_f3():
    c0, c1, sg = A.geometry(job["Z"], job["X"])
    h = {}
    for c in "ZXH":
        p, _ = A.project(job[c], c0, c1, sg)
        h[c] = np.array([np.histogram(p[:, j], A.EDGES)[0] for j in range(156)]); tot[c] += h[c]
    per_job_dep.append(sum(A.mixture_test(h["Z"][j], h["X"][j], h["H"][j])["p"] < 0.01 / 156 for j in range(156)))
print("departing qubits per job (not pooled):", per_job_dep)
centers = np.concatenate([[-1.03], (A.EDGES[1:-2] + A.EDGES[2:-1]) / 2, [2.03]])
for q in qs:
    hz, hx, hh = tot["Z"][q], tot["X"][q], tot["H"][q]
    m = A.mixture_test(hz, hx, hh); w = m["w"]
    fz = (hz + .5) / (hz.sum() + 26); fx = (hx + .5) / (hx.sum() + 26); n = hh.sum()
    e = n * (w * fx + (1 - w) * fz); v = e + n**2 * (w**2 * fx * (1 - fx) / hx.sum() + (1 - w)**2 * fz * (1 - fz) / hz.sum())
    d = (hh - e) / np.sqrt(v)
    big = np.argsort(-np.abs(d))[:6]
    print(f"qubit {q}: w={w:.3f}; biggest bin deviations (position, sigma, H share vs mixture share):",
          [(round(float(centers[b]), 2), round(float(d[b]), 1), f"{hh[b]/n:.2e}/{e[b]/n:.2e}") for b in sorted(big)])
