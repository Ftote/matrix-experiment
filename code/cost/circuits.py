"""Cost test circuits: same physical pulses, different cost for a classical simulator.

Layer k on n qubits in a line: on every qubit sx, rz(theta), sx; then cz on pairs (0,1),(2,3)... for even k,
(1,2),(3,4)... for odd k. d layers, then the exact inverse (sx^-1 = rz(pi) sx rz(pi)), then measure.
Ideal outcome: all zeros, for every type.

  A (classical): theta in {0, pi}: qubits stay in 0/1 states, no entanglement (trivial to simulate).
  C (Clifford):  theta in {pi/2, 3pi/2}: entangled stabilizer states (cheap for a stabilizer simulator).
  B (generic):   theta in {pi/4, 3pi/4, 5pi/4, 7pi/4}: entangled, non Clifford (costly to simulate).

rz is a virtual gate on IBM hardware (a frame change, no pulse): the three types differ only in rz angles.
"""
import numpy as np
from qiskit import QuantumCircuit

ANGLES = {"A": [0.0, np.pi], "C": [np.pi / 2, 3 * np.pi / 2], "B": [np.pi / 4, 3 * np.pi / 4, 5 * np.pi / 4, 7 * np.pi / 4]}


def draw_thetas(kind, n, d, rng):
    """Random angle index per (layer, qubit); the same index grid is reused across types (paired instances)."""
    return rng.integers(0, 4, size=(d, n))


def build(kind, idx, line, n_device):
    """idx: (d, n) integers; kind picks the angle set (index taken modulo its size). line: physical qubits in order."""
    d, n = idx.shape
    ang = ANGLES[kind]
    th = np.array([[ang[i % len(ang)] for i in row] for row in idx])
    qc = QuantumCircuit(n_device, n)
    def layer(k, inverse):
        if not inverse:
            for j, q in enumerate(line):
                qc.sx(q); qc.rz(th[k, j], q); qc.sx(q)
        for j in range(k % 2, n - 1, 2):
            qc.cz(line[j], line[j + 1])
        if inverse:
            for j, q in enumerate(line):  # (sx rz sx)^-1 = sx^-1 rz(-t) sx^-1, sx^-1 = rz(pi) sx rz(pi)
                qc.rz(np.pi, q); qc.sx(q); qc.rz(np.pi, q)
                qc.rz(-th[k, j], q)
                qc.rz(np.pi, q); qc.sx(q); qc.rz(np.pi, q)
    for k in range(d):
        layer(k, False)
    qc.barrier(line)
    for k in reversed(range(d)):
        layer(k, True)
    qc.barrier(line)
    for j, q in enumerate(line):
        qc.measure(q, j)
    return qc


def physical_signature(tc):
    """The pulse-level content of a transpiled circuit: every non rz instruction with its qubits, in order."""
    return [(i.operation.name, tuple(tc.find_bit(q).index for q in i.qubits)) for i in tc.data if i.operation.name != "rz"]
