"""Cost test v1.1, section 6 trace (after the primary analysis, descriptive)."""
import json
import numpy as np
D = "data/cost_v1.1"
res, pos, byjob = {}, {}, {}
for part in (1, 2):
    j = json.load(open(f"{D}/part{part}/job.json"))
    for c in j["circuits"]:
        n, t, d = c["n"], c["type"], c["d"]
        bits = np.unpackbits(np.load(f"{D}/part{part}/{c['file']}"), axis=1)[:, ::-1][:, :n]
        res.setdefault((t, d, n), []).append(bits)
        byjob.setdefault((part, t, d, n), []).append(float((bits.sum(1) == 0).mean()))
        if n == 40:
            pos.setdefault((t, d), []).append(bits.mean(0))
print("1) R_B = ln F_B/F_C by size (fit window 4..16, tested 24..40)")
for d in (2, 6):
    row = []
    for n in (4, 8, 12, 16, 24, 32, 40):
        F = {t: np.mean([(b.sum(1) == 0).mean() for b in res[(t, d, n)]]) for t in "CB"}
        row.append(f"n{n}:{np.log(F['B']/F['C']):+.3f}")
    print(f"  d={d} ", " ".join(row))
print("2) Same, per job (drift / reproducibility)")
for d in (2, 6):
    for part in (1, 2):
        row = []
        for n in (4, 8, 12, 16, 24, 32, 40):
            F = {t: np.mean(byjob[(part, t, d, n)]) for t in "CB"}
            row.append(f"{np.log(F['B']/F['C']):+.3f}")
        print(f"  d={d} job{part} ", " ".join(row))
print("3) Error rate per line position at n=40 (C minus B; positive = C worse)")
for d in (2, 6):
    C = np.mean(pos[("C", d)], 0); B = np.mean(pos[("B", d)], 0); A = np.mean(pos[("A", d)], 0)
    diff = C - B
    print(f"  d={d}  sum(C-B)={diff.sum():.3f}  positions 0-3: {diff[:4].sum():.3f}  4-15: {diff[4:16].sum():.3f}  16-39: {diff[16:].sum():.3f}")
    top = np.argsort(-diff)[:6]
    print("   largest C-B:", ", ".join(f"pos{k}:{diff[k]:+.3f}" for k in top))
    print("   per position A/C/B mean:", f"{A.mean():.4f}/{C.mean():.4f}/{B.mean():.4f}")
