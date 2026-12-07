"""Bit processing (protocol section 5).

Von Neumann extraction, applied per qubit within each job:
shots are taken in consecutive pairs (2k, 2k+1); for each qubit,
01 gives 0, 10 gives 1, 00 and 11 give nothing.

Output order (section 5.3): job by job, then pair of shots by pair of
shots, then qubit by qubit. An odd last shot in a job is dropped.
"""

import numpy as np


def von_neumann(job):
    """job: uint8 matrix (shots, qubits). Returns the extracted bits in protocol order."""
    shots = job.shape[0] - (job.shape[0] % 2)
    first = job[0:shots:2]
    second = job[1:shots:2]
    keep = first != second
    return first[keep]  # row-major: pair by pair, qubit by qubit


def raw_stream(job):
    """Raw bits in protocol order: shot by shot, qubit by qubit."""
    return job.reshape(-1)


class BitWriter:
    """Writes a bit stream to a file, packed 8 bits per byte, most significant bit first."""

    def __init__(self, path, target_bits):
        assert target_bits % 8 == 0
        self.f = open(path, "wb")
        self.target = target_bits
        self.written = 0
        self.pending = np.empty(0, dtype=np.uint8)

    @property
    def full(self):
        return self.written >= self.target

    def add(self, bits):
        room = self.target - self.written - len(self.pending)
        if room <= 0:
            return
        bits = np.concatenate([self.pending, bits[:room]])
        whole = len(bits) - (len(bits) % 8)
        self.f.write(np.packbits(bits[:whole]).tobytes())
        self.written += whole
        self.pending = bits[whole:]

    def close(self):
        self.f.close()
        return self.written
