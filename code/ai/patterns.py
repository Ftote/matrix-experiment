"""AI follow-up, pattern-memory predictor (PROTOCOL_AI_v1.0.md, sections 4 to 7).

For a context length L, the model reads the training part of a stream and
remembers, for each of the 2^L possible sequences of L bits, how often the next
bit was 0 and how often it was 1. To predict, it looks at the L previous bits
and answers the bit that followed most often (0 on a tie or an unseen context).
This is an n-gram model, the ancestor of today's language models.

usage: python patterns.py --train C1a --cross C1b --kind raw

Split of the 100M-bit stream (same as before): train 0..20/26, test 22/26..end
(20/26..22/26 unused, kept as the old validation part); cross test: the whole
other stream. Score: accuracy, one-sided binomial z against 50%.
Results: data/ai/patterns/<train>_<kind>.json
"""

import argparse
import json
import math
import time

import numpy as np
from scipy import stats

import ai_data

LENGTHS = (3, 4, 6, 8, 12, 16, 20, 24)
ALPHA = 0.01 / 32  # Bonferroni over the 32 tests on quantum data (8 lengths x 4 tests)
BLOCK = 8_000_000
OUT = ai_data.ROOT / "data" / "ai" / "patterns"


def contexts(s, lo, hi, L):
    """Yields (context codes, next bits) for every position p in [lo+L, hi): context = bits p-L..p-1."""
    for a in range(lo + L, hi, BLOCK):
        b = min(a + BLOCK, hi)
        x = np.asarray(s[a - L:b], dtype=np.int64)
        n = b - a
        c = np.zeros(n, dtype=np.int64)
        for k in range(L):
            c = (c << 1) | x[k:k + n]
        yield c, x[L:L + n]


def train(s, lo, hi, L):
    ones = np.zeros(1 << L, dtype=np.int64)
    total = np.zeros(1 << L, dtype=np.int64)
    for c, y in contexts(s, lo, hi, L):
        ones += np.bincount(c, weights=y, minlength=1 << L).astype(np.int64)
        total += np.bincount(c, minlength=1 << L)
    pred = (2 * ones > total).astype(np.int8)  # majority; tie or unseen -> 0
    return pred, int((total == 0).sum())


def test(pred, s, lo, hi, L):
    right = n = 0
    for c, y in contexts(s, lo, hi, L):
        right += int((pred[c] == y).sum())
        n += len(y)
    acc = right / n
    z = (right - n / 2) / math.sqrt(n / 4)
    p = float(stats.norm.sf(z))
    return {"predictions": n, "accuracy": acc, "z": z, "p": p, "significant": p < ALPHA}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--cross")
    ap.add_argument("--kind", choices=["raw", "extracted"], default="extracted")
    a = ap.parse_args()
    s = ai_data.stream(a.train, a.kind)
    other = ai_data.stream(a.cross, a.kind) if a.cross else None
    N = len(s)
    res = {"train": a.train, "cross": a.cross, "kind": a.kind, "alpha": ALPHA, "lengths": {}}
    for L in LENGTHS:
        t0 = time.time()
        pred, unseen = train(s, 0, N * 20 // 26, L)
        r = {"unseen_contexts": unseen, "tests": {f"{a.train} held-out": test(pred, s, N * 22 // 26, N, L)}}
        if other is not None:
            r["tests"][f"{a.cross} (other)"] = test(pred, other, 0, len(other), L)
        res["lengths"][L] = r
        line = "  ".join(f"{k}: {v['accuracy']:.6f} z={v['z']:+.1f}{' *' if v['significant'] else ''}"
                         for k, v in r["tests"].items())
        print(f"[{a.train} {a.kind}] L={L:2d}  {line}  ({time.time() - t0:.0f}s)", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.train}_{a.kind}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
