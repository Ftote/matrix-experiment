"""Analyzes a real quantum dataset (protocol v1.1, sections 5 to 7).

usage: python analyze_q.py --dataset Q1

1. Reads the saved jobs of data/<dataset>/ in job order and sends them through
   exactly the same pipeline as the controls (run_controls.run).
2. Measures each qubit's fraction of 1s over the whole dataset and builds the
   matching control C4 with that bias, same layout and same length.
Results: data/analysis/<dataset>/<name>/results.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from run_controls import run
from sources import BiasedOsRandom

ROOT = Path(__file__).resolve().parent.parent


class SavedJobs:
    def __init__(self, dataset):
        self.name = dataset
        self.folders = sorted(p for p in (ROOT / "data" / dataset).iterdir() if p.is_dir())
        self.i = 0

    def job(self, shots, qubits):
        if self.i == len(self.folders):
            return None
        bits = np.load(self.folders[self.i] / "bits.npy")
        assert bits.shape == (shots, qubits), bits.shape
        self.i += 1
        return bits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--bits", type=int, default=100_000_000)
    ap.add_argument("--skip", nargs="*", default=[])
    a = ap.parse_args()
    out = ROOT / "data" / "analysis" / a.dataset
    out.mkdir(parents=True, exist_ok=True)

    q = SavedJobs(a.dataset)
    meta = json.loads((q.folders[0] / "job.json").read_text())
    shots, qubits = meta["shots"], meta["qubits"]

    ones = np.zeros(qubits)
    for f in q.folders:
        ones += np.load(f / "bits.npy").sum(axis=0)
    fraction = ones / (shots * len(q.folders))
    (out / "ones_fraction_per_qubit.json").write_text(json.dumps(fraction.tolist()))
    print(f"{a.dataset}: {len(q.folders)} jobs, fraction of 1s per qubit from {fraction.min():.4f} "
          f"to {fraction.max():.4f}, median {np.median(fraction):.4f}", flush=True)

    run(a.dataset, a.bits, qubits, shots, out, set(a.skip), source=q)
    c4 = BiasedOsRandom(ones_fraction=fraction)
    c4.name = f"C4_biased_os_urandom_{a.dataset}"
    run("C4", a.bits, qubits, shots, out, set(a.skip), source=c4)


if __name__ == "__main__":
    main()
