"""Diagnostic (AI protocol section 6, machine-specific pattern): rerun the pattern predictor
on Q1's extracted stream without the 18 qubits traced to hardware in v1.1
(data/diagnostics/Q1_without_flagged_qubits/extracted.bin), same split."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai"))
import patterns
ROOT = Path(__file__).resolve().parents[2]
s = np.unpackbits(np.fromfile(ROOT / "data/diagnostics/Q1_without_flagged_qubits/extracted.bin", dtype=np.uint8))
N = len(s); out = {}
for L in (3, 4, 6):
    pred, _ = patterns.train(s, 0, N * 20 // 26, L)
    r = patterns.test(pred, s, N * 22 // 26, N, L); out[L] = r
    print(f"Q1 without 18 flagged qubits, L={L}: held-out {r['accuracy']:.6f} z={r['z']:+.1f} ({r['predictions']:,} predictions)")
(ROOT / "data/ai/patterns/Q1_without_flagged_diagnostic.json").write_text(json.dumps(out, indent=1))
