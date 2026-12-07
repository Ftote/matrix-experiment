"""Runs the full pipeline on the control streams only (protocol v1.1, section 6).

usage: python run_controls.py [--bits N] [--controls C1 C2 C3 C4] [--qubits Q] [--shots-per-job S]

For each control:
  1. generate jobs shaped like real hardware data (shots x qubits),
  2. save all raw bits, build the raw stream (first N raw bits) and the
     von Neumann extracted stream (N bits), both in protocol order,
  3. correlation map on the raw data,
  4. compression, NIST SP 800-22, TestU01 Rabbit and Alphabit on both streams,
  5. the bias-aware independence test on the raw stream.
Results go to data/controls/<name>/results.json.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

import analyze
from extract import BitWriter, raw_stream, von_neumann
from sources import CONTROLS

ROOT = Path(__file__).resolve().parent.parent
STREAMS = ("raw", "extracted")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_stream(path, bits, out, skip, log):
    """Compression, NIST and TestU01 on one stream file of exactly `bits` bits."""
    res = {"bits": bits, "sha256": sha256(path)}
    res["compression"] = analyze.compression(path)
    log(f"compression passed: {res['compression']['passed']}")
    sequences = min(analyze.NIST_SEQUENCES, bits // analyze.NIST_SEQ_BITS)
    if "nist" not in skip and sequences >= 1:
        res["nist"] = analyze.nist(path, out / f"nist_{path.stem}", sequences)
        log(f"NIST: {res['nist']['flagged']} flagged of {res['nist']['subtests']} subtests")
    for battery in ("rabbit", "alphabit"):
        if battery not in skip:
            r = analyze.testu01(path, battery, bits, out / f"testu01_{path.stem}")
            res[f"testu01_{battery}"] = r
            log(f"TestU01 {battery}: {len(r['failures'])} failures, {len(r['flagged'])} flagged")
    return res


def run(key, bits, qubits, shots_per_job, out_root, skip, source=None):
    source = source if source is not None else CONTROLS[key]()
    out = out_root / source.name
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()

    def log(msg):
        print(f"[{source.name}] {msg}", flush=True)

    paths = {s: out / f"{s}.bin" for s in STREAMS}
    writers = {s: BitWriter(paths[s], bits) for s in STREAMS}
    corr = analyze.CorrelationMap(qubits)
    jobs = 0
    with open(out / "raw_all.bin", "wb") as raw_all:
        while not writers["extracted"].full:
            job = source.job(shots_per_job, qubits)
            if job is None:  # a real dataset ran out of jobs
                break
            raw_all.write(np.packbits(job.reshape(-1)).tobytes())
            corr.add(job)
            writers["raw"].add(raw_stream(job))
            writers["extracted"].add(von_neumann(job))
            jobs += 1
    written = {s: writers[s].close() for s in STREAMS}
    log(f"{jobs} jobs, raw stream {written['raw']:,} bits, extracted stream {written['extracted']:,} bits")

    results = {
        "source": source.name,
        "layout": {"qubits": qubits, "shots_per_job": shots_per_job, "jobs": jobs},
        "raw_all_sha256": sha256(out / "raw_all.bin"),
        "correlations": corr.result(),
    }
    log(f"correlations passed: {results['correlations']['passed']}")
    for s in STREAMS:
        results[s] = test_stream(paths[s], written[s], out, skip, lambda m, s=s: log(f"{s}: {m}"))
    results["raw"]["independence"] = analyze.independence(paths["raw"], qubits)
    log(f"raw: independence passed: {results['raw']['independence']['passed']}")

    results["seconds"] = round(time.time() - started)
    (out / "results.json").write_text(json.dumps(results, indent=2))
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bits", type=int, default=100_000_000)
    ap.add_argument("--controls", nargs="+", default=["C1", "C2", "C3", "C4"])
    ap.add_argument("--qubits", type=int, default=156)
    ap.add_argument("--shots-per-job", type=int, default=100_000)
    ap.add_argument("--out", default=str(ROOT / "data" / "controls"))
    ap.add_argument("--skip", nargs="*", default=[], help="nist rabbit alphabit")
    a = ap.parse_args()
    for key in a.controls:
        run(key, a.bits, a.qubits, a.shots_per_job, Path(a.out), set(a.skip))


if __name__ == "__main__":
    main()
