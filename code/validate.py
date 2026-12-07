"""Applies the validation conditions of protocol v1.1, section 6, to the control results
and writes a summary table to data/controls/VALIDATION.md.

usage: python validate.py [--dir data/controls]
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = {
    "C1": "C1_randu",
    "C2": "C2_mersenne_twister",
    "C3": "C3_os_urandom",
    "C4": "C4_biased_os_urandom",
}
NIST_MAX_CHANCE_FLAGS = 4


def failed_tests(stream):
    """Names of the tests that fail on one stream, by the definitions of section 6."""
    failed = [f"NIST {name}" for name, t in stream["nist"]["per_test"].items() if t["flagged"]]
    for battery in ("rabbit", "alphabit"):
        if stream[f"testu01_{battery}"]["failures"]:
            failed.append(f"TestU01 {battery.capitalize()}")
    if not stream["compression"]["passed"]:
        failed.append("Compression")
    if "independence" in stream and not stream["independence"]["passed"]:
        failed.append("Independence")
    return failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "data" / "controls"))
    folder = Path(ap.parse_args().dir)
    res = {k: json.loads((folder / n / "results.json").read_text()) for k, n in NAMES.items()}

    lines = ["# Validation of the test chain (protocol v1.1, section 6)", ""]
    lines += ["| Control | Correlation map (raw data) | Raw stream: failed tests | Extracted stream: failed tests |",
              "|---|---|---|---|"]
    for k, r in res.items():
        corr = "pass" if r["correlations"]["passed"] else "FAIL"
        cells = []
        for s in ("raw", "extracted"):
            f = failed_tests(r[s])
            nist = r[s]["nist"]
            cells.append(("none" if not f else ", ".join(f))
                         + f" ({nist['flagged']}/{nist['subtests']} NIST subtests flagged)")
        lines.append(f"| {NAMES[k]} | {corr} | {cells[0]} | {cells[1]} |")

    checks = []
    c1_raw = failed_tests(res["C1"]["raw"])
    checks.append(("C1 fails on its raw stream", bool(c1_raw)))
    checks.append(("C1 fails the independence test", not res["C1"]["raw"]["independence"]["passed"]))
    c3 = res["C3"]
    c3_ok = c3["correlations"]["passed"] and c3["raw"]["independence"]["passed"]
    for s in ("raw", "extracted"):
        st = c3[s]
        c3_ok &= st["compression"]["passed"]
        c3_ok &= not st["testu01_rabbit"]["failures"] and not st["testu01_alphabit"]["failures"]
        c3_ok &= st["nist"]["flagged"] <= NIST_MAX_CHANCE_FLAGS
    checks.append((f"C3 passes everything on both streams, independence included "
                   f"(at most {NIST_MAX_CHANCE_FLAGS} NIST flags each)", bool(c3_ok)))
    c4_freq = res["C4"]["raw"]["nist"]["per_test"].get("Frequency", {}).get("flagged", 0) > 0
    checks.append(("C4 fails the NIST Frequency test on its raw stream", c4_freq))
    checks.append(("C4 passes the independence test (the bias alone does not trigger it)",
                   res["C4"]["raw"]["independence"]["passed"]))

    lines += ["", "## Conditions", ""]
    lines += [f"- {'PASSED' if ok else 'NOT MET'}: {text}" for text, ok in checks]
    verdict = all(ok for _, ok in checks)
    lines += ["", f"**Test chain {'VALIDATED' if verdict else 'BROKEN: analysis stops (section 6)'}.**", ""]
    (folder / "VALIDATION.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
