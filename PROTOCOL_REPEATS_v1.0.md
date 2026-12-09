# Does quantum randomness repeat itself? Searching for the seed

**Experiment protocol, repeats test, version 1.0**
Author: Tote
Date: 9 December 2026

Status: validated by the author on 9 December 2026. Timestamped in Bitcoin; the repeat counts are computed on quantum data only after the proof is anchored in a Bitcoin block. The controls of section 5.4 were run before sealing, on generated streams only. Any change after that creates a new version.

---

## 1. Background

A computer cannot make true randomness: it runs a formula from a starting value, the seed. Two ways of doing this cheaply leave repeats: a generator whose cycle (period) is short comes back to the start and replays the same bits; and generators restarted from seeds drawn in a small pool sometimes get the same seed, and then produce exactly the same bits.

If a simulator computed quantum outcomes in either way, its stream would repeat. This test counts the long stretches of bits that appear twice in the quantum data already collected, and compares the count to what true randomness gives. It is the most direct form of "searching for the seed of the universe".

The data already exists (Q1, Q2, follow-up 2, intention test) and was analyzed by other tests, but no repeat count has ever been computed on it. This protocol fixes the count, the expected values and the decision before that.

## 2. Question and hypotheses

**Question.** Do long stretches of quantum bits come back more often than in true randomness?

**H0.** No: the number of repeated stretches of length L matches the number expected from true randomness, for every L tested.

**H1.** Yes: there are more repeats than expected, as a generator with a small state would produce.

**Reach.** With about 370 million bits, the test detects (section 5.4): a cycle shorter than the data, about 370 million bits (2^28.5); and streams (one per qubit and per job, 14,976 of them) started from seeds drawn in a pool of 2^25 values (about 33 million) or fewer: then two of them share a seed with a probability of 96% or more, and a shared seed gives thousands of repeats. It does **not** detect a generator that runs once without completing its cycle, however small its state: such a generator never passes through the same state twice within the data, so it creates no repeat (Java's 48 bit generator is in this case, control 4). Mersenne Twister and modern generators are out of reach too. Finding nothing rules out a short cycle and a small pool of seeds, not a seed.

## 3. Data

Bits of the standard 0/1 circuit (H on every qubit, then measure), already collected and archived:

| Set | Machine | Jobs | Raw bits |
|---|---|---|---|
| Q1 | ibm_kingston | 26 | 405 M |
| Q2 | ibm_fez | 26 | 405 M |
| F2 | ibm_kingston and ibm_fez | 8 | 125 M |
| Intention | ibm_fez | 36 | 562 M |

The level 1 (analog) data of follow-up 3 and the readout check are not used: their circuits differ.

**Streams.** One stream per qubit and per job: the qubit's bits in shot order. Von Neumann extraction is applied to each stream as in v1.1 (pairs of shots: 01 gives 0, 10 gives 1, 00 and 11 give nothing). It removes the bias of each qubit, which would otherwise create repeats by itself (a qubit stuck near 0 repeats long runs of 0s). Expected: about 25,000 extracted bits per stream, 96 jobs x 156 qubits = 14,976 streams, about 370 million extracted bits in all.

## 4. What is counted

For a length L, a **window** is any L consecutive bits of a stream, at every starting position. A **repeat** is a pair of windows with the same L bits, either in two different streams (any qubit, any job, any machine) or in the same stream at least L positions apart (so that a window is never compared with itself or with a window it overlaps).

C(L) = number of repeats. Computed for **L = 32, 36, 40, 44, 48, 52, 56, 60, 64**.

**Expected under true randomness:** E(L) = M / 2^L, where M is the number of pairs of windows counted (computed exactly from the stream lengths, excluding the overlapping pairs). Order of size with 370 million windows: E(40) about 62,000; E(48) about 240; E(56) about 1; E(64) about 0.004.

Counting method: every window is reduced to an L bit integer; the integers are split into buckets on disk by their first bits, each bucket is sorted, and equal neighbours are counted. Exact, no hashing, no sampling.

## 5. Decision

### 5.1 Primary test

Three lengths decide: **L = 48, 56 and 64.** For each, p(L) = P(Poisson(E(L)) >= C(L)), one sided (only an excess of repeats matters). Level 0.01 / 3 for each.

- **H0 kept** if no p(L) is below 0.01 / 3.
- **Candidate** if one is. A candidate is then traced: which streams share the repeated windows (same qubit? same job? neighbours on the chip? runs of identical bits?), as in section 7 of v1.1. It is called an anomaly only if no hardware or software cause explains it, and only after replication on new data under a new protocol.

### 5.2 Repeat curve (reported, no decision)

C(L) / E(L) for every L from 32 to 64, with its Poisson interval. True randomness gives a flat line at 1. A generator with a state of s bits gives a line that rises steeply once L goes beyond about s.

### 5.3 Breakdowns (reported, no decision)

Repeats split into: same qubit and same job; same qubit, different jobs; different qubits, same job; different machines (kingston against fez). Each with its own expected value. A repeat between the two machines would be the most striking case; under H0 about 0.002 are expected at L = 64.

### 5.4 Reach, checked on controls before the quantum data

The same code runs first on 14,976 streams of 25,000 bits (the expected size of the quantum data, without reading it) made by:

1. `os.urandom` (true random control): must give H0 kept, and C(L)/E(L) near 1 at every L.
2. A short cycle: one random block of 2^26 bits replayed in a loop, cut into the streams in order: must be detected.
3. A small pool of seeds: xorshift32 (one bit per step), each stream started from a seed drawn among 2^20 values: must be detected.
4. Java's `java.util.Random` (48 bit state, top bit per step), one continuous run cut into the streams: expected **not** detected, as stated in section 2.
5. Mersenne Twister, one continuous run: expected not detected.

If control 1 is flagged, or control 2 or 3 is not, the code is wrong and is fixed before any quantum data is read. The control results are reported with the quantum results.

### 5.5 Raw streams (reported, no decision)

The same counts on the raw streams, before extraction. Excess repeats are expected there from biased and stuck qubits; they are listed by qubit and compared with the calibration data.

## 6. Explanations to rule out before calling anything an anomaly

1. A biased or stuck qubit: removed by extraction in the primary test; visible in the raw streams (5.5).
2. A software duplicate: the same job saved twice, or the same file read twice. Every job id and file SHA-256 is checked to be unique before counting.
3. Crosstalk between neighbouring qubits: it correlates bits of the same shot, but extraction puts their streams out of step; repeats between chip neighbours are listed in 5.3.
4. A periodic artifact of the readout electronics: a repeat at a fixed distance in shots would show in the breakdown "same qubit, same job".

## 7. Publication

Code, counts, control results and this protocol go into the repository of the experiment; the data is already on Zenodo. Results are published whatever they show.
