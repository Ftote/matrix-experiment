# Searching for a glitch in quantum randomness

**Experiment protocol, version 1.1**
Author: Tote
Date: 5 December 2026 (version 1.0: 4 December 2026)

Status: validated by the author on 5 December 2026. Version 1.1 replaces version 1.0 before any quantum data was collected. The reason is given in the changelog at the end. Both versions are timestamped (section 10). Any change creates a new version with its own timestamp.

---

## 1. Background

In 2003, Nick Bostrom argued that if civilizations can run detailed simulations of worlds, simulated beings could vastly outnumber real ones. In 2023, Roman Yampolskiy (*How to Hack the Simulation?*) asked the next question: if we are simulated, could we find a flaw and get out?

A recurring idea is that a flaw, if one exists, would hide at the smallest scale, in quantum physics. This experiment tests one precise version of that idea.

Quantum measurement outcomes are, according to standard physics, fundamentally random. Computers cannot produce true randomness: they use deterministic formulas (pseudorandom number generators, PRNGs) that always leave some structure, however subtle. A simulator running with limited resources might compute quantum outcomes with such a formula.

## 2. Question and hypotheses

**Question.** Do measurement outcomes from real quantum hardware contain statistical structure that true randomness would not have, and that cannot be explained by the hardware itself?

**H0 (null).** After known hardware biases are removed, quantum outcomes are indistinguishable from true randomness by every test in this protocol.

**H1 (anomaly).** Quantum outcomes show reproducible structure (correlations, compressibility, linear patterns) that survives every control described in section 7.

**What this experiment cannot do.** Rejecting H1 does not show that we are not in a simulation: a good enough simulator would leave no trace. Detecting structure would be far more likely to come from the hardware than from a simulator. Only an anomaly that survives every check in section 7 would be worth discussing as anything more.

## 3. Data sources

### 3.1 Quantum stream (Q)

- Platform: IBM Quantum, real hardware (not a simulator). Collection starts on the free access tier. If its quota is not enough to reach the sample size in section 4, paid access may be used; the author approves the amount before any payment.
- Circuit: every available qubit receives a Hadamard gate, then is measured. Each qubit gives a 0 or a 1 with an ideal probability of 50% each.
- Each job stores: backend name, job ID, date and time (UTC), qubit index of every bit, number of shots, and the raw result file returned by IBM.
- Two independent datasets:
  - **Q1**: primary dataset, one backend.
  - **Q2**: replication dataset, collected on a different backend and on a different day, analyzed only after Q1 is complete.

### 3.2 Control streams

Controls prove that the tests can actually catch a fake. Without them, a "pass" would mean nothing.

| Stream | Source | Expected result | Role |
|---|---|---|---|
| **C1** | RANDU, a known broken generator from the 1960s | Fails clearly | Proves the tests catch a crude fake |
| **C2** | Mersenne Twister (MT19937), the generator used by default in many programs | Passes most tests, fails linear structure tests | Proves the tests catch a good looking fake, the kind a simulator might use |
| **C3** | Operating system secure randomness (`os.urandom`) | Passes | Reference for good randomness |
| **C4** | Secure randomness with the hardware's bias added: each bit is 1 with the probability measured for its qubit | Fails the tests sensitive to bias, passes the others | Shows exactly what the hardware's bias produces on its own |

C1 and C2 imitate a simulator: for each shot and each qubit, the generator produces one number and the outcome is its most significant bit.

C4 is built twice: for the validation of the test chain (section 6), with a fraction of 1s spread evenly from 48.5% to 49.5% across the qubits, the typical range reported for superconducting hardware; for the analysis of Q1 and Q2, with the fraction of 1s measured on each qubit of that dataset.

Every control stream has the same layout as the real data (qubits, shots per job), exactly the same length, and goes through exactly the same pipeline as Q.

## 4. Sample size

- Target for each of Q1 and Q2: at least **100 million bits after extraction** (section 5).
- Reason: the NIST test suite recommends 100 sequences of 1 million bits; the TestU01 Rabbit and Alphabit batteries work on bit sequences of this order of size.
- If the free quota does not allow this size, paid access is considered (section 3.1). If the target is still not reached, the size actually collected is recorded and the analysis runs on it, with reduced sensitivity stated in the results.

## 5. Processing

### 5.1 Known hardware bias

Real qubits are imperfect. Two biases are expected and are **not** evidence of anything:
- readout error: a 0 is sometimes read as a 1, and the reverse, at different rates;
- relaxation: a qubit tends to fall back to 0 before measurement.

So raw bits will contain more 0s than 1s. This is measured and reported per qubit, but it is not an anomaly.

### 5.2 Two streams, both primary

Every dataset, real or control, is analyzed as two streams:

- **Raw stream:** the first 100 million raw bits, in the order of section 5.4. It keeps every trace a simulator could leave, but also carries the hardware's bias. Its results are compared with C4.
- **Extracted stream:** 100 million bits after von Neumann extraction (section 5.3). It removes a constant bias. Its results are compared with C3.

Why both: the control run of 5 December 2026 showed that extraction can erase a simulator's fingerprint. RANDU fails massively on its raw stream but passed every test after extraction, because extraction pairs two shots of the same qubit, which are far apart in the generator's output.

### 5.3 Extraction

- Von Neumann extraction, applied per qubit within each job: two consecutive shots of the same qubit form a pair; 01 gives 0, 10 gives 1, 00 and 11 are discarded.
- No other transformation is applied (no hashing, no mixing), because that would erase the structure we are looking for.

### 5.4 Bit ordering

- Raw stream: job by job, shot by shot, qubit by qubit.
- Extracted stream: job by job, pair of shots by pair of shots, qubit by qubit.

The same ordering code is published with the data.

