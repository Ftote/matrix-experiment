"""Analysis for PROTOCOL_FOLLOWUPS_v1.0.md.

usage:
  python analyze_followups.py F2        follow-up 2, sections 3.3 and 3.4
  python analyze_followups.py F3        follow-up 3, sections 4.2 to 4.5
  python analyze_followups.py selftest  checks both analyses on simulated data (no real data read)

Implementation notes (choices the protocol leaves to the code, fixed before any data):
- F2: correlations use each qubit's own mean over the job; z = r * sqrt(n).
  S2 = sum of z^2 over the 24,336 entries, compared with a chi-square with 24,336
  degrees of freedom (no link: each z^2 is chi-square with 1 degree of freedom).
- F3 3a: the Z and X histograms are themselves estimates (20,000 shots per job), so
  the chi-square variance of each bin adds their sampling noise to the Poisson noise
  of the H count; bins with an expected count below 5 are merged with their
  neighbour. Without this, a perfect mixture would fail just from template noise.
- F3 3b: a flag (H leakage rate outside the Z-X range) also gets a binomial p value
  from a Fisher exact test against the nearest of Z and X, and is called significant below 0.01/156. The flag is
  what the protocol asks for; the p value says whether it is more than chance.
- F3 3c: residuals are centered per qubit, per job and per cloud (0 or 1), so that a
  correlation of the bits alone cannot create a correlation of the residuals.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "analysis" / "followups"
ALPHA = 0.01


# ---------------------------------------------------------------- follow-up 2

def cross_map(a, b):
    """a, b: (shots, qubits) 0/1. Returns the z map (qa, qb) at lag 0."""
    n = min(len(a), len(b))
    a = a[:n].astype(np.float64); b = b[:n].astype(np.float64)
    a -= a.mean(0); b -= b.mean(0)
    sa = np.sqrt((a * a).mean(0)); sb = np.sqrt((b * b).mean(0))
    r = (a.T @ b) / n / np.outer(sa, sb)
    return r * math.sqrt(n), n


def f2_stats(z):
    m = z.size
    thr = stats.norm.isf(ALPHA / m / 2)
    s1 = int((np.abs(z) > thr).sum())
    s2 = float((z * z).sum())
    p2 = float(stats.chi2.sf(s2, m))
    i, j = np.unravel_index(np.argmax(np.abs(z)), z.shape)
    return {"S1": s1, "S2": s2, "S2_p": p2, "S2_significant": p2 < ALPHA,
            "linked": s1 > 0 or p2 < ALPHA, "strongest": [int(i), int(j), float(z[i, j])]}


def analyze_f2(pairs):
    """pairs: list of (kingston_bits, fez_bits)."""
    res = {"simultaneous": [], "mismatched": []}
    for k, (a, b) in enumerate(pairs):
        z, n = cross_map(a, b)
        res["simultaneous"].append({"pair": k, "shots": n, **f2_stats(z)})
    for i, (a, _) in enumerate(pairs):
        for j, (_, b) in enumerate(pairs):
            if i != j:
                z, n = cross_map(a, b)
                res["mismatched"].append({"kingston_pair": i, "fez_pair": j, **f2_stats(z)})
    ns = sum(r["linked"] for r in res["simultaneous"])
    nm = sum(r["linked"] for r in res["mismatched"])
    res["decision"] = {"simultaneous_linked": ns, "mismatched_linked": nm,
                       "rules_1_and_2_met": ns >= 3 and nm <= 1}
    return res


# ---------------------------------------------------------------- follow-up 3

EDGES = np.concatenate([[-np.inf], np.linspace(-1, 2, 51), [np.inf]])  # 50 bins + 2 overflow


def geometry(Z, X):
    """Per qubit: 0 and 1 centers (medians of Z and X), and the spread of the Z cloud."""
    c0 = np.median(Z.real, 0) + 1j * np.median(Z.imag, 0)
    c1 = np.median(X.real, 0) + 1j * np.median(X.imag, 0)
    sigma = np.sqrt(np.mean(np.abs(Z - c0) ** 2, 0) / 2)  # per-axis spread
    return c0, c1, sigma


def project(P, c0, c1, sigma):
    """Position (0 at the 0 center, 1 at the 1 center) and off-axis distance in units of sigma."""
    d = c1 - c0
    u = (P - c0) / d
    pos = u.real
    off = np.abs(u.imag) * np.abs(d) / sigma
    return pos, off


def mixture_test(hz, hx, hh):
    """Chi-square of H histogram against w*X + (1-w)*Z, with template noise. Returns dict."""
    nz, nx, nh = hz.sum(), hx.sum(), hh.sum()
    fz = (hz + 0.5) / (nz + 0.5 * len(hz)); fx = (hx + 0.5) / (nx + 0.5 * len(hx))

    def nll(w):
        return -float((hh * np.log(w * fx + (1 - w) * fz)).sum())

    w = minimize_scalar(nll, bounds=(0, 1), method="bounded").x
    e = nh * (w * fx + (1 - w) * fz)
    var = e + nh ** 2 * (w ** 2 * fx * (1 - fx) / nx + (1 - w) ** 2 * fz * (1 - fz) / nz)
    # merge bins with expected < 5 into their neighbour, left to right
    groups, cur = [], []
    for b in range(len(e)):
        cur.append(b)
        if e[cur].sum() >= 5:
            groups.append(cur); cur = []
    if cur:
        if groups:
            groups[-1] += cur
        else:
            groups.append(cur)
    O = np.array([hh[g].sum() for g in groups]); E = np.array([e[g].sum() for g in groups])
    V = np.array([var[g].sum() for g in groups])
    chi2 = float(((O - E) ** 2 / V).sum())
    dof = max(len(groups) - 2, 1)
    p = float(stats.chi2.sf(chi2, dof))
    mid = (EDGES[:-1] >= 0.3) & (EDGES[1:] <= 0.7)
    excess = float(hh[mid].sum() / nh - (w * fx + (1 - w) * fz)[mid].sum())
    return {"w": float(w), "chi2": chi2, "dof": dof, "p": p, "middle_excess": excess}


def analyze_f3(jobs, neighbours=None):
    """jobs: list of dicts {"Z": (nZ, q), "X": (nX, q), "H": (nH, q)} complex arrays."""
    jobs = iter(jobs)
    first = next(jobs)
    q = first["H"].shape[1]
    import itertools
    jobs = itertools.chain([first], jobs)
    acc = {"R": [np.zeros(q), np.zeros((q, q))], "B": [np.zeros(q), np.zeros((q, q))], "n": 0}
    hist = {c: np.zeros((q, len(EDGES) - 1)) for c in "ZXH"}
    leak = {c: np.zeros(q) for c in "ZXH"}; count = {c: 0 for c in "ZXH"}
    resid_all, bits_all, lag = [], [], {"xy": np.zeros(q), "xx": np.zeros(q), "yy": np.zeros(q), "n": 0}
    for job in jobs:
        c0, c1, sigma = geometry(job["Z"], job["X"])
        for c in "ZXH":
            pos, off = project(job[c], c0, c1, sigma)
            for j in range(q):
                hist[c][j] += np.histogram(pos[:, j], EDGES)[0]
            leak[c] += (off > 5).sum(0); count[c] += len(pos)
            if c == "H":
                bit = (pos > 0.5).astype(np.int8)
                res = pos - bit
                for v in (0, 1):  # center per qubit, per job, per cloud
                    m = bit == v
                    mean = np.where(m.sum(0) > 0, (res * m).sum(0) / np.maximum(m.sum(0), 1), 0)
                    res = np.where(m, res - mean, res)
                for key, M in (("R", res), ("B", bit.astype(np.float64))):
                    acc[key][0] += M.sum(0); acc[key][1] += M.T @ M
                acc["n"] += len(res)
                a, b = res[:-1], res[1:]
                lag["xy"] += (a * b).sum(0); lag["xx"] += (a * a).sum(0); lag["yy"] += (b * b).sum(0); lag["n"] += len(a)
    out = {"3a": [], "3b": [], "3c": {}}
    for j in range(q):
        out["3a"].append({"qubit": j, **mixture_test(hist["Z"][j], hist["X"][j], hist["H"][j])})
    thr_a = ALPHA / q
    out["3a_summary"] = {"threshold": thr_a, "qubits_departing": [r["qubit"] for r in out["3a"] if r["p"] < thr_a]}
    for j in range(q):
        rz, rx, rh = (leak[c][j] / count[c] for c in "ZXH")
        lo, hi = min(rz, rx), max(rz, rx)
        flag = not (lo <= rh <= hi)
        # compare H with the nearest of Z and X, both counts being finite samples (Fisher exact test)
        c_near = ("Z" if rz == (lo if rh < lo else hi) else "X")
        kh, mh, kc, mc = int(leak["H"][j]), count["H"], int(leak[c_near][j]), count[c_near]
        p_flag = float(stats.fisher_exact([[kh, mh - kh], [kc, mc - kc]])[1]) if flag else 1.0
        out["3b"].append({"qubit": j, "Z": rz, "X": rx, "H": rh, "flag": flag, "flag_p": p_flag,
                          "flag_significant": flag and p_flag < ALPHA / q})
    n = acc["n"]
    ntests = q * (q - 1) // 2 + q
    thr = stats.norm.isf(ALPHA / ntests / 2)
    def zmap(key):
        s1, s2 = acc[key]; mu = s1 / n; cov = s2 / n - np.outer(mu, mu); sd = np.sqrt(np.diag(cov))
        return cov / np.outer(sd, sd) * math.sqrt(n)
    zr, zb = zmap("R"), zmap("B")
    iu = np.triu_indices(q, 1)
    links = []
    for k in np.flatnonzero(np.abs(zr[iu]) > thr):
        i, j = int(iu[0][k]), int(iu[1][k])
        links.append({"qubits": [i, j], "z_residual": float(zr[i, j]), "z_bits": float(zb[i, j]),
                      "bits_significant": bool(abs(zb[i, j]) > thr),
                      "neighbours": bool(neighbours and (i, j) in neighbours)})
    zl = lag["xy"] / np.sqrt(lag["xx"] * lag["yy"]) * math.sqrt(lag["n"])
    out["3c"] = {"tests": ntests, "z_threshold": float(thr), "pair_links": sorted(links, key=lambda d: -abs(d["z_residual"])),
                 "lag1_qubits": [{"qubit": int(j), "z": float(zl[j])} for j in np.flatnonzero(np.abs(zl) > thr)]}
    return out


# ---------------------------------------------------------------- data and self-test

def load_f2():
    pairs = []
    for p in sorted((ROOT / "data" / "F2").glob("pair_*")):
        pairs.append((np.load(p / "ibm_kingston" / "bits.npy"), np.load(p / "ibm_fez" / "bits.npy")))
    return pairs


def load_f3():
    for f in sorted((ROOT / "data" / "F3").iterdir()):
        if f.is_dir():
            yield {c: np.load(f / f"{c}.npy") for c in "ZXH"}


def chip_edges(cal_file):
    cal = json.loads(Path(cal_file).read_text())
    return {tuple(sorted(g["qubits"])) for g in cal.get("gates", []) if len(g.get("qubits", [])) == 2}


def selftest():
    rng = np.random.default_rng(0)
    q, n = 20, 100_000
    # F2: independent pairs must not link; a planted link must
    pairs = [((rng.random((n, q)) < .5).astype(np.uint8), (rng.random((n, q)) < .5).astype(np.uint8)) for _ in range(4)]
    print("F2 independent:", analyze_f2(pairs)["decision"])
    linked = []
    for a, b in pairs:
        b = b.copy(); m = rng.random(n) < 0.03; b[m, 5] = a[m, 7]; linked.append((a, b))
    print("F2 planted link (r=0.03, qubits 7 -> 5):", analyze_f2(linked)["decision"])

    # F3: H as a true mixture must pass; H with extra middle shots must fail on that qubit
    def cloud(center, m):
        return center + (rng.normal(0, .15, (m, q)) + 1j * rng.normal(0, .15, (m, q)))
    jobs, bad = [], []
    for _ in range(3):
        c0, c1 = 0 + 0j, 1 + 0.2j
        Z, X = cloud(c0, 20_000), cloud(c1, 20_000)
        relax = rng.random((20_000, q)) < 0.02; X = np.where(relax, cloud(c0, 20_000), X)  # relaxation in X
        hb = rng.random((100_000, q)) < 0.5
        H = np.where(hb, np.where(rng.random((100_000, q)) < 0.02, cloud(c0, 100_000), cloud(c1, 100_000)), cloud(c0, 100_000))
        jobs.append({"Z": Z, "X": X, "H": H})
        H2 = H.copy(); m = rng.random(100_000) < 0.01; H2[m, 3] = cloud((c0 + c1) / 2, 100_000)[m, 3]
        H2[:, 8] += 0.02 * rng.normal(size=100_000)[:, None].ravel() if False else 0
        common = rng.normal(0, .05, 100_000)  # shared readout noise on qubits 10 and 11
        H2[:, 10] += common; H2[:, 11] += common
        bad.append({"Z": Z, "X": X, "H": H2})
    r = analyze_f3(jobs)
    print("F3 true mixture: departing qubits", r["3a_summary"]["qubits_departing"],
          "| leakage flags", [d["qubit"] for d in r["3b"] if d["flag"]][:5], "significant", [d["qubit"] for d in r["3b"] if d["flag_significant"]], "| residual links", len(r["3c"]["pair_links"]))
    r = analyze_f3(bad)
    print("F3 planted (1% middle shots on qubit 3, shared noise on 10-11): departing", r["3a_summary"]["qubits_departing"],
          "| residual links", [(d["qubits"], round(d["z_residual"], 1), d["bits_significant"]) for d in r["3c"]["pair_links"][:3]])


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "selftest":
        selftest(); sys.exit()
    OUT.mkdir(parents=True, exist_ok=True)
    if what == "F2":
        res = analyze_f2(load_f2())
        print(json.dumps(res["decision"]), "\nsimultaneous:", [(r["pair"], r["S1"], round(r["S2_p"], 4)) for r in res["simultaneous"]])
    else:
        first = sorted((ROOT / "data" / "F3").iterdir())[0]
        res = analyze_f3(load_f3(), chip_edges(first / "calibration.json"))
        print("3a departing qubits:", res["3a_summary"]["qubits_departing"])
        print("3b leakage flags:", [d["qubit"] for d in res["3b"] if d["flag"]],
              "significant:", [d["qubit"] for d in res["3b"] if d["flag_significant"]])
        print("3c residual links:", len(res["3c"]["pair_links"]), "lag-1:", res["3c"]["lag1_qubits"])
    (OUT / f"{what}.json").write_text(json.dumps(res, indent=1, default=str))
