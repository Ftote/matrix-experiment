# Searching for a glitch in quantum randomness

Author: Tote. December 2026.

If the universe were a simulation running on limited resources, its quantum dice might be computed by a formula, and a formula leaves traces. This experiment looks for such traces in the outcomes of real IBM Quantum processors (156 qubit Heron chips: ibm_kingston, ibm_fez), with every protocol written and timestamped in the Bitcoin blockchain (OpenTimestamps) **before** any data was collected. Results are published whatever they show.

## Result

**No anomaly.** Every test kept the null hypothesis: quantum outcomes are indistinguishable from true randomness once the hardware's own effects are accounted for.

| Study | Protocol | Data | Result |
|---|---|---|---|
| Main experiment: NIST SP 800-22, TestU01 Rabbit and Alphabit, compression, correlation map, with pseudorandom controls (RANDU, Mersenne Twister, os.urandom, biased random) | `PROTOCOL_v1.1.md` | Q1: ibm_kingston, 26 jobs x 100,000 shots. Q2: ibm_fez, 26 jobs | No anomaly. The failures seen are traced to the chip (crosstalk between neighbouring qubits, defective qubits) |
| Pattern memory predictor (n-gram AI) trained on one machine, tested on the other | `PROTOCOL_AI_v1.0.md` | Q1, Q2 | No anomaly. Rediscovered kingston's crosstalk on its own |
| Two machines at the same time | `PROTOCOL_FOLLOWUPS_v1.0.md` | 4 simultaneous pairs | No link between machines |
| Before the bit: raw analog readout signal (level 1 data) | `PROTOCOL_FOLLOWUPS_v1.0.md` | ibm_fez, 12 jobs | A candidate (59 qubits depart from a 0/1 mixture), then checked under `PROTOCOL_READOUT_v1.0.md` on ibm_kingston: explained by shared readout lines (33 qubits depart with usual references, 2 with references recorded in the same readout context) |
| Intention: the same request "a maximum of 1s" in a positive, neutral or negative tone | `PROTOCOL_INTENTION_v1.0.md` | ibm_fez, 12 triplets, 36 jobs | No effect: positive minus negative = -0.0035 percentage points, p = 0.83 |

**What this cannot show.** A null result does not prove we are not in a simulation: a good enough simulator would leave no trace. It shows that these tests, at this sensitivity, find nothing beyond the hardware.

## Reading order

1. `PROTOCOL_v1.1.md`: the question, hypotheses, tests and decision rules (v1.0 kept, with the reason for the change).
2. `JOURNAL.md`: everything done, day by day, including mistakes and deviations from the protocols, reported openly.
3. `LITERATURE.md`: prior work.
4. The follow-up protocols, in the order of the table above.

## Verifying the timestamps

Each sealed protocol comes with its SHA-256 (`.sha256`) and an OpenTimestamps proof (`.ots`) anchored in a Bitcoin block. To check one:

```
sha256sum PROTOCOL_v1.1.md
ots verify PROTOCOL_v1.1.md.ots
```

The repository stores files byte for byte (`.gitattributes`), so the hashes match after cloning on any system.

## Code and data

- `code/`: collection from IBM (`collect.py`, `followups/`, `intention/`), test chain and analyses, diagnostics. Python 3 with qiskit and qiskit-ibm-runtime. The NIST and TestU01 suites run in the Docker image built from `docker/`.
- Raw data (bits and analog signal from IBM, about 4 GB) and results are archived on Zenodo, given their size: [doi.org/10.5281/zenodo.24989823](https://doi.org/10.5281/zenodo.24989823). IBM API keys are never stored in the repository.

## License

Code: MIT (`LICENSE`). Protocols, journal, documentation and data: CC BY 4.0 (`LICENSE-docs`).
