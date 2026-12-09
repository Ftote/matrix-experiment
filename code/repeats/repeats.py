"""Repeats test (PROTOCOL_REPEATS_v1.0.md): count long stretches of bits that appear twice.

  python repeats.py controls            the control streams of section 5.4 (no quantum data read)
  python repeats.py quantum             the quantum streams (refused until the protocol is anchored)
  python repeats.py raw                 the quantum raw streams, section 5.5 (same condition)

A window is L consecutive bits of one stream. A repeat is a pair of equal windows, in two streams or in one
stream at least L positions apart, counted once per maximal run: the pair counts only if the bits just before
the two windows differ, or if one window starts its stream (left maximal). Without this, a match of length
L + k would count k + 1 times and the counts would not follow a Poisson law.
"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

import numpy as np
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "analysis" / "repeats"
WORK = DATA / "repeats_work"
PROTOCOL = ROOT / "PROTOCOL_REPEATS_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
LS = [32, 36, 40, 44, 48, 52, 56, 60, 64]
DECIDE = [48, 56, 64]
ALPHA = 0.01 / 3
N_QUBITS = 156
NOMINAL_STREAMS = int(os.environ.get("REPEATS_STREAMS", 96 * N_QUBITS))
NOMINAL_BITS = 25_000
REC = np.dtype([("v", "<u8"), ("s", "<u2"), ("pos", "<u4"), ("prev", "u1"), ("vlen", "u1")])
NB = 256  # buckets on the first 8 bits


# ---------------------------------------------------------------- streams

def quantum_jobs():
    """(machine, job label, packed.npy path) for every job of section 3, in a fixed order."""
    jobs = []
    for s in ("Q1", "Q2"):
        for d in sorted((DATA / s).iterdir()):
            if (d / "packed.npy").exists():
                jobs.append(("ibm_kingston" if s == "Q1" else "ibm_fez", f"{s}/{d.name}", d / "packed.npy"))
    for p in sorted((DATA / "F2").glob("pair_*/*/packed.npy")):
        jobs.append((p.parent.name, f"F2/{p.parent.parent.name}/{p.parent.name}", p))
    for d in sorted((DATA / "intention").glob("t*_*")):
        jobs.append(("ibm_fez", f"intention/{d.name}", d / "packed.npy"))
    return jobs


def check_unique(jobs):
    """Section 6.2: every job file read once, no file content twice."""
    hs = [hashlib.sha256(p.read_bytes()).hexdigest() for _, _, p in jobs]
    if len(set(hs)) != len(hs) or len({str(p) for _, _, p in jobs}) != len(jobs):
        sys.exit("Duplicate job file: stop (protocol section 6.2).")
    return hs


def unpack(packed):
    bits = np.unpackbits(packed, axis=1)[:, -N_QUBITS:][:, ::-1]
    return np.ascontiguousarray(bits, dtype=np.uint8)


def von_neumann(col):
    n = len(col) - len(col) % 2
    a, b = col[0:n:2], col[1:n:2]
    return a[a != b]


def quantum_streams(extract=True):
    jobs = quantum_jobs()
    hashes = check_unique(jobs)
    meta = []
    def gen():
        for j, (machine, label, p) in enumerate(jobs):
            bits = unpack(np.load(p))
            for q in range(N_QUBITS):
                col = bits[:, q]
                meta.append({"machine": machine, "job": j, "qubit": q})
                yield von_neumann(col) if extract else col.copy()
    return gen(), meta, {"jobs": [l for _, l, _ in jobs], "sha256": hashes}


def control_streams(kind, seed=20261209):
    """Section 5.4 controls: 14,976 streams of 25,000 bits, as one generator would produce them."""
    S, n = NOMINAL_STREAMS, NOMINAL_BITS
    meta = [{"machine": "m0" if i < S // 2 else "m1", "job": i // N_QUBITS, "qubit": i % N_QUBITS} for i in range(S)]
    rng = np.random.Generator(np.random.PCG64(seed))
    if kind == "urandom":
        def gen():
            for _ in range(S):
                yield np.unpackbits(np.frombuffer(os.urandom(n // 8), dtype=np.uint8))
    elif kind == "short_cycle":  # one random block of 2^26 bits, looped: a period of 2^26
        block = np.unpackbits(np.frombuffer(os.urandom(2 ** 23), dtype=np.uint8))
        def gen():
            for i in range(S):
                idx = (np.arange(n, dtype=np.int64) + i * n) % len(block)
                yield block[idx]
    elif kind == "seed_pool":  # xorshift32, each stream seeded from a pool of 2^20 seeds
        seeds = rng.integers(1, 2 ** 20, size=S, dtype=np.uint64).astype(np.uint32)
        out = np.empty((n, S), dtype=np.uint8)
        x = seeds.copy()
        for t in range(n):
            x ^= (x << np.uint32(13)); x ^= (x >> np.uint32(17)); x ^= (x << np.uint32(5))
            out[t] = (x >> np.uint32(31)).astype(np.uint8)
        def gen():
            for i in range(S):
                yield np.ascontiguousarray(out[:, i])
    elif kind == "java_lcg":  # java.util.Random, one continuous run, top bit of the 48 bit state
        a, c, m = 0x5DEECE66D, 0xB, 1 << 48
        s0 = (int(rng.integers(0, 2 ** 48)) ^ a) % m
        def geom(k):  # 1 + a + ... + a^(k-1) mod m, by doubling
            total, power, base_sum, base_pow = 0, 1, 1, a
            while k:
                if k & 1:
                    total = (total + power * base_sum) % m
                    power = (power * base_pow) % m
                base_sum = (base_sum * (1 + base_pow)) % m
                base_pow = (base_pow * base_pow) % m
                k >>= 1
            return total
        def jump(s, k):
            return (pow(a, k, m) * s + c * geom(k)) % m
        starts = np.array([jump(s0, i * n) for i in range(S)], dtype=np.uint64)
        out = np.empty((n, S), dtype=np.uint8)
        x = starts.copy(); A, C, MASK = np.uint64(a), np.uint64(c), np.uint64(m - 1)
        for t in range(n):
            x = (x * A + C) & MASK
            out[t] = (x >> np.uint64(47)).astype(np.uint8)
        def gen():
            for i in range(S):
                yield np.ascontiguousarray(out[:, i])
    elif kind == "mersenne":  # MT19937, one continuous run
        mt = np.random.RandomState(seed)
        def gen():
            for _ in range(S):
                yield mt.randint(0, 2, size=n, dtype=np.uint8)
    else:
        raise ValueError(kind)
    return gen(), meta, {"kind": kind}


# ---------------------------------------------------------------- windows to disk

def windows(b, sid):
    n = len(b)
    if n == 0:
        return np.empty(0, REC)
    pad = np.concatenate([b, np.zeros(63, np.uint8)])
    w = np.lib.stride_tricks.sliding_window_view(pad, 64)
    v = np.packbits(w, axis=1).view(">u8").ravel().astype("<u8")
    r = np.empty(n, REC)
    r["v"] = v; r["s"] = sid; r["pos"] = np.arange(n)
    r["prev"][0] = 2; r["prev"][1:] = b[:-1]
    r["vlen"] = np.minimum(n - np.arange(n), 64)
    return r


def to_buckets(streams, tag):
    d = WORK / tag
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("b*.bin"):
        f.unlink()
    files = [open(d / f"b{k:03d}.bin", "ab") for k in range(NB)]
    lengths, batch, size = [], [], 0
    def flush():
        if not batch:
            return
        r = np.concatenate(batch); batch.clear()
        k = (r["v"] >> np.uint64(56)).astype(np.int64)
        order = np.argsort(k, kind="stable"); r, k = r[order], k[order]
        cuts = np.searchsorted(k, np.arange(NB + 1))
        for i in range(NB):
            if cuts[i + 1] > cuts[i]:
                files[i].write(r[cuts[i]:cuts[i + 1]].tobytes())
    for sid, b in enumerate(streams):
        lengths.append(len(b))
        batch.append(windows(b, sid)); size += len(b)
        if size > 8_000_000:
            flush(); size = 0
    flush()
    for f in files:
        f.close()
    return np.array(lengths, dtype=np.int64)


# ---------------------------------------------------------------- counting

def left_max_pairs_in_groups(gid, prev):
    """Number of left maximal pairs inside each group, summed: C(g,2) - C(g0,2) - C(g1,2)."""
    tot = 0
    for p in (None, 0, 1):
        sel = np.ones(len(gid), bool) if p is None else (prev == p)
        _, c = np.unique(gid[sel], return_counts=True)
        x = int((c * (c - 1) // 2).sum())
        tot += x if p is None else -x
    return tot


def count_bucket(r, keep_pairs_for):
    r = r[np.argsort(r["v"], kind="stable")]
    res, pairs = {}, {}
    for L in LS:
        m = r["vlen"] >= L
        x = r[m]
        if len(x) < 2:
            res[L] = 0; continue
        pre = x["v"] >> np.uint64(64 - L)
        new = np.empty(len(x), bool); new[0] = True; new[1:] = pre[1:] != pre[:-1]
        gid = np.cumsum(new) - 1
        size = np.bincount(gid)
        inm = size[gid] >= 2
        if not inm.any():
            res[L] = 0; continue
        g, y = gid[inm], x[inm]
        total = left_max_pairs_in_groups(g, y["prev"])
        # same stream, closer than L: excluded (enumerated, rare)
        if y["pos"].max() >= 2 ** 18 or g.max() >= 2 ** 30:
            raise RuntimeError("key overflow")
        key = (g.astype(np.uint64) << np.uint64(34)) | (y["s"].astype(np.uint64) << np.uint64(18)) | y["pos"].astype(np.uint64)
        o = np.argsort(key, kind="stable"); key, yo = key[o], y[o]
        lo = np.searchsorted(key, key - np.uint64(L - 1), side="left")
        close = []
        for i in np.nonzero(np.arange(len(key)) - lo > 0)[0]:
            for j in range(lo[i], i):
                if (key[i] >> np.uint64(18)) == (key[j] >> np.uint64(18)):
                    close.append((j, i))
        for j, i in close:
            pi, pj = yo["prev"][i], yo["prev"][j]
            if pi == 2 or pj == 2 or pi != pj:
                total -= 1
        res[L] = total
        if L in keep_pairs_for and total and len(key) <= 200_000:
            lst = []
            go = (key >> np.uint64(34)).astype(np.int64)
            cut = np.flatnonzero(np.diff(go)) + 1
            closeset = set(close)
            for grp in np.split(np.arange(len(key)), cut):
                for a_i in range(len(grp)):
                    for b_i in range(a_i + 1, len(grp)):
                        A, B = grp[a_i], grp[b_i]
                        if (A, B) in closeset:
                            continue
                        pa, pb = yo["prev"][A], yo["prev"][B]
                        if pa == 2 or pb == 2 or pa != pb:
                            lst.append((int(yo["s"][A]), int(yo["pos"][A]), int(yo["s"][B]), int(yo["pos"][B]), int(yo["v"][A])))
            pairs[L] = lst
    return res, pairs


def expected(lengths, meta, L):
    """E(L) overall and by category: (pairs + start pairs) / 2^(L+1) between streams; same formula inside a stream
    for pairs at distance >= L."""
    m = np.maximum(lengths - L + 1, 0).astype(float)
    def between(groups):  # sum over pairs of different streams within each group: m_a m_b + (m_a + m_b - 1)
        tot = 0.0
        for idx in groups.values():
            mm = m[idx]; g = len(mm); G1 = mm.sum(); G2 = (mm ** 2).sum()
            tot += (G1 ** 2 - G2) / 2 + (g - 1) * G1 - g * (g - 1) / 2
        return tot
    def groups(keyf):
        d = {}
        for i, me in enumerate(meta):
            d.setdefault(keyf(me), []).append(i)
        return {k: np.array(v) for k, v in d.items()}
    all_ = between({0: np.arange(len(m))})
    mach = between(groups(lambda e: e["machine"]))
    mq = between(groups(lambda e: (e["machine"], e["qubit"])))
    job = between(groups(lambda e: e["job"]))
    k = np.maximum(m - L, 0)
    same = float((k * (k + 1) / 2).sum() + k.sum())
    f = 2.0 ** -(L + 1)
    cats = {"same stream": same * f, "same qubit, different jobs": mq * f, "different qubits, same job": job * f,
            "same machine, other": (mach - mq - job) * f, "different machines": (all_ - mach) * f}
    return sum(cats.values()), cats


def category(a, b, meta):
    A, B = meta[a], meta[b]
    if a == b: return "same stream"
    if A["machine"] != B["machine"]: return "different machines"
    if A["qubit"] == B["qubit"]: return "same qubit, different jobs"
    if A["job"] == B["job"]: return "different qubits, same job"
    return "same machine, other"


def run(tag, streams, meta, info):
    t0 = time.time()
    lengths = to_buckets(streams, tag)
    C = {L: 0 for L in LS}; pairs = {L: [] for L in DECIDE}
    for k in range(NB):
        f = WORK / tag / f"b{k:03d}.bin"
        r = np.fromfile(f, dtype=REC)
        if len(r):
            res, pr = count_bucket(r, DECIDE)
            for L in LS: C[L] += res[L]
            for L, lst in pr.items(): pairs[L] += lst
        f.unlink()
    out = {"tag": tag, "info": info, "streams": len(lengths), "bits": int(lengths.sum()), "levels": {}}
    flagged = False
    for L in LS:
        E, cats = expected(lengths, meta, L)
        p = float(poisson.sf(C[L] - 1, E)) if C[L] > 0 else 1.0
        lvl = {"C": int(C[L]), "E": E, "ratio": C[L] / E if E else None, "p_excess": p,
               "interval_99": [int(poisson.ppf(0.005, E)), int(poisson.ppf(0.995, E))]}
        if L in DECIDE:
            lvl["decides"] = True
            lvl["flag"] = p < ALPHA; flagged |= lvl["flag"]
            byc = {c: {"C": 0, "E": e} for c, e in cats.items()}
            if len(pairs[L]) == 0 and C[L] > 0:
                byc = {"note": "too many repeats to list"}
            for a, pa, b, pb, v in pairs[L]:
                byc[category(a, b, meta)]["C"] += 1
            lvl["breakdown"] = byc
            lvl["examples"] = [{"a": meta[a], "pos_a": pa, "b": meta[b], "pos_b": pb} for a, pa, b, pb, v in pairs[L][:20]]
        out["levels"][L] = lvl
    out["verdict"] = "candidate: excess of repeats" if flagged else "H0 kept: no excess of repeats"
    out["seconds"] = round(time.time() - t0)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{tag}.json").write_text(json.dumps(out, indent=1, default=str))
    print(f"\n== {tag}: {out['streams']} streams, {out['bits']:,} bits, {out['seconds']} s")
    for L in LS:
        l = out["levels"][L]
        print(f"  L={L:2d}  C={l['C']:>10,}  E={l['E']:>14,.3f}  C/E={l['ratio']:.3f}  p={l['p_excess']:.3g}{'  *' if l.get('flag') else ''}")
    print("  " + out["verdict"], flush=True)
    return out


def require_seal():
    o = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in o.stdout + o.stderr:
        sys.exit("Refused: the repeats protocol is not anchored in a Bitcoin block yet.")


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "controls":
        kinds = sys.argv[2:] or ["urandom", "short_cycle", "seed_pool", "java_lcg", "mersenne"]
        for kind in kinds:
            g, meta, info = control_streams(kind)
            run(f"control_{kind}", g, meta, info)
    elif what in ("quantum", "raw"):
        require_seal()
        g, meta, info = quantum_streams(extract=(what == "quantum"))
        run("quantum_extracted" if what == "quantum" else "quantum_raw", g, meta, info)
    else:
        sys.exit(__doc__)
