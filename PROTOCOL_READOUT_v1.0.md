# Before the bit, check: is it the other qubits' readout?

**Experiment protocol, follow-up 3 check, version 1.0**
Author: Tote
Date: 7 December 2026

Status: validated by the author on 7 December 2026. Timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. Any change after that creates a new version.

---

## 1. Background

Follow-up 3 (protocol `PROTOCOL_FOLLOWUPS_v1.0.md`, ibm_fez, 7 December 2026) tested whether the raw readout signal of a quantum shot in the H state is a mixture of the signals of a 0 and of a 1. On 59 of 156 qubits it was not. The departures sit on the flanks of the clouds (H clouds slightly wider, or slightly closer together, than the reference clouds). Under section 4.6 of that protocol they are a **candidate**, to be tested again with a new protocol on another machine.

Diagnostics (descriptive, journal of 7 December 2026) point to one hardware mechanism, not proven: a qubit's readout signal shifts slightly with the states of the *other* qubits read at the same moment (several qubits share a readout line). The reference circuits Z (every qubit 0) and X (every qubit 1) record each qubit's clouds while all the other qubits are in the *same* state, whereas in H the others are random. 39 of the 59 departing qubits are among the 59 whose analog signal depends on the others' bits (Fisher p = 2e-8).

This protocol tests that mechanism directly.

## 2. Question and hypotheses

**Question.** Do the departures from the mixture disappear when each qubit's 0 and 1 reference clouds are recorded while the other qubits are in random states, as they are in H?

**H_readout.** Yes: the departures come from the readout of the other qubits. With random-background references, the number of departing qubits falls to the chance level.

**H_candidate.** No: departures remain with random-background references. Something in the H shots themselves differs from a mixture of 0 and 1 outcomes, beyond this mechanism. It stays a candidate for further work.

## 3. Collection

- Backend: **ibm_kingston** (a different machine from follow-up 3, as its section 4.6 requires). Account 3, free quota, 152 s left on 7 December 2026, 60 s safety margin rule as before (the script stops when less than 60 s are left). Expected: 3 jobs. No paid access.
- Every qubit i pinned to physical qubit i. Raw signal (`meas_type="kerneled"`), stored as complex64.
- IBM requires the same number of shots for every circuit of a job, and in one circuit the other qubits are always in the same state. So every reference uses one parametrized circuit, `rx(theta_i)` on each qubit i then measure, bound to many parameter sets of 100 shots each:
  - **Z**: every theta = 0, 200 parameter sets: 20,000 shots, every qubit 0.
  - **X**: every theta = pi, 200 parameter sets: 20,000 shots, every qubit 1.
  - **R (random background)**: 400 parameter sets, each a fresh random string: every qubit independently 0 or 1 with probability 1/2 (theta = 0 or pi). 40,000 shots. For each qubit, about 20,000 shots prepared 0 and 20,000 prepared 1, each time with the other qubits random. The random strings are drawn with a fixed seed (20261207 + job index) and saved.
  - **H**: the H circuit of follow-up 3, with one dummy parameter (rz(0) on qubit 0) so it can be repeated: 600 parameter sets, 60,000 shots.
- Total per job: 140,000 shots (as in follow-up 3, about 38 s billed).
- Z, X and R use the same compiled circuit (two native pulses per qubit whatever theta), so only the prepared states differ.

## 4. Analysis

Positions and off-axis distances are computed as in follow-up 3 (section 4.2): per job and per qubit, the 0 and 1 centers are the medians of the Z and X points; every point of every circuit is projected on that axis (0 at the 0 center, 1 at the 1 center). This only fixes the coordinates.

Two mixture tests per qubit, pooled over jobs, with exactly the code of follow-up 3 (`mixture_test`: 50 bins from -1 to 2 plus two overflow bins, w fitted, template noise included, level 0.01/156):

- **T_same (replication on kingston):** H against w × X + (1 - w) × Z (others in the same state as the qubit). Set of departing qubits: D_same.
- **T_random (the check):** H against w × R1 + (1 - w) × R0, where R0 and R1 are qubit j's shots of R in which j was prepared 0 and 1 (others random). Set of departing qubits: D_random.

## 5. Decision rules

First, the departures must exist on kingston:
- If |D_same| < 5: the effect does not show on kingston at this sample size. The check is **inconclusive**; reported as such.

Otherwise:
- **H_readout supported** if |D_random| <= max(2, 0.2 × |D_same|).
- **H_candidate kept** if |D_random| >= 0.5 × |D_same|.
- In between: **partly explained**; both sets are reported qubit by qubit.

The qubits of D_random are reported in every case, with their departure size, so a reader can judge what remains.

## 6. Explanations to rule out first

1. Template noise: included in the test (follow-up 3 implementation, checked on simulated data).
2. Drift during a job: R and H are interleaved at the level of parameter sets only as IBM schedules them; the order of the circuits in the job is Z, X, R, H as in follow-up 3, where drift within a job was measured and found negligible (0.2% to 0.3% of the 0-1 distance).
3. Preparation errors: R0 and R1 contain the qubit's own preparation errors exactly as Z and X do (same compiled circuit).

## 7. Transparency

Code, raw data (Zenodo, given its size), random strings, results and this protocol go into the repository of the experiment. Results are published whatever they show.
