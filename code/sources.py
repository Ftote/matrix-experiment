"""Control sources (protocol section 3.2).

Each control imitates a simulator that decides every quantum measurement
with a formula: for each shot and each qubit, the generator produces one
number and the outcome is its most significant bit (the equivalent of
"u < 0.5" for a uniform number u). C3 uses the operating system's secure
randomness directly.

Every source yields jobs shaped like the real data: a uint8 matrix of
shape (shots, qubits) holding 0 or 1.
"""

import os

import numpy as np

RANDU_MULT = 65539
RANDU_MOD = 2**31
RANDU_SEED = 1  # the classic RANDU seed (must be odd)
MT_SEED = 20261204  # fixed, recorded for reproducibility


class Randu:
    """C1: RANDU, x(n+1) = 65539 * x(n) mod 2^31. Known to be broken."""

    name = "C1_randu"
    _block = 1 << 20

    def __init__(self, seed=RANDU_SEED):
        self.x = seed
        powers = np.empty(self._block, dtype=np.uint64)
        p = 1
        for k in range(self._block):
            p = (p * RANDU_MULT) % RANDU_MOD
            powers[k] = p
        self.powers = powers  # a^1 .. a^B mod 2^31

    def _outputs(self, n):
        out = np.empty(n, dtype=np.uint64)
        done = 0
        while done < n:
            m = min(self._block, n - done)
            # x(k) = a^k * x0 mod 2^31; both factors < 2^31 so the product fits in 64 bits
            block = (self.powers[:m] * np.uint64(self.x)) % np.uint64(RANDU_MOD)
            out[done:done + m] = block
            self.x = int(block[-1])
            done += m
        return out

    def job(self, shots, qubits):
        x = self._outputs(shots * qubits)
        return (x >> np.uint64(30)).astype(np.uint8).reshape(shots, qubits)


class MersenneTwister:
    """C2: MT19937, the default generator of many programs (numpy's implementation)."""

    name = "C2_mersenne_twister"

    def __init__(self, seed=MT_SEED):
        self.bg = np.random.MT19937(seed)

    def job(self, shots, qubits):
        x = self.bg.random_raw(shots * qubits)  # 32-bit outputs
        return (x >> np.uint64(31)).astype(np.uint8).reshape(shots, qubits)


class OsRandom:
    """C3: operating system secure randomness (os.urandom)."""

    name = "C3_os_urandom"

    def job(self, shots, qubits):
        n = shots * qubits
        raw = np.frombuffer(os.urandom((n + 7) // 8), dtype=np.uint8)
        return np.unpackbits(raw)[:n].reshape(shots, qubits)


class BiasedOsRandom:
    """C4: secure randomness with the hardware's bias added (protocol v1.1).

    Each bit is 1 with probability p[qubit]: a secure 32-bit number u is drawn
    and the outcome is u < p * 2^32. For the validation of the test chain p is
    spread evenly from 0.485 to 0.495 across the qubits; for the analysis of real
    data, p is the fraction of 1s measured on each qubit of that dataset.
    """

    name = "C4_biased_os_urandom"

    def __init__(self, ones_fraction=None):
        self.p = ones_fraction  # None: validation spread, fixed on the first job

    def job(self, shots, qubits):
        if self.p is None:
            self.p = np.linspace(0.485, 0.495, qubits)
        p = np.broadcast_to(np.asarray(self.p, dtype=np.float64), (qubits,))
        limit = np.floor(p * 2.0**32).astype(np.uint64)
        u = np.frombuffer(os.urandom(4 * shots * qubits), dtype=np.uint32).astype(np.uint64)
        return (u.reshape(shots, qubits) < limit).astype(np.uint8)


CONTROLS = {"C1": Randu, "C2": MersenneTwister, "C3": OsRandom, "C4": BiasedOsRandom}