## 6. Tests

All tests and thresholds are fixed here, before any data is seen. NIST, TestU01 and compression run on both streams of section 5.2. The correlation map and the independence test run on the raw data, where the identity of each qubit and shot is known.

Why the independence test: the standard batteries assume exactly 50% of 1s. On a raw stream carrying the hardware's bias, they fail because of the bias and become blind to anything else. The independence test takes each qubit's measured bias into account, so on the raw stream it is the test that can still see a simulator's fingerprint.

| Test | What it looks for | Pass criterion |
|---|---|---|
| **NIST SP 800-22** (15 tests, 100 sequences of 1 million bits) | Frequency, runs, patterns, linear complexity, entropy | NIST proportion criterion and p value uniformity criterion, significance level 0.01 |
| **TestU01 Rabbit and Alphabit** | Fine statistical structure in finite bit streams | No p value outside [0.001, 0.999] after correction for the number of tests |
| **Compression** (xz and zstd at maximum level) | Any repeatable pattern | Compressed size not smaller than the original (true randomness cannot be compressed) |
| **Correlation map** | Links between qubits, between consecutive shots, and with time of day | No correlation significant after Bonferroni correction across all pairs tested |
| **Independence** (raw stream only) | Dependence between neighbouring bits, with the bias taken into account | For blocks of 2, 3, 4, 5, 6 and 8 bits, observed pattern counts match the counts expected if every bit were independent with its qubit's measured fraction of 1s (chi-square, significance 0.01, Bonferroni across the 6 block lengths) |

Dieharder is excluded: on files of this size it rereads the same data several times, which makes its results invalid.

**What counts as a failed test.** A NIST test fails on a stream when at least one of its subtests is flagged by the NIST proportion or uniformity criterion. A TestU01 battery fails when one of its p values is beyond the bounds above. With 188 NIST subtests, one or two flags are expected by chance even for perfect randomness; such chance flags are filtered out by the comparison with the controls and by the replication on Q2 (section 7).

**Validation of the test chain.** Before any quantum data is analyzed:
- C1 must fail on its raw stream, and in particular the independence test;
- C3 must pass every TestU01 battery, the compression test and the correlation map, on both streams, with at most 4 flagged NIST subtests out of 188 on each stream;
- C4 must fail the NIST Frequency test on its raw stream, which proves that the hardware's bias is detected;
- C4 must pass the independence test, which proves that the bias alone does not trigger it.

If any of these conditions is not met, the test chain is broken. The analysis stops, the problem is fixed and documented, and the chain is run again on the controls before Q is touched.

## 7. Decision rules

A result counts as an **anomaly** only if all of the following hold:

1. the test fails on Q1, on the raw stream or on the extracted stream;
2. the same test passes on the matching control: C4 (built with Q1's measured bias) for the raw stream, C3 for the extracted stream;
3. on the raw stream, a test that C4 also fails can never count as an anomaly: the hardware's bias alone explains its failure, and this experiment cannot see beyond it on that test;
4. it cannot be traced to a single qubit, a single job, a single time window, or a known hardware effect (readout, relaxation, crosstalk, calibration drift);
5. it is reproduced on Q2, a different backend on a different day, analyzed with the unchanged code.

If an anomaly meets 1 to 4 but not 5, it is reported as an **unreplicated hardware artifact**.

If no test fails, H0 is kept: within the limits of this experiment, quantum randomness is indistinguishable from true randomness.

## 8. Explanations to rule out first

In this order, before anything else is considered:

1. a bug in the collection, ordering or extraction code;
2. qubit readout error or relaxation;
3. crosstalk between neighboring qubits;
4. calibration drift over time;
5. the software that compiles the circuit for the hardware;
6. the statistical chance of a false positive across many tests.

## 9. Data and transparency

- Every raw file is kept unchanged, with its SHA-256 fingerprint recorded at download time.
- All code, raw data, intermediate files and results are published together, so anyone can rerun the experiment.
- Results are published whatever they are, including a negative result.

## 10. Timestamping

Each version, once validated by the author:
1. its SHA-256 fingerprint is computed;
2. the fingerprint is anchored with OpenTimestamps, which proves the protocol existed in this exact form before the data was collected;
3. the fingerprint and the `.ots` proof file are stored next to the document.

Version 1.0 is `PROTOCOL_v1.0.md`, sealed in Bitcoin block 978756 on 4 December 2026. Version 1.1 is `PROTOCOL_v1.1.md`.

## 11. Steps and timeline

| Step | Content | Estimate |
|---|---|---|
| 1 | Validate and timestamp this protocol | 1 day |
| 2 | Write and test the code on the controls only | 2 to 3 days |
| 3 | Collect Q1 | 1 to 2 weeks, depending on quota |
| 4 | Analyze Q1 | 2 to 3 days |
| 5 | Collect and analyze Q2 | 1 to 2 weeks |
| 6 | Write up and publish the results | 2 to 3 days |

## 12. Changelog

- v0.1, 4 December 2026: first draft.
- v1.0, 4 December 2026: validated by the author. Free tier first, paid access allowed if needed; results published whatever they are; author Tote.
- v1.1, 5 December 2026, validated by the author before any quantum data was collected. The first control run triggered the stop rule of section 6: C1 (RANDU) passed every test after von Neumann extraction, while its raw stream fails massively. Extraction was erasing a simulator's fingerprint. A first trial of the corrected chain then showed that on a biased raw stream the standard batteries are blind to everything but the bias. Changes: the raw stream becomes a primary analysis (section 5.2); new control C4, secure randomness with the hardware's bias (section 3.2); new bias-aware independence test on the raw stream (section 6); definition of a failed test and validation conditions made explicit (section 6); decision rules cover both streams (section 7). The other tests are unchanged.
