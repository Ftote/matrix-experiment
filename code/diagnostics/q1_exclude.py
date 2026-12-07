"""Diagnostic (protocol v1.1, rule 4): rerun the tests that failed on Q1 without the
qubits found by q1_trace.py (significant pairs and lag-1). If the failures vanish,
they trace to those qubits, i.e. to the hardware, not to the whole stream."""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
import analyze
from extract import BitWriter, raw_stream, von_neumann

EXCLUDED = sorted({145, 147, 130, 131, 112, 113, 121, 123, 21, 36, 146, 125, 127, 141, 24, 27, 143, 126})
keep = [i for i in range(156) if i not in EXCLUDED]
out = ROOT / "data" / "diagnostics" / "Q1_without_flagged_qubits"
out.mkdir(parents=True, exist_ok=True)
folders = sorted(p for p in (ROOT / "data" / "Q1").iterdir() if p.is_dir())
raw = BitWriter(out / "raw.bin", 100_000_000); ext = BitWriter(out / "extracted.bin", 100_000_000)
for f in folders:
    job = np.load(f / "bits.npy")[:, keep]
    raw.add(raw_stream(job)); ext.add(von_neumann(job))
nr, ne = raw.close(), ext.close()
nr8, ne8 = nr - nr % 8, ne - ne % 8
res = {"excluded_qubits": EXCLUDED, "qubits_kept": len(keep), "raw_bits": nr, "extracted_bits": ne}
res["raw_independence"] = analyze.independence(out / "raw.bin", len(keep))
print("raw independence passed:", res["raw_independence"]["passed"], flush=True)
for b in ("rabbit", "alphabit"):
    r = analyze.testu01(out / "extracted.bin", b, ne8, out / "testu01_extracted")
    res[f"extracted_{b}"] = r
    print(f"extracted {b}: {len(r['failures'])} failures", r["failures"], flush=True)
(out / "results.json").write_text(json.dumps(res, indent=2))
