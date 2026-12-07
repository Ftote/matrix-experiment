# Two machines at once, and before the bit

**Experiment protocol, follow-ups 2 and 3, version 1.0**
Author: Tote
Date: 7 December 2026

Status: validated by the author on 7 December 2026. Timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. Any change after that creates a new version.

---

## 1. Background

The main experiment (protocol v1.1) found no anomaly in the bits of two IBM quantum machines. These two follow-ups look where v1.1 could not:

- **Follow-up 2, two machines at once.** v1.1 tested each machine alone. If every random outcome in the world came from one shared generator (one "seed of the universe"), two machines measured at the same moment could share a trace that neither shows alone.
- **Follow-up 3, before the bit.** v1.1 only saw 0s and 1s. Each shot is first an analog signal: a point on a plane (in-phase and quadrature components of the readout signal), which software turns into a 0 or a 1. The rounding can hide things: shots that fall between the two answers, shots that leak into a third state, structure in the analog values.

What these follow-ups cannot do is the same as in v1.1: finding nothing does not show the world is not simulated, and finding something is far more likely to come from the hardware.

## 2. Budget and order

Free IBM Quantum quota left on 7 December 2026: account 3, 264 s; account 4, 598 s. Every account keeps a 60 s safety margin. No paid access.

1. Follow-up 2: 4 pairs of jobs (8 jobs of 100,000 shots, about 28 s each), ibm_kingston on account 3 and ibm_fez on account 4.
2. Follow-up 3: all the quota left on account 4 after follow-up 2, ibm_fez, jobs as described in section 4.1, as many as the quota allows (expected: about 10).

The amounts are fixed now; the stopping point is the quota, not anything seen in the data.

## 3. Follow-up 2: two machines at once

### 3.1 Collection

- Circuit identical to v1.1: H on all 156 qubits, measure, qubit i pinned to physical qubit i, 100,000 shots, standard 0/1 output.
- A **pair** = one job on ibm_kingston (account 3) and one on ibm_fez (account 4), submitted at the same moment by the same script. Submission and IBM's reported start and end times are recorded for both.
- 4 pairs, collected one after the other.

### 3.2 Alignment

Shot k of one machine is paired with shot k of the other. IBM does not guarantee the two jobs start at the same instant: the start times are recorded and the gap is reported, but no realignment is made (any realignment chosen after looking would be a free parameter).

### 3.3 Test

For one pair of jobs, the cross-correlation between every qubit i of ibm_kingston and every qubit j of ibm_fez over the 100,000 shots, at shot lag 0: a 156 × 156 map of correlations (each qubit's own bias removed). Two statistics:

- **S1, strongest link:** the number of the 24,336 entries beyond the Bonferroni threshold 0.01 / 24,336.
- **S2, global link:** the sum of the squared z scores of all entries, compared with its distribution without any link.

**Control, built from the same data:** the same statistics on mismatched pairs (kingston job of pair a with fez job of pair b, a ≠ b: 12 combinations). Mismatched jobs were not run at the same moment, so they show what the statistics give with no simultaneity, including any hardware effect common to both machines that does not depend on timing.

### 3.4 Decision

A **link between machines** is reported only if all hold:
1. S1 > 0 or S2 significant (level 0.01) in at least 3 of the 4 simultaneous pairs;
2. the same statistic is not significant in the mismatched pairs (at most 1 of 12, the number expected by chance);
3. it cannot be traced to a known cause shared by the two machines (both are in the same IBM facility: power line noise, building vibrations, shared clock or control electronics).

Otherwise: no link between the two machines, within the reach of this test (a correlation of about 0.001 per pair of qubits on 100,000 shots).

## 4. Follow-up 3: before the bit

### 4.1 Collection

- Backend: ibm_fez (the feasibility probe of 7 December 2026 showed it returns the raw signal: `meas_type="kerneled"`, one complex number per shot per qubit).
- Each job runs three circuits, in this order, on all 156 qubits, qubit i pinned to physical qubit i:
  - **Z**: no gate, measure (every qubit prepared in 0);
  - **X**: an X gate, measure (every qubit prepared in 1);
  - **H**: a Hadamard gate, measure (the circuit of v1.1).
- Shots: Z 20,000, X 20,000, H 100,000. Stored as complex64.
- Z and X in the same job as H give the position of each qubit's "0" and "1" clouds under the same calibration.

### 4.2 Processing

For each qubit and each job:
- the centers of the 0 and 1 clouds are the medians of the Z and X points;
- each point is projected on the line through the two centers and rescaled: 0 at the 0 center, 1 at the 1 center. This number is the **position** of the shot;
- the distance of each point from that line, in units of the spread of the Z cloud, is its **off-axis distance**.

### 4.3 Test 3a (primary): is a quantum shot a mixture of a 0 and a 1?

Standard quantum mechanics predicts that measuring the H state gives, shot by shot, either the 0 outcome or the 1 outcome. So the positions of H shots must follow a **mixture** of the position distributions of the Z and X shots: w × (X distribution) + (1 − w) × (Z distribution), with one weight w per qubit, close to 0.5. The X distribution already includes the hardware's flaws (X gate errors, relaxation during readout), so the mixture accounts for them.

- Positions are binned in 50 bins from -1 to 2 (plus two overflow bins). For each qubit, w is fitted by maximum likelihood and the H histogram is compared with the mixture by a chi-square test (degrees of freedom: bins - 2), pooled over jobs.
- Level: 0.01 / 156 per qubit (Bonferroni).
- Reported per qubit: w, the chi-square p value, and the excess or deficit of H shots in the middle zone (positions 0.3 to 0.7) relative to the mixture.

**Expected:** most qubits fit the mixture. Some may not, because the hardware state can drift between the Z, X and H circuits of a job. The H circuit itself is two native gates (rz, sx) where X is one (x), which adds a small difference in gate error.

### 4.4 Test 3b: the third state

Shots with off-axis distance above 5 are counted as **leaked** (a state outside 0 and 1, mostly the qubit's second excited state). Reported per qubit and per circuit. Expected: X leaks more than H, H more than Z (leakage needs the qubit to be excited). An H leakage rate outside the range between the Z and X rates is flagged.

### 4.5 Test 3c: what rounding erases

On H shots, the **residual** of each shot is its position minus the center of the cloud it was classified in (nearest center). Correlations of residuals:
- between every pair of qubits in the same shot (12,090 pairs);
- for each qubit, between a shot and the next one.
Bonferroni over all these tests, level 0.01. Every significant link is compared with the chip map (neighbours) and with the bit-level correlations of the same data: a link in the residuals that the bits do not show is something rounding erased.

**Expected:** links between qubits sharing a readout line (multiplexed readout is how these chips work), and between neighbours. These are hardware.

### 4.6 Decision

Follow-up 3 runs on one machine only, so it cannot meet the replication rule of v1.1. Its results are reported as **descriptive**:
- 3a: "quantum shots behave as a mixture of 0 and 1 outcomes" or "qubits X, Y depart from it", with the size of the departure.
- 3b and 3c: leakage rates and the links rounding erases, each traced to the chip map where possible.

Any departure that cannot be traced to the hardware is flagged as a **candidate**, to be tested again on another machine with a new protocol.

## 5. Transparency

Code, raw data (on Zenodo, given its size), every result and this protocol go into the repository of the main experiment. Results are published whatever they show.
