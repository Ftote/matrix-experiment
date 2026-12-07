"""Data for the AI follow-up (PROTOCOL_AI_v1.0.md, section 3).

Datasets are lists of job matrices (shots, 156) of 0/1, loaded with mmap so they
never sit in memory all at once.

  Q1, Q2      the real data of the main experiment (data/Q1, data/Q2). Refused
              until PROTOCOL_AI_v1.0.md.ots exists (the protocol is sealed).
  C1a, C1b    RANDU, seeds 1 and 3
  C2a, C2b    Mersenne Twister, seeds 20261204 and 20261207
  C3a, C3b    os.urandom, two independent draws
  C4_Q1, C4_Q2  os.urandom with the per-qubit bias measured on Q1 / Q2
              (only the bias summary of v1.1 is read, not the quantum bits)

Controls are generated once into data/ai/controls/<name>/ with the same shape as
Q1 and Q2: 26 jobs of 100,000 shots x 156 qubits.

Streams (challenge A) follow protocol v1.1 section 5.4: raw = job by job, shot by
shot, qubit by qubit, first 100M bits; extracted = von Neumann per qubit within
each job, first 100M bits.
"""

import json
import sys
from pathlib import Path

import numpy as np

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
from extract import von_neumann  # noqa: E402
from sources import BiasedOsRandom, MersenneTwister, OsRandom, Randu  # noqa: E402

ROOT = CODE.parent
CTRL = ROOT / "data" / "ai" / "controls"
JOBS, SHOTS, QUBITS = 26, 100_000, 156
STREAM_BITS = 100_000_000


PLANTED_PAIRS = [(10, 11), (50, 90), (120, 121)]  # with probability EPS, the second qubit copies the first
PLANTED_LAG1 = 70                                 # with probability EPS_LAG, qubit 70 repeats its previous shot
EPS, EPS_LAG = 0.005, 0.003


class Planted:
    """C5: biased secure randomness (bias of Q1) with known, hardware-like structure planted in it:
    three correlated pairs (r about 0.005, the strength of ibm_fez's 32-33 pair; one pair far apart
    on the chip like 44-77) and one qubit with shot-to-shot memory. Positive control of challenge B."""

    def __init__(self):
        self.base = BiasedOsRandom(_bias("Q1"))
        self.rng = np.random.default_rng(int.from_bytes(__import__("os").urandom(8), "little"))

    def job(self, shots, qubits):
        x = self.base.job(shots, qubits)
        for i, j in PLANTED_PAIRS:
            m = self.rng.random(shots) < EPS
            x[m, j] = x[m, i]
        m = np.flatnonzero(self.rng.random(shots) < EPS_LAG)
        m = m[m > 0]
        for t in m:  # sequential so that a repeat can follow a repeat
            x[t, PLANTED_LAG1] = x[t - 1, PLANTED_LAG1]
        return x


def _bias(ds):
    return np.array(json.loads((ROOT / "data" / "analysis" / ds / "ones_fraction_per_qubit.json").read_text()))


GENERATORS = {
    "C1a": lambda: Randu(1), "C1b": lambda: Randu(3),
    "C2a": lambda: MersenneTwister(20261204), "C2b": lambda: MersenneTwister(20261207),
    "C3a": OsRandom, "C3b": OsRandom,
    "C4_Q1": lambda: BiasedOsRandom(_bias("Q1")), "C4_Q2": lambda: BiasedOsRandom(_bias("Q2")),
    "C5a": Planted, "C5b": Planted,
}


def generate(name):
    out = CTRL / name
    if out.exists() and len(list(out.glob("*.npy"))) == JOBS:
        return
    out.mkdir(parents=True, exist_ok=True)
    src = GENERATORS[name]()
    for j in range(JOBS):
        np.save(out / f"{j:04d}.npy", src.job(SHOTS, QUBITS))


def jobs(name):
    """List of (shots, 156) uint8 arrays, memory-mapped."""
    if name in ("Q1", "Q2"):
        if not (ROOT / "PROTOCOL_AI_v1.0.md.ots").exists():
            sys.exit("Refused: the AI protocol is not sealed yet, quantum data stays closed.")
        folders = sorted(p for p in (ROOT / "data" / name).iterdir() if p.is_dir())
        files = [f / "bits.npy" for f in folders]
    else:
        generate(name)
        files = sorted((CTRL / name).glob("*.npy"))
    assert len(files) == JOBS, (name, len(files))
    return [np.load(f, mmap_mode="r") for f in files]


def stream(name, kind):
    """Challenge A stream: uint8 array of exactly 100M bits (0/1)."""
    cache = ROOT / "data" / "ai" / "streams" / f"{name}_{kind}.npy"
    if cache.exists():
        return np.load(cache, mmap_mode="r")
    cache.parent.mkdir(parents=True, exist_ok=True)
    out = np.empty(STREAM_BITS, dtype=np.uint8)
    n = 0
    for job in jobs(name):
        part = np.asarray(job).reshape(-1) if kind == "raw" else von_neumann(np.asarray(job))
        take = min(len(part), STREAM_BITS - n)
        out[n:n + take] = part[:take]
        n += take
        if n == STREAM_BITS:
            break
    assert n == STREAM_BITS, (name, kind, n)
    np.save(cache, out)
    return np.load(cache, mmap_mode="r")
