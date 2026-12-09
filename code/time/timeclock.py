"""Randomness and time: is there a hidden clock (a periodicity) in the quantum shots?

  python timeclock.py selftest      # simulated chips only, no quantum data read
  python timeclock.py analyze       # Q1 (discovery) then Q2 (replication), after the protocol is anchored

Protocol: PROTOCOL_TIME_v1.0.md
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = DATA / "analysis" / "time"

N_SHOTS = 100_000
F_MIN = 0.5                 # Hz, lower edge of the tested band (slow calibration drift below)
WIN = 201                   # bins in the running median (about 7.7 Hz)
LEVEL = 0.01                # family wise, one sided, Bonferroni over the bins of the band
Z_REPLICATE = 3.0           # a Q1 peak replicates if Q2 reaches this at the same frequency (+-1 bin)
MAINS = 60.0                # Hz, US power grid
PULSE_TUBE = (0.8, 1.6)     # Hz, plausible range of a pulse tube cryocooler fundamental
TOL = 0.1                   # Hz, tolerance when matching a known frequency


def spectrum_of_job(bits):
    """Normalized periodogram summed over qubits. bits: (shots, qubits) of 0/1 in execution order."""
    x = bits.astype(np.float32)
    p = x.mean(0)
    var = p * (1 - p)
    keep = var > 0
    x = x[:, keep] - p[keep]
    P = np.abs(np.fft.rfft(x, axis=0)) ** 2 / (x.shape[0] * var[keep])
    return P.sum(1), int(keep.sum())


def dataset_spectrum(jobs):
    """jobs: iterable of (bits, seconds_per_shot). Returns mean spectrum, frequency grid (Hz), stream count."""
    S, K, dt = None, 0, None
    for bits, sps in jobs:
        s, k = spectrum_of_job(bits)
        S = s if S is None else S + s
        K += k
        dt = sps if dt is None else dt
        assert abs(sps - dt) / dt < 1e-6, "shot period differs within a dataset"
    S = S / K
    f = np.fft.rfftfreq(N_SHOTS, d=dt)
    return S, f, K


def zscores(S, f):
    band = (f >= F_MIN) & (np.arange(len(f)) < len(f) - 1)   # drop the Nyquist bin
    bg = median_filter(S, size=WIN, mode="nearest")
    r = S / bg - 1
    sigma = 1.4826 * np.median(np.abs(r[band]))
    z = np.full_like(S, np.nan)
    z[band] = r[band] / sigma
    return z, band, sigma


def known_cause(fr, fs, z=None, f=None):
    """Known hardware frequencies, with their aliases when sampled at fs (shots per second)."""
    causes = []
    for h in range(1, 200):
        a = (h * MAINS) % fs
        a = min(a, fs - a)
        if abs(fr - a) <= TOL:
            causes.append(f"mains {h}x60 Hz" + ("" if h * MAINS < fs / 2 else " (aliased)"))
            break
    if PULSE_TUBE[0] - TOL <= fr <= 3 * PULSE_TUBE[1] + TOL:
        causes.append("pulse tube band (fundamental to 3rd harmonic)")
    elif z is not None:              # a higher harmonic counts only if its fundamental also stands out
        for h in range(4, 60):
            f0 = fr / h
            if PULSE_TUBE[0] <= f0 <= PULSE_TUBE[1]:
                k0 = int(np.argmin(np.abs(f - f0)))
                if np.nanmax(z[max(k0 - 1, 0): k0 + 2]) > Z_REPLICATE:
                    causes.append(f"pulse tube harmonic {h} of {f0:.3f} Hz")
                    break
    for c in (2, 3, 4, 5, 6, 8, 10):          # a pattern repeating every c shots (sequencing)
        for m in range(1, c // 2 + 1):
            if abs(fr - m * fs / c) <= TOL:
                causes.append(f"every {c} shots")
    return causes


def flags(S, f, K):
    z, band, sigma = zscores(S, f)
    nb = int(band.sum())
    zstar = float(norm.isf(LEVEL / nb))
    idx = np.where(z > zstar)[0]
    return z, zstar, nb, sigma, idx


def per_qubit_share(jobs, k):
    """Excess power at bin k carried by each physical qubit (summed over jobs)."""
    share = None
    for bits, _ in jobs:
        x = bits.astype(np.float32)
        p = x.mean(0)
        var = np.where(p * (1 - p) > 0, p * (1 - p), np.inf)
        n = np.arange(x.shape[0])
        w = np.exp(-2j * np.pi * k * n / x.shape[0]).astype(np.complex64)
        P = np.abs(w @ (x - p)) ** 2 / (x.shape[0] * var)
        share = P if share is None else share + P
    return share


# ---------------------------------------------------------------- data

def real_jobs(ds):
    for d in sorted((DATA / ds).glob("*_*")):
        j = json.load(open(d / "job.json"))
        sps = j["metrics"]["circuits_execution_time_ns"] / j["shots"] / 1e9
        yield np.load(d / "bits.npy"), sps


def analyze():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    spec = {}
    for ds in ("Q1", "Q2"):
        S, f, K = dataset_spectrum(real_jobs(ds))
        z, zstar, nb, sigma, idx = flags(S, f, K)
        fs = f[-1] * 2
        spec[ds] = (S, f, z)
        np.save(OUT / f"{ds}_spectrum.npy", np.vstack([f, S, z]))
        report[ds] = {
            "streams": K, "bins_tested": nb, "z_threshold": zstar, "robust_sigma": sigma,
            "shots_per_second": fs,
            "flags": [{"bin": int(k), "hz": float(f[k]), "z": float(z[k]), "excess": float(S[k] - 1),
                       "known_cause": known_cause(float(f[k]), fs, z, f)} for k in idx],
        }
    # replication of Q1 flags on Q2, in time (same Hz) and in shots (same bin)
    S2, f2, z2 = spec["Q2"]
    for fl in report["Q1"]["flags"]:
        k_hz = int(np.argmin(np.abs(f2 - fl["hz"])))
        zt = np.nanmax(z2[max(k_hz - 1, 0): k_hz + 2])
        zs = np.nanmax(z2[max(fl["bin"] - 1, 0): fl["bin"] + 2])
        fl["Q2_z_same_hz"] = float(zt)
        fl["Q2_z_same_shot_frequency"] = float(zs)
        fl["replicated_in_time"] = bool(zt > Z_REPLICATE)
        fl["replicated_in_shots"] = bool(zs > Z_REPLICATE)
    # where: the share of the 5 strongest qubits, for each Q1 flag (up to 20)
    for fl in report["Q1"]["flags"][:20]:
        share = per_qubit_share(real_jobs("Q1"), fl["bin"])
        tot = np.sum(share - 26)          # excess over the expected 1 per job and qubit
        top = np.argsort(-share)[:5]
        fl["top_qubits"] = [int(q) for q in top]
        fl["top5_share_of_excess"] = float(np.sum(share[top] - 26) / tot) if tot > 0 else None
    cand = [fl for fl in report["Q1"]["flags"]
            if fl["replicated_in_time"] and not fl["known_cause"]
            and (fl.get("top5_share_of_excess") is None or fl["top5_share_of_excess"] < 0.5)]
    report["candidates"] = cand
    report["verdict"] = "H0 kept: no unexplained clock" if not cand else "candidate: unexplained periodicity, replicated"
    json.dump(report, open(OUT / "result.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


# ---------------------------------------------------------------- self test

def sim_jobs(rng, jobs=26, qubits=156, sps=261.189e-6, eps=0.0, f0=None, frac=1.0, drift=0.0, mains=0.0):
    t = np.arange(N_SHOTS) * sps
    for _ in range(jobs):
        p = rng.normal(0.5, 0.01, qubits).clip(0.4, 0.6)
        prob = np.broadcast_to(p, (N_SHOTS, qubits)).copy()
        if drift:      # shared slow random walk (calibration drift), plus per qubit 1/f like walks
            w = np.cumsum(rng.normal(0, 1, N_SHOTS)); w = drift * w / np.abs(w).max()
            prob += w[:, None]
        if mains:
            prob += mains * np.sin(2 * np.pi * MAINS * t + rng.uniform(0, 6.3))[:, None]
        if eps:
            m = rng.random(qubits) < frac
            prob[:, m] += eps * np.sin(2 * np.pi * f0 * t + rng.uniform(0, 6.3))[:, None]
        yield (rng.random((N_SHOTS, qubits)) < prob).astype(np.uint8), sps


def selftest():
    rng = np.random.default_rng(20261209)
    out = {}
    print("null (plus shared drift and a 60 Hz line), 10 simulated datasets")
    fp, mains_seen = 0, 0
    for i in range(10):
        S, f, K = dataset_spectrum(sim_jobs(rng, drift=0.01, mains=0.003))
        z, zstar, nb, sigma, idx = flags(S, f, K)
        fs = f[-1] * 2
        unexplained = [k for k in idx if not known_cause(float(f[k]), fs, z, f)]
        fp += bool(unexplained)
        mains_seen += any(abs(f[k] - MAINS) <= TOL for k in idx)
        print(f"  {i}: flags {len(idx)}, unexplained {len(unexplained)}, zstar {zstar:.2f}, sigma {sigma:.4f}")
    out["null"] = {"datasets_with_unexplained_flag": fp, "of": 10, "mains_line_found": mains_seen}
    print("reach: a sine modulation of the probability of 1, random frequency in the band")
    for eps, frac in ((0.002, 1.0), (0.001, 1.0), (0.0007, 1.0), (0.002, 0.1)):
        hit = 0
        for i in range(10):
            f0 = float(rng.uniform(2, 1900))
            S, f, K = dataset_spectrum(sim_jobs(rng, eps=eps, f0=f0, frac=frac, drift=0.01))
            z, zstar, nb, sigma, idx = flags(S, f, K)
            hit += any(abs(f[k] - f0) <= 2 * f[1] for k in idx)
        out[f"eps={eps},frac={frac}"] = f"{hit}/10"
        print(f"  eps {eps} on {int(frac*100)}% of qubits: {hit}/10")
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT / "selftest.json", "w"), indent=1)


if __name__ == "__main__":
    {"selftest": selftest, "analyze": analyze}[sys.argv[1]]()
