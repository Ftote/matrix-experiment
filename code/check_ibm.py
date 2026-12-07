"""Checks the IBM Quantum connection without running anything on a quantum computer.

usage: python check_ibm.py

Reads secret/ibm-api-key.txt and secret/ibm-instance-crn.txt (never printed),
connects, and lists the backends this instance can use, with their qubit count,
status and queue length, plus the remaining usage if IBM reports it.
"""

import sys
from pathlib import Path

from qiskit_ibm_runtime import QiskitRuntimeService

ROOT = Path(__file__).resolve().parent.parent
SECRET = ROOT / "secret"


def read_secret(name):
    path = SECRET / name
    if not path.exists():
        sys.exit(f"Missing file: {path}")
    value = path.read_text(encoding="utf-8-sig").strip()
    if not value:
        sys.exit(f"Empty file: {path}")
    return value


def main():
    token = read_secret("ibm-api-key.txt")
    crn = None
    if (SECRET / "ibm-instance-crn.txt").exists():
        crn = read_secret("ibm-instance-crn.txt")
        if not crn.startswith("crn:"):
            sys.exit("ibm-instance-crn.txt does not look like a CRN (it should start with 'crn:').")
    service = QiskitRuntimeService(channel="ibm_quantum_platform", token=token, instance=crn)
    print("Connected.")
    try:
        for inst in service.instances():
            print("Instance:", inst.get("name"), "| plan:", inst.get("plan"), "| crn:", inst.get("crn"))
    except Exception as e:
        print("Instances not listed:", type(e).__name__)
    try:
        usage = service.usage()
        print("Usage:", {k: v for k, v in usage.items() if "usage" in k or "period" in k})
    except Exception as e:  # not every plan exposes it
        print("Usage not available:", type(e).__name__)
    for b in service.backends(simulator=False):
        s = b.status()
        print(f"- {b.name}: {b.num_qubits} qubits, operational={s.operational}, "
              f"queue={s.pending_jobs}, {s.status_msg}")


if __name__ == "__main__":
    main()
