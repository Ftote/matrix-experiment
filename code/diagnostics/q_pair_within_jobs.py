"""Diagnostic: is a qubit-pair correlation still there once each job's own mean is removed?
If it vanishes, the pair only shares a slow drift across jobs (calibration), not a shot-level link.
usage: python diagnostics/q_pair_within_jobs.py Q2 44 77 32 33"""
import math, sys
from pathlib import Path
import numpy as np
from scipy import stats
ROOT = Path(__file__).resolve().parents[2]
ds = sys.argv[1]; pairs = list(zip(map(int, sys.argv[2::2]), map(int, sys.argv[3::2])))
folders = sorted(p for p in (ROOT / "data" / ds).iterdir() if p.is_dir())
acc = {pr: [0.0, 0.0, 0.0, 0] for pr in pairs}; fr = {pr: [] for pr in pairs}
for f in folders:
    x = np.load(f / "bits.npy", mmap_mode="r")
    for (i, j) in pairs:
        a = x[:, i].astype(np.float64); b = x[:, j].astype(np.float64)
        a -= a.mean(); b -= b.mean()
        s = acc[(i, j)]; s[0] += (a * b).sum(); s[1] += (a * a).sum(); s[2] += (b * b).sum(); s[3] += len(a)
for (i, j), (sab, saa, sbb, n) in acc.items():
    r = sab / math.sqrt(saa * sbb); p = 2 * stats.norm.sf(abs(r) * math.sqrt(n))
    print(f"{i}-{j}: within-job r={r:+.4f}  p={p:.1e}  (Bonferroni threshold 8.1e-07)")
