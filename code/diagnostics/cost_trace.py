"""Cost test, descriptive (after the primary analysis): success ignoring the positions on the faulty stretch of the line."""
import json
import numpy as np
D = "data/cost"
SKIP = {8, 9, 10, 15}  # qubits 17, 27, 28 (cz 27-28: 9.9% error) and 11 (readout error 45%), from the calibration at submission
res = {}
for part in (1, 2):
    j = json.load(open(f"{D}/part{part}/job.json"))
    for c in j["circuits"]:
        n = c["n"]
        bits = np.unpackbits(np.load(f"{D}/part{part}/{c['file']}"), axis=1)[:, ::-1][:, :n]
        keep = [k for k in range(n) if k not in SKIP]
        res.setdefault((c["type"], c["d"], n), []).append(float((bits[:, keep].sum(1) == 0).mean()))
for d in (2, 6):
    for n in (4, 8, 16, 32, 64):
        F = {t: np.mean(res[(t, d, n)]) for t in "ACB"}
        rb = np.log(F["B"] / F["C"]) if F["B"] > 0 and F["C"] > 0 else None
        print(f"d={d} n={n:2d}  F_A={F['A']:.4f} F_C={F['C']:.4f} F_B={F['B']:.4f}  ln F_B/F_C={'n/a' if rb is None else round(rb, 3)}")
