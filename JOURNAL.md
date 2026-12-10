# Lab journal

One entry per working session: what was done, what was decided, what went wrong. Dates in local time (Bali).

---

## 4 December 2026

- Starting point: a YouTube video built on Roman Yampolskiy's paper *How to Hack the Simulation?* (2023).
- Chosen experiment: test whether quantum randomness hides the structure a computer generator would leave.
- Protocol v0.1 drafted (`PROTOCOL.md`). Waiting for validation before timestamping.

## 4 December 2026 (evening)

- Protocol validated by Tote. Decisions: free IBM tier first, paid access allowed if needed (amount approved before paying); results published whatever they are; author Tote.
- Protocol frozen as v1.0. SHA-256: `88e525d5d7ae66cc6656c0643ecb55aa34d2c04568367a31c5eec335c5ccf95b`
- Submitted to four OpenTimestamps calendars at 20:36 (Bali time). Proof file: `PROTOCOL.md.ots`. Status: pending, waiting for the Bitcoin block that will seal it (a few hours).
- Hiccup: the Python OpenTimestamps client crashes on Windows (missing OpenSSL library). Used the official JavaScript client instead (`npx opentimestamps`).
- Next: upgrade the proof once confirmed, then step 2, code tested on the controls only.

## 5 December 2026

- Timestamp proof upgraded: `PROTOCOL.md.ots` now complete. Verification: "Bitcoin block 978756 attests existence as of 2026-12-04". Protocol v1.0 is sealed.
- Read the two closest prior studies (Root and Becker 2024 on IBM, Gnatowski et al. 2025 on IQM). Notes and consequences in `LITERATURE.md`.
- Decision: save the machine's calibration data with every job, to explain the expected bias toward 0 with numbers. Protocol unchanged.
- Publication plan discussed: GitHub + Zenodo (DOI) at the end, arXiv only if results deserve it. OSF preregistration optional, to decide before IBM collection.
- Step 2 started: code in `code/`, test environment in `docker/` (Ubuntu 24.04, official NIST sts 2.1.2 zip SHA-256 `0238d2f1d26e120e3cc748ed2d4c674cdc636de37fc4027c76cc2a394fff9157`, TestU01 1.2.3 from Ubuntu packages).
- Implementation choices (within the protocol):
  - Controls imitate a simulator: one generator output per shot and per qubit, outcome = most significant bit (the equivalent of "u < 0.5"). RANDU seed 1, Mersenne Twister seed 20261204 (numpy MT19937).
  - Controls use the same layout as the real data (156 qubits, 100,000 shots per job) and the same pipeline.
  - Von Neumann pairs = consecutive shots of the same qubit inside a job. Output order: job, pair of shots, qubit.
  - Correlation map uses the raw data; Bonferroni at 0.01 across all pair, lag-1 and drift tests.
  - TestU01: a p value counts as a failure beyond [0.001/N, 1 - 0.001/N], N = number of statistics of the battery.
- Hiccups: Debian has no TestU01 package (switched to Ubuntu); the NIST `assess` program returns exit code 1 even on success, so the pipeline checks the report instead.
- Smoke test (2 million bits): whole chain works. Alphabit already catches RANDU (RandomWalk1 J, p = 3.3e-5).
- Full control run launched: 3 controls x 100 million extracted bits.
- Decision (Tote): no OSF preregistration. The OpenTimestamps seal in Bitcoin block 978756 is the preregistration.

## 5 December 2026 (afternoon): first real result, and the protocol stop rule fires

- Full control run done (3 x 100 million extracted bits, 156-qubit layout, 26 jobs each, 6 to 9 minutes per control).
- **C1 (RANDU) passed every test** after von Neumann extraction: correlation map, compression, NIST (1 of 188 subtests flagged, chance level), Rabbit, Alphabit. C2 (Mersenne Twister) also passed everything; C3 (os.urandom) passed everything.
- Protocol section 6: "If C1 passes, the test chain is broken. The analysis stops." Analysis stopped.
- Diagnosis: the **raw** RANDU stream (before extraction) fails massively: Alphabit MultinomialBitsOver p < 1e-300, Rabbit Run of bits p < 1e-300. Raw os.urandom and raw Mersenne Twister pass. So the test batteries work; it is **our extraction step that erases RANDU's signature**: von Neumann pairs two shots of the same qubit, which are 156 generator outputs apart, and RANDU's defects live between consecutive outputs.
- In the 2-million-bit smoke test with 16 qubits, extraction did not fully erase it (pairs only 16 outputs apart).
- Lesson: the step meant to remove the hardware's bias can also remove a simulator's fingerprint. To be fixed before any IBM data is collected (protocol v1.1, to decide with Tote).
- Raw diagnostic outputs saved in `data/diagnostics/`.

## 5 December 2026 (evening): protocol v1.1 in progress

- Decision (Tote): go for v1.1.
- Sealed v1.0 kept unchanged, renamed `PROTOCOL_v1.0.md` (+ `.ots`, `.sha256`); the seal still verifies (block 978756). v1.1 written in `PROTOCOL_v1.1.md`, not sealed yet.
- Second problem found while testing the fix: with 1% bias, the standard batteries fail on the raw stream because of the bias alone (C4 smoke test: 21 NIST subtests flagged, Rabbit and Alphabit fail). On a biased raw stream they are blind to anything else.
- New test: a bias-aware independence test (expected pattern counts computed with each qubit's own fraction of 1s). First version, split by starting qubit, was too diluted (RANDU p = 0.0067). Pooled version on the v1.0 raw data: RANDU caught (blocks of 4 bits: p = 1.6e-7; 8 bits: p = 2.5e-4); Mersenne Twister and os.urandom pass (all p > 0.17).
- C4 for validation: fraction of 1s spread from 48.5% to 49.5% across qubits.
- Full run of the 4 controls launched under v1.1.
- Mistake: when relaunching, I deleted `data/controls/`, which held the v1.0 control output files. Their key numbers are recorded in this journal (afternoon entry) and the run log plus the raw-stream diagnostics are kept in `data/diagnostics/`. C1 and C2 are seeded and can be regenerated identically; the C3 files (os.urandom) are lost.

## 5 December 2026 (night): test chain validated under v1.1

- Full run, 4 controls x (raw stream + extracted stream) x 100 million bits, about 12 minutes per control. Summary in `data/controls/VALIDATION.md`.
- All five validation conditions met. **Test chain VALIDATED.**
  - C1 RANDU, raw stream: fails NIST OverlappingTemplate, Rabbit, Alphabit and the independence test (blocks of 5 bits: p = 1.1e-16). Extracted stream: invisible again (1 chance NIST flag), as expected.
  - C2 Mersenne Twister: passes everything on both streams (1 chance NIST flag on each). Prediction in the protocol table ("fails linear structure tests") was wrong: at this data size, none of our tests can tell it from true randomness.
  - C3 os.urandom: passes everything (1 chance NIST flag on each stream).
  - C4 biased secure randomness: raw stream fails 9 NIST tests, Rabbit and Alphabit because of the bias alone (80 of 162 subtests flagged), but **passes the independence test** (all p > 0.5). Extracted stream passes.
- Next: Tote validates v1.1, then it gets sealed in Bitcoin before any IBM data.
- Protocol v1.1 validated by Tote. SHA-256: `fd504edb24fa3eba93cbeb95ae8b3ea9b0b3192089f1a1a4742fd5777b299366`. Submitted to OpenTimestamps at 12:13 (Bali time), proof `PROTOCOL_v1.1.md.ots`, pending Bitcoin confirmation.
- Idea for later (Tote, "important"): look at what the machine sees *before* it decides 0 or 1. IBM can return the raw measurement signal (level 1 data: one point per shot on a plane) instead of the bit. Points falling between the two clouds, and the qubit leaking into a third state (2), are cases where the hardware does not really "answer" and software forces a 0 or a 1. To study after the main experiment, under its own protocol.

## 6 December 2026

- Protocol v1.1 timestamp proof upgraded: `PROTOCOL_v1.1.md.ots` is complete. The fingerprint `fd504edb…9366` is anchored in Bitcoin blocks 978843, 978844, 978871 and 978888 (one per calendar server). Earliest: block 978843, mined 5 December 2026 at 06:38 UTC, before any quantum data. The OTS client could not reach a block explorer to verify, so the four merkle roots in the proof were checked by hand against mempool.space: all four match.
- Waiting for Tote's IBM Quantum account (`secret/` still empty).
- IBM Quantum account created by Tote: instance on the Open plan (free), region us-east. Connection checked with `code/check_ibm.py`, no job sent. Quota: 600 seconds (10 minutes) per rolling 28 days, 0 used. Backends available: ibm_fez, ibm_kingston, ibm_marrakesh, all 156 qubits, operational, empty queue. Three machines of the same size means Q2 can run on a different backend, as section 3.1 requires.
- Collection code written (`code/collect.py`): H on all 156 qubits, measure, circuit qubit i pinned to physical qubit i (checked), one job at a time, calibration data and SHA-256 saved per job, stops before the free quota runs out, never uses paid access. Bit ordering checked offline before any job. Transpiled circuit: 312 rz + 156 sx + 156 measure (H in native gates).
- Calibration at 11:55 Bali time: median readout error about 1% on all three machines, but a few qubits per machine are near 50% (unusable as qubits). Protocol 3.1 says every available qubit, so they stay in; their bias is measured per qubit and C4 reproduces it.
- **Pilot job** (not part of Q1): ibm_kingston, job `dcadpq06hquc73a7bk60`, 10,000 shots, 1.56M bits, stored in `data/pilot/`. Execution 2.61 s (261 µs per shot, set by the 250 µs reset delay), billed 5 s. Fraction of 1s: median 0.502 per qubit, range 0.398 to 0.668. Surprise: no global bias toward 0 here, unlike the literature; a few qubits are strongly biased in either direction.
- Estimate for Q1: 100M extracted bits need about 2.6M shots, so about 11 min of execution, about 12 to 13 min billed. Free quota is 10 min per rolling 28 days: Q1 and Q2 together take about 2 to 3 months on the free tier.
- Decision (Tote, before any Q1 data): Q1 on ibm_kingston. Part 1 now: as many jobs of 100,000 shots as the free quota allows, keeping a 60 s safety margin (`collect.py --jobs 20 --max-seconds-per-job 60`). Part 2 later, on the same backend, until the target of section 4 (100M extracted bits, about 2.6M shots) is reached. Q1 is analyzed only once complete. The stopping point is the protocol's target, not anything seen in the data.
- Tote emailed the creator of the French YouTube video that inspired the project, to tell them about the experiment and the planned video (6 Dec 2026).
- **Q1 part 1 done** on ibm_kingston: 20 jobs of 100,000 shots (2.0M shots), 28 s billed per job, 565 s used, 35 s of free quota left. 312M raw bits (raw stream target of 100M reached three times over), 77.8M von Neumann bits (target 100M). All SHA-256 fingerprints re-checked: no mismatch. Fraction of 1s per job: 0.501 to 0.502. Not analyzed: Q1 is analyzed only once complete. Part 2 needs about 570,000 more shots (6 jobs, about 3 min billed). Log: `data/Q1_part1.log`.
- Q1 part 2: second IBM account from Tote (Open plan, 600 s, key in `secret/ibm-api-key-2.txt`). `collect.py` gets an `--account` option, recorded in every job.json. Same backend (ibm_kingston), same circuit. Running 6 jobs of 100,000 shots, the amount computed before part 2 to reach 100M extracted bits.
- **Q1 complete**: 26 jobs on ibm_kingston (20 from account 1, 6 from account 2), 2.6M shots, 405.6M raw bits, 101.2M von Neumann bits. All SHA-256 re-checked, no mismatch. Account 2 has 432 s left, kept for Q2. Seen while collecting (not an analysis): the fraction of 1s per job went from about 0.5015 in part 1 to about 0.5030 in part 2, 45 minutes later; IBM recalibrates its machines regularly, so the correlation map's drift test may flag it (a known hardware effect, protocol section 8, item 4).
- Analysis code: `code/analyze_q.py` reads the saved jobs in order and sends them through `run_controls.run`, the exact pipeline validated on the controls (only change: `run` accepts a source object and stops when a real dataset runs out of jobs). It also builds C4 with Q1's measured fraction of 1s per qubit. Analysis of Q1 started.

### Q1 primary analysis (protocol v1.1, unchanged pipeline)

Log: `data/analysis_Q1.log`; results: `data/analysis/Q1/`.

| Test | Q1 raw | C4 (Q1 bias) raw | Q1 extracted | C4 extracted (C3 in validation: pass) |
|---|---|---|---|---|
| Compression | pass | pass | pass | pass |
| NIST | 24/188 flagged (Frequency, CumulativeSums, Runs, NonOverlappingTemplate, OverlappingTemplate, ApproximateEntropy) | 15/188, same 6 tests | **0/188** | 0/188 |
| TestU01 Rabbit | 20 failures | 15 failures | **4 failures** (Fourier3, AutoCor, Run of bits ×2) | 0 |
| TestU01 Alphabit | 12 failures | 12 failures | **2 failures** (MultinomialBitsOver L=2 and L=4) | 0 |
| Independence (raw) | **fail** (L=2 p=1e-26, L=6 p=3e-86) | pass | | |
| Correlation map | **fail**: 10 qubit pairs, 2 lag-1, 21 drift | pass | | |

Rules 1 to 3: raw NIST, Rabbit and Alphabit also fail on C4, so they can never count (rule 3). Candidates left: raw independence, extracted Rabbit and Alphabit, correlation map. Rule 4 (trace to hardware) checked next.

Diagnostic `code/diagnostics/q1_trace.py`: strongest pair 112-113, r = -0.103, physical neighbours on the chip, readout errors 7.6% and 15%. Of the 10 significant pairs, 4 are direct neighbours and the others involve qubits marked faulty by IBM's calibration (121: 19.8% readout error, 146: 49.6%) or sit around them (145-147 around 146, 125-127 around 126). Lag-1 (shot to shot memory): qubits 113 and 126. Fraction of 1s part 1 vs part 2: 0.5024 vs 0.5031 (drift). Pattern consistent with crosstalk and readout errors (section 8, items 2 to 4). Diagnostic `q1_exclude.py` started: rerun of the failed tests without these 18 qubits.
- **Diagnostic result** (`data/diagnostics/Q1_without_flagged_qubits/`): without the 18 qubits found by `q1_trace.py` (138 qubits kept; raw 100M bits, extracted 89.6M bits), every failure disappears. Raw independence: pass (p from 0.44 to 0.9999 for L = 2 to 8). Extracted Rabbit: 0 failures. Extracted Alphabit: 0 failures.
- **Q1 verdict under protocol v1.1:** every candidate fails rule 4: it traces to specific qubits that are neighbours on the chip or faulty by IBM's own calibration (crosstalk and readout errors, section 8). **No anomaly on Q1.** Limit, stated openly: the 18 qubits were chosen from Q1 itself, after the fact. Q2 on a different machine checks this with fresh data.
- Third IBM account from Tote (Open plan, 600 s, `secret/ibm-api-key-3.txt`). Quota for Q2: 432 s (account 2) + 600 s (account 3), enough for 26 jobs.
- Q2 plan, fixed before collection: backend **ibm_fez** (better calibration than ibm_marrakesh today: median readout error 1.0% vs 1.7%, 6 vs 15 qubits above 10%). Same circuit and layout as Q1: 26 jobs of 100,000 shots, account 2 until its 60 s margin, then account 3. Section 3.1 requires a different day from Q1 (6 Dec 2026), so Q2 is collected on 7 Dec 2026 or later.
- Fourth IBM key from Tote (`secret/ibm-api-key-4.txt`): the key is accepted but no instance is found yet (instance not created, or not Open plan in us-east).
- Account 4 now has an instance (Open plan, 600 s). Spare quota, total available: 432 s (account 2) + 600 s (account 3) + 600 s (account 4).

## 7 December 2026

- **Q2 collected** on ibm_fez (a different machine and a different day from Q1, section 3.1). 26 jobs of 100,000 shots: 14 from account 2 (stopped by the 60 s safety margin, 40 s left), 12 from account 3 (264 s left). 2.6M shots, 405.6M raw bits. All 78 SHA-256 fingerprints re-checked: no mismatch. Logs: `data/Q2_part1.log`, `data/Q2_part2.log`.
- Seen while collecting (not an analysis): fraction of 1s per job drifted down steadily from 0.5046 to 0.5027 over the run, the same kind of slow drift seen on Q1.
- **Written before any Q2 analysis.** ibm_fez calibration (identical at the first and last job): median readout error 1.16%; qubits above 10%: 72 (46.2%), 83 (11.7%), 113 (11.1%), 148 (18.7%). Prediction from Q1: if Q2 shows candidates, they trace to these qubits, to their chip neighbours, or to other neighbour pairs (crosstalk), not to qubits spread at random. The Q1 diagnostic (`q1_trace.py`, then rerun without the flagged qubits) is applied to Q2 unchanged.
- Q2 primary analysis started (`analyze_q.py --dataset Q2`, pipeline unchanged).
- First analysis run stopped at NIST: Docker Desktop was not running. Started it, reran the full analysis from the start (log `data/analysis_Q2.log`, results `data/analysis/Q2/`).

### Q2 primary analysis (protocol v1.1, unchanged pipeline)

| Test | Q2 raw | C4 (Q2 bias) raw | Q2 extracted | C4 extracted |
|---|---|---|---|---|
| Compression | pass | pass | pass | pass |
| NIST | 39/162 flagged (Frequency, CumulativeSums, Runs, NonOverlappingTemplate, OverlappingTemplate, ApproximateEntropy) | 24/188 | **1/188** (one NonOverlappingTemplate, chance level, same as every control) | 1/188 |
| TestU01 Rabbit | 21 failures | 18 failures | **0** | 0 |
| TestU01 Alphabit | 13 failures | 12 failures | **0** | 0 |
| Independence (raw) | **pass** | pass | | |
| Correlation map | **fail**: 2 qubit pairs, 0 lag-1, 17 drift | pass | | |

Fraction of 1s per qubit: 0.358 to 0.579, median 0.504.

Raw NIST, Rabbit and Alphabit also fail on C4 (rule 3, never count). Extracted stream: clean, better than Q1. Raw independence: passes (it failed on Q1 because of the 18 flagged qubits). Only candidate: the correlation map.

Diagnostics (`code/diagnostics/q_trace.py`, same method as `q1_trace.py`; `q_pair_within_jobs.py`; output `data/diagnostics/Q2_trace.txt`):
- Pair 32-33 (r = -0.0051): neighbours on the chip. Crosstalk, as predicted.
- Pair 44-77 (r = +0.0044): **not** neighbours (6 couplers apart), readout errors 4.0% and 7.4%, not flagged by calibration. **The prediction written above missed this pair.** It survives once each job's own mean is removed (so it is not shared drift), and it is stable across the run (r = +0.0039 in jobs 0-12, +0.0049 in jobs 13-25). On ibm_kingston (Q1), same chip layout, the same pair shows nothing (r = +0.0004, p = 0.5). Likely cause: something specific to this physical chip (shared readout line or frequency collision); IBM's public calibration data cannot tell which.
- Q1's pairs (112-113, 121-122, 145-146, 146-147) show nothing on ibm_fez (all p > 0.2). Correlations follow the machine, not the layout or the randomness.
- Drift: 17 qubits significant; 131 of 156 qubits went down over the run (overall 0.5045 to 0.5027 between the first and last 5 jobs). A global slow drift of the machine; the faulty qubits 72, 83 and 148 are among the drifting ones, 113 is not. Calibration drift (section 8, item 4).
- No lag-1 effect on Q2 (Q1 had 2 qubits).

**Q2 verdict under protocol v1.1:** every Q2 failure traces to a known hardware effect or to one specific pair of qubits on one specific chip (rule 4). Nothing seen on Q1 is reproduced on Q2, and nothing seen on Q2 exists on Q1 (rule 5). **No anomaly. H0 is kept:** within the limits of this experiment, the randomness of IBM's qubits is indistinguishable from true randomness.
Stated openly: the prediction written before the analysis named the faulty qubits correctly for the drift and the neighbour pair, but not the 44-77 pair, which was explained only after the fact by comparing with the other chip.

- Private GitHub repository created: `Ftote/matrix-experiment` (protocols, timestamp proofs, code, journal; `secret/` and `data/` excluded). `.gitattributes` keeps every file byte for byte, checked: the committed `PROTOCOL_v1.1.md` still hashes to `fd504edb…9366`.

## 7 December 2026 (afternoon): AI follow-up, controls only

- Tote picked three follow-ups: (1) a neural network that tries to predict the bits, (2) two machines at the same time, (3) "before the bit". Order validated by Tote: (1) first (no quota), then a small test job for (3), then the remaining quota split between (2) and (3).
- Draft protocol `PROTOCOL_AI_v1.0.md` written and validated in substance by Tote. Not sealed yet: the code runs on controls first; quantum data stays closed (`code/ai/ai_data.py` refuses Q1 and Q2 until `PROTOCOL_AI_v1.0.md.ots` exists).
- PyTorch 2.15 (CPU) installed. No Nvidia GPU; 16 GB RAM, about 3 GB free, so data is read from disk in pieces.
- Draft fixes found while coding, before any run: the `cnn` model as first written saw only 61 bits, not 1,024 (now kernel 4, dilations 1, 4, 16, 64, 256: exactly 1,024); batch, early stopping, Bonferroni level (0.01/30) and the bias handling of challenge B on another machine written down precisely; two instances per control; control cross tests on 20M bits for run time. Speed measured on C1a: about 6.5 s per training step, about 35 min for a full pass.
- Essential controls launched: A mlp on C1 raw (must crack), A mlp on C3 extracted (must not), B on C4 (no gain), B on C1 (must crack). Log: `data/ai/controls_essential.log`.
- **First control run: the method failed its positive controls** (results kept in `data/ai/results_v0/`). RANDU raw, challenge A (mlp, 128 bits): held-out accuracy 0.49976, other instance 0.49988, not cracked. Challenge B: on C1 and on C4 the model did *worse* than the bias baseline (about -0.06 bits/shot): it learned noise. C3 behaved (not cracked).
- Diagnosis: RANDU's structure in its raw stream is tiny. A plain count table over the previous 3 bits, built on the training part, guesses 50.06% on held-out (z = +4.9); os.urandom stays at 50%. The networks, trained with Adam (fixed step size whatever the gradient) and one pass, drowned that 0.06% edge in noise. Secondary controls stopped before wasting about 5 hours.
- Tuning on controls only (`code/ai/tune_controls.py`, `data/ai/tuning.log`): output layer started at exactly 50%, plain SGD (lr 0.1), more passes. 5 passes: RANDU held-out 50.04% (z = +3.2), os.urandom 50.01% (z = +0.5). The recipe works; it needs passes, not size.
- Method revised (still controls only, quantum data still closed): challenge A models `mlp16` (16 bits, 64 hidden), `mlp128` (128 bits, 64 hidden), `cnn` (1,024 bits, 32 channels); SGD lr 0.1, 10 fixed passes, no early stopping; cross tests on the full 100M bits for controls too. Challenge B: same optimizer, starts from the bias alone.
- New positive control for challenge B: RANDU cannot serve, its structure needs 3 bits at once and B's same-shot term looks at pairs. **C5, planted fake hardware**: C4 (Q1 bias) with three planted correlated pairs (10-11, 50-90 far apart, 120-121; second qubit copies the first with probability 0.005, the strength of ibm_fez's 32-33 pair) and qubit 70 repeating its previous shot with probability 0.003. Two independent instances C5a and C5b. Checked: measured r about 0.002 to 0.004 on 500k shots, as expected.
- Essential controls rerun with the revised method: log `data/ai/controls_essential_v2.log`.
- Revised method, essential controls (`data/ai/controls_essential_v2.log`): still failing. Challenge A, RANDU raw, mlp16 with SGD and 10 passes: held-out z = +1.6, other instance z = -0.9, not cracked. Challenge B: the model again loses about 0.04 bits/shot against the bias baseline on C5 and on C4. Cause: overfitting. About 190,000 parameters on 2M shots cost about 0.04 bits/shot, while the planted pairs are worth about 0.00005 bits/shot. The planted pair 50-90 did come out as the strongest learned weight, but buried in the loss.
- One more tuning try on controls: learning rate decayed linearly to 0 over 10 passes: RANDU held-out z = +0.1 (it was +3.2 with 5 passes at a constant rate). Neural network results on a 0.06% edge are unstable at this scale. Finding: on a home computer, a neural network does worse than a plain count table, and the fixed tests of the main experiment are more sensitive than it.
- Decision (Tote): replace the neural network by a **pattern-memory predictor** (an n-gram model: for each sequence of L bits it remembers which bit followed most often), challenge A only (challenge B dropped: the correlation map of v1.1 already does that job better), then move on to "before the bit". Code `code/ai/patterns.py`, L = 3, 4, 6, 8, 12, 16, 20, 24. Controls running: `data/ai/patterns_controls.log`.
- **"Before the bit" feasibility probe** (not part of any dataset, nothing analyzed): ibm_fez, account 4, job `dcb52do6hquc73a8j6e0`, 1,000 shots with `meas_type="kerneled"`. IBM returns the raw measurement signal: one complex number per shot per qubit (array 1000 × 156, complex128). Billed 2 s, account 4 has 598 s left. Size for a real job: 100,000 shots = 250 MB in complex128 (125 MB in complex64). Stored in `data/before_bit/probe/`.
- Pattern-memory predictor on controls (`data/ai/patterns_controls.log`): C1 RANDU raw cracked (L = 3 to 8, test part z up to +4.7, other instance up to +13.3); C3 and C2 never cracked. C1 extracted: other instance cracked up to z = +478 but not its own test part, because RANDU seed 3 = 3 times the seed-1 sequence (the two control instances are not independent). Protocol `PROTOCOL_AI_v1.0.md` rewritten for this method, waiting for Tote's validation before sealing.
- **AI protocol v1.0 validated by Tote and sealed.** SHA-256 `ef60cd7c1220697882c48c797b183be3d8ce96b4ced1dbab887fb75d56db6217`, submitted to four OpenTimestamps calendars at 14:35 (Bali time), proof `PROTOCOL_AI_v1.0.md.ots`, pending Bitcoin confirmation. Note: `npx opentimestamps` silently does nothing; the client is run as `node <npx cache>/opentimestamps/ots-cli.js`. Q1 and Q2 are opened only once the proof is anchored in a Bitcoin block, so the block time comes before any reading of the data.
- Tote leaves the quota split to me ("do your best"). Draft `PROTOCOL_FOLLOWUPS_v1.0.md` written for follow-ups 2 (two machines at once: 4 simultaneous pairs, kingston on account 3 and fez on account 4) and 3 (before the bit: all remaining quota on account 4, ibm_fez, each job = Z, X and H circuits with raw signal). Waiting for validation and seal before any collection.
- Background watcher: checks the AI proof every 10 min; runs the predictor on Q1 and Q2 only once `BitcoinBlockHeaderAttestation` appears in the proof (otherwise it stops after 8 h with the data closed). Log `data/ai/patterns_Q.log`.
- **Follow-ups protocol v1.0 validated by Tote and sealed.** SHA-256 in `PROTOCOL_FOLLOWUPS_v1.0.md.sha256`, submitted to OpenTimestamps at 14:55 (Bali time), pending Bitcoin confirmation. Collection starts only once the proof is anchored in a block.
- Analysis code for follow-ups 2 and 3 written before any data (`code/followups/analyze_followups.py`) and checked on simulated data (`selftest`): independent machines, no link (0 of 4 simultaneous pairs, 1 of 12 mismatched, the chance level allowed); a planted link r = 0.03 is found in 4 of 4 pairs. A true mixture passes test 3a on every qubit; 1% extra middle shots on one qubit and a readout noise shared by two qubits are caught, the shared noise only in the residuals (not in the bits). Implementation choices fixed now: template noise included in the 3a chi-square; residuals centered per qubit, job and cloud; leakage flags get a Fisher exact p value against the nearest of Z and X (first version flagged 3 of 20 qubits on perfect data, because Z and X leak almost never).

## 7 December 2026 (evening): AI follow-up on quantum data

- Both proofs anchored in Bitcoin, about 6.5 hours after submission (slower than the usual 1 to 2 hours): AI protocol in blocks 979129, 979132 and 979143; follow-ups protocol anchored at the same check (21:13 Bali time). The watcher opened Q1 and Q2 only after the AI proof showed a Bitcoin attestation.
- **Pattern-memory predictor on Q1 and Q2** (`data/ai/patterns_Q.log`, results `data/ai/patterns/Q1_extracted.json`, `Q2_extracted.json`; threshold z = 3.42, level 3.1e-4):

| L | trained Q1, Q1 test | trained Q1, **Q2** | trained Q2, Q2 test | trained Q2, **Q1** |
|---|---|---|---|---|
| 3 | 50.047% z=+3.7 * | 49.999% z=-0.3 | 50.030% z=+2.3 | 49.995% z=-0.9 |
| 4 | 50.048% z=+3.7 * | 49.998% z=-0.5 | 50.004% z=+0.3 | 49.998% z=-0.3 |
| 6 | 50.040% z=+3.2 | 49.998% z=-0.3 | 50.007% z=+0.5 | 49.994% z=-1.2 |
| 8 to 24 | all within z = -1.2 to +1.9 | all within -1.9 to +0.7 | all within -0.7 to +1.3 | all within -0.4 to +1.0 |

- Cross-machine: no predictor guesses the other machine better than 50%, in either direction (largest z = +1.0). **No anomaly; H0 kept.**
- Same machine: on Q1 (ibm_kingston), L = 3 and 4 are significant (z = +3.7): a **machine-specific pattern**. Checked against hardware (`code/diagnostics/ai_q1_without_flagged.py`): on Q1's extracted stream without the 18 qubits traced to hardware in v1.1, the pattern disappears (L = 3: z = +0.8; L = 4: z = -1.0; L = 6: z = -0.8). In the extracted stream, consecutive bits are neighbouring qubits of the same pair of shots, so crosstalk between neighbours (112-113 and the others) makes the next bit slightly predictable from the previous ones. It is the same hardware effect v1.1 found on Q1, rediscovered by the predictor without being told where to look.

## 7 December 2026 (night): follow-ups 2 and 3

- **Follow-up 2 collected** (two machines at once, `data/F2/`): 4 pairs of 100,000 shots, ibm_kingston on account 3 and ibm_fez on account 4, submitted back to back. IBM's reported start times differ by 0.07 s to 1.10 s within a pair (pair 2: 0.07 s). At 261 µs per shot, shot k of one machine therefore met shot k of the other about 300 to 4,200 shots apart in time. As fixed in the protocol, no realignment was made.
- **Follow-up 2 result** (`data/analysis/followups/F2.json`): S1 = 0 in all 4 simultaneous pairs (no entry of the 156 × 156 map beyond the Bonferroni threshold; strongest |z| from 3.9 to 4.3, threshold about 5.0). S2 p values 0.98, 0.20, 0.80, 0.80. Mismatched pairs: 0 of 12 linked. **No link between the two machines**, within the reach of this test (r about 0.001 per pair of qubits). Limit stated openly: the two jobs did not start at the same instant, so "same shot" means "same shot index", up to about 1 second apart.
- Follow-up 3, first attempt: refused by IBM before anything ran ("All pubs must have the same number of shots"); no quota used. Fixed without changing the protocol: each job sends Z (20,000), X (20,000), then H as 5 blocks of 20,000, which is exactly Z 20,000, X 20,000, H 100,000 in one job, in the protocol's order. The block order is saved in each job.json. Collection running.
- **Follow-up 3 collected** (`data/F3/`): 12 jobs on ibm_fez, account 4, each Z 20,000 + X 20,000 + H 100,000 shots of raw signal; 38 s billed per job, 30 s left on account 4. Job 9 (`dcbbr74o36ts73d5ff3g`) ran and was billed but its download broke (67 MB of 281 MB, connection dropped); it was downloaded again from IBM (`collect_followups.py recover`). Its saved calibration is the one at recovery time, not at submission (recorded in its job.json). Downloads now retry on failure. All SHA-256 checked.
- Analysis memory: the analysis as first written would have loaded about 5 GB; rewritten to read one job at a time, same computation, self-test unchanged.

### Follow-up 3 results (protocol sections 4.3 to 4.6, `data/analysis/followups/F3.json`, log `data/analysis_F3.log`)

- **3a (mixture test): 59 of 156 qubits depart** from "H shots = w × X shots + (1 - w) × Z shots" (level 0.01/156). Fitted w near 0.5 (median 0.506 on departing qubits). Middle zone (positions 0.3 to 0.7): +0.044% more H shots than the mixture on departing qubits, +0.008% on the others.
- **3b (third state): no significant leakage anomaly.** 46 qubits have an H leakage rate just outside the Z to X range, none significantly (Fisher test, 0.01/156): Z and X leak almost never, so the range is noise.
- **3c (what rounding erases): 583 links between qubits in the analog residuals, none of them visible in the bits**; 82 of them are chip neighbours, the rest are not (|z| from 4.9 to 65.7). Shot-to-shot memory in the analog residuals on 12 qubits (strongest: 90, z = 116; 75, z = 60). Expected from the protocol: shared readout lines and slow noise in the readout chain.

Diagnostics (descriptive, after the primary analysis; code in `code/diagnostics/f3_*.py`, output in `data/diagnostics/F3_*.txt`):
- Not drift within a job: the 0 and 1 clouds of H move by 0.2% to 0.3% of the 0-1 distance, the same in all 5 H blocks; test 3a on H block 1 alone (closest in time to Z and X) gives 36 departing qubits, block 5 alone 38. Not one odd job: 8 to 12 departing qubits in every single job.
- Shape of the departures (4 worst qubits): not extra shots in the middle, but differences **on the flanks of the clouds**. On qubits 85 and 44 the H clouds sit slightly closer to each other than the Z and X clouds; on 71 and 111 they are wider.
- Chip neighbours' states shift a qubit's analog position on only 15 of 352 directed chip edges: not the main cause.
- Any other qubit's state: the analog residual of 59 qubits depends significantly on the bits of the other qubits in the same shot (linear fit on all 155 others). **39 of these 59 are among the 59 qubits departing in 3a** (Fisher p = 2e-8).
- Likely mechanism, **not proven**: a qubit's readout signal shifts slightly with the states of the other qubits read at the same time (shared readout lines, multiplexed readout). In Z every other qubit is 0, in X every other qubit is 1, in H they are random, so the H clouds of such a qubit cannot match the Z and X clouds exactly. A correction attempt (removing the fitted linear effect of the others' bits from Z, X and H alike) did not remove the departures (71 qubits after correction): the linear fit is made on H shots, where about half the qubits read 1, and does not extrapolate to Z (all 0) and X (all 1). Inconclusive.
- **Status under protocol section 4.6:** the 3a departures are not yet traced to the hardware, so they are a **candidate**, to be tested again with a new protocol. A decisive design: reference circuits in which the *other* qubits are random (each qubit's own 0 or 1 template recorded while the rest of the chip is in random states, as in H). If the departures come from the other qubits' readout, they vanish; if not, they stay. On another machine, as section 4.6 requires.

## 7 December 2026 (late): check of the follow-up 3 candidate

- Tote: "we do it, this lead must be checked". Draft `PROTOCOL_READOUT_v1.0.md`: on ibm_kingston (account 3, 152 s), references recorded with the *other* qubits in random states (400 random strings x 100 shots per job, parametrized circuit), next to the usual Z and X references and the H circuit. Decision fixed in advance: H_readout supported if the departures vanish with random-background references; candidate kept if at least half remain.
- Code `code/followups/readout_check.py`, self-test on a simulated chip: with a shared-readout effect on 12 qubits, the usual test flags those 12 and the random-background test flags none (H_readout supported); with a true non-mixture on one qubit and no shared readout, both tests flag that qubit. Circuits built on ibm_kingston without sending anything; collection refuses to run before the Bitcoin anchor.
- **Readout protocol v1.0 validated by Tote and sealed** at 22:45 (Bali time), SHA-256 in `PROTOCOL_READOUT_v1.0.md.sha256`, pending Bitcoin confirmation. Collection starts automatically once anchored.

## 8 December 2026: readout check result (protocol `PROTOCOL_READOUT_v1.0.md`)

- Proof anchored in Bitcoin blocks 979177, 979179, 979190 and 979194. The overnight watcher was stopped by the PC (memory low) before it did anything: no data, no quota used. The proof was upgraded by hand in the morning and collection launched at 08:37 (Bali time) after Tote's go.
- **Collected** (`data/F3check/`): 3 jobs on ibm_kingston, account 3 (`dcbl2s4aia7s73et4b20`, `dcbl4lo6hquc73a99eeg`, `dcbl6186hquc73a99ggg`), each Z 20,000 + X 20,000 + R 40,000 (random background) + H 60,000 shots of raw signal; 42 s billed per job, 26 s left on account 3. All SHA-256 checked.
- **T_same (replication on kingston): 33 of 156 qubits depart** from the Z/X mixture: the follow-up 3 departure shows on a second machine.
- **T_random (the check): 2 of 156 qubits depart** (129 and 147) once the 0 and 1 references are recorded with the other qubits random.
- **Verdict (rule fixed in advance, 2 <= max(2, 0.2 x 33)): H_readout supported.** The departures of follow-up 3 come from the readout of the other qubits (shared, multiplexed readout lines), not from the H shots themselves. Quantum shots behave as a mixture of 0 and 1 outcomes once the readout context is matched.
- What remains, reported as the protocol requires: qubit 129, chi-square 100 for 40 degrees of freedom (103 with Z/X references, so not changed by the check), middle-zone excess -0.02%. Qubit 147, chi-square 425 for 36 (5,661 with Z/X references), middle-zone excess down from +1.5% to +0.02%: most of its departure is explained, a residue stays on its flanks. Neither shows extra shots between 0 and 1.
- Status: the follow-up 3 candidate is closed, traced to the hardware.

## 8 December 2026: intention test

- Tote's idea: test the spiritual claim that intention can influence chance. Discussed and decided by Tote: the request is always "a maximum of 1s"; what varies is the tone of the sentence (positive, neutral, negative); the sentence is written into the job by Tote himself at launch; the inner state is not prescribed nor measured. Before the protocol, the job to job drift of the proportion of 1s was measured on the already analyzed Q1 and Q2 data: about 6 times the pure chance spread, smaller on fez (consecutive jobs differ by 0.023 percentage points, 0.051 on kingston); hence back to back triplets in random order on ibm_fez.
- **`PROTOCOL_INTENTION_v1.0.md` validated by Tote and sealed** (SHA-256 817e708128d6d30585ba0f70a0d686e8d482d92cb21cc9166c33b76f0e9e04c5), pending Bitcoin confirmation. Needs new IBM accounts (Tote creates them); accounts 2 and 4 are below the 60 s margin.
- Code `code/intention/intention.py`: one session = one triplet, order drawn by `os.urandom` and logged before the first job, the script refuses any sentence other than the condition's, no proportion of 1s printed during collection. Self-test on simulated drifting jobs: without effect, 0.5% of 200 experiments below p = 0.01 (expected 1%); a planted difference of 0.05 percentage points is detected in 90% of 50. Circuit built on ibm_fez without sending anything.

## 8 December 2026 (midday): intention test, session 0

- Proof of `PROTOCOL_INTENTION_v1.0.md` complete: anchored in Bitcoin block 979233 (the local .ots file had not been upgraded yet).
- Account 5 created by Tote: 600 s of quota.
- Session 0 (triplet 0) on ibm_fez, account 5, order drawn by the computer: negative, neutral, positive. Jobs `dcbon04o36ts73d636u0` (negative), `dcboo0kaia7s73etb040` (neutral), `dcbor2saia7s73etb6u0` (positive), about 33 s each. No result shown.
- **Deviation, reported openly:** the session ran from Claude's terminal, and the sentences were relayed from Tote's chat messages into the script. Negative: Tote first wrote "je veux un maximum de 1 mais je doute que cela ne fonctionne", then asked Claude to send the sealed sentence. Neutral: Tote wrote "un maximum de 1", and Claude sent the sealed sentence. Positive: typed by Tote word for word (the final full stop added by Claude, because the script's check counts it). The 6 minute gap between neutral and positive comes from this relay.
- From session 1 on, by Tote's decision ("whether I paste the sentence or Claude sends it changes nothing, it is not the point of the experiment"), Claude's script sends each sealed sentence itself, in the order drawn by the computer. Deviation from section 3 of the protocol ("the author types one sentence himself"), reported openly.
- Sessions 1 to 5 collected on account 5 (orders drawn by the computer: neutral/positive/negative, positive/negative/neutral, negative/positive/neutral, neutral/negative/positive, neutral/negative/positive), 15 jobs, all finished; 96 s left on account 5. Total so far: 6 triplets of 12. No result looked at.

## 8 to 9 December 2026: sessions 6 to 11 (account 6)

- Account 6 created by Tote: 600 s. Sessions 6, 7 and 8 collected without incident.
- Session 9 (order positive, neutral, negative): positive saved; neutral `dcc1adcaia7s73etsapg` sent at 14:33 UTC, then the session script stopped on an IBM "401 invalid credentials" while polling (transient: the key worked again right after). The job waited in the ibm_fez queue and ran at 18:47 UTC, more than 4 hours after the positive job. A recovery script (same saving code, status polling with retries) saved it the next day, with the calibration taken at recovery time, and sent the negative job. A first recovery attempt was stopped by the PC (memory low) before anything was saved.
- **Deviation, reported openly:** in session 9 the three jobs did not run back to back as section 3 intends. Kept, by Tote's decision, because no job failed (section 4 excludes a triplet only on failure); the analysis will also be reported without session 9.
- Session 9 completed (neutral saved, negative `dcc8utg290vc7394urh0` sent and saved). Sessions 10 and 11 collected without incident. **Collection complete: 12 of 12 triplets, 36 jobs.** 96 s left on accounts 5 and 6. No result looked at yet.

## 9 December 2026: intention test result (protocol section 5, `data/analysis/intention/`)

- Mean proportion of 1s over 12 triplets: positive 50.4521%, neutral 50.4367%, negative 50.4556%.
- **Primary test, positive minus negative: -0.0035 percentage points, p = 0.83. No effect of the tone of the request, within the reach of the test** (a difference of 0.05 points would have been found 9 times out of 10).
- Secondary: positive minus neutral +0.015 points (p = 0.33), neutral minus negative -0.019 points (p = 0.22). Order positive > neutral > negative in 2 of 12 triplets (chance: 2 of 12). No qubit below 0.01/156.
- Without the triplets with a calibration change (0 and 9, which includes the delayed session 9): -0.0076 points, p = 0.71. Same verdict.

## 9 December 2026: publication, then the repeats test

- Repository made public (github.com/Ftote/matrix-experiment), with a README, MIT license for the code and CC BY 4.0 for protocols, journal and data. History checked first: no key, no personal data; the six sealed protocols still match their SHA-256.
- Data published on Zenodo: DOI 10.5281/zenodo.24989823 (raw IBM data of every study, controls, results, code snapshot; 10 files, 4.4 GB, md5 checked; local paths in logs replaced by ~).
- New angle chosen by Tote: search for repeats ("the seed"). `PROTOCOL_REPEATS_v1.0.md` drafted and validated. Before sealing, the reach stated in the first draft was found wrong and corrected: a small state generator that runs once without completing its cycle creates no repeat, so the test detects a short cycle and a small pool of seeds, not a small state. Code `code/repeats/repeats.py`; checked on planted repeats (found exactly), then the five controls of section 5.4 on 14,976 generated streams of 25,000 bits (`data/analysis_repeats_controls.log`): os.urandom H0 kept (C/E from 0.90 to 1.06); short cycle detected (69,229 repeats at L = 64, 0.002 expected); seed pool detected (1,439 at L = 64); Java's generator and Mersenne Twister not detected, as stated. No quantum data read.
- **Protocol sealed** (SHA-256 95c2c7f1...dbf0b), pending Bitcoin confirmation. The count on quantum data runs only after the anchor.

## 9 December 2026: the cost test

- Tote, stepping back: "we search along the walls of the trap, the exit is a small space in the middle". All earlier tests asked the universe easy questions (a coin toss is cheap to simulate) and looked for a badly coded random generator. A well made simulation would fail, if anywhere, where computing is expensive.
- Idea: on IBM chips rz is a software frame change, not a pulse. Circuits differing only in rz angles send the same pulses but reach states of very different cost for a classical simulator: A (0/1 states, no entanglement), C (Clifford, entangled, cheap with stabilizer shortcuts), B (generic, entangled, costly). Each runs forward then backward; the ideal outcome is all zeros.
- Checked before the protocol, sending nothing: all three types return to all zeros in exact simulation; compiled for ibm_fez at optimization level 0, the three types contain identical non rz instructions (60 circuits checked). Middle entanglement at d = 4, n = 8: A 0 bits, C 2 bits, B about 1 bit, so two comparisons test two kinds of saving.
- Code `code/cost/` (circuits, collection, analysis). Self-test on simulated chips with realistic local noise, 1,600 shots: no saving, 0 of 40 flagged; a saving of 0.01 in ln F per qubit beyond 16 for B, 19 of 20; half of it, 9 of 20.
- **`PROTOCOL_COST_v1.0.md` validated by Tote and sealed** (SHA-256 in `.sha256`), pending Bitcoin confirmation. Collection: two jobs, accounts 5 and 6.

## 9 December 2026 (evening): anchors, collection

- Both proofs (repeats and cost) anchored in Bitcoin blocks 979360, 979361, 979364 and 979382, upgraded by hand at 18:29 (Bali time). Cost collection (account 5 part 1, account 6 part 2) and the repeats count on quantum data launched right after, on Tote's go.

### Repeats test result (`data/analysis/repeats/quantum_extracted.json`, log `data/analysis_repeats_quantum.log`)

- 14,976 streams (96 jobs x 156 qubits), 373,665,184 extracted bits. C(L)/E(L) from 0.78 to 1.02 for L = 32 to 52; 0 repeats at L = 56, 60, 64 (0.48, 0.03, 0.002 expected). p(48) = 0.86, p(56) = p(64) = 1. **H0 kept: no excess of repeats.** No short cycle, no small pool of seeds, within the reach stated in section 2. The quantum curve is indistinguishable from os.urandom's.

### Cost test

- Both jobs ran (`dccirdso4aoc73fg4s20` account 5, `dccis0qhqbjc73ach6u0` account 6; 27 s billed each) but the save step failed: the result register is named "c", not "meas" as in the earlier circuits. Fixed (`save_part`), and both results downloaded again from IBM (`cost.py recover`), calibration taken at recovery time. The 120 circuits stored by IBM were checked identical, instruction by instruction, to the circuits rebuilt from `design.json`.
- **Primary analysis (section 5): 1 flag of 8 → candidate.** Cost comparison, d = 6, n = 32: R_B = ln F_B - ln F_C = 0.28, below the line extrapolated from n = 4, 8, 16 (1.05), bootstrap p = 0.0005 (level 0.00125). The 3 other usable checks are not flagged (entanglement d = 2, n = 32: p = 0.0046). n = 64 is out of reach in every comparison (F below 1% for C).
- Traced at once (section 6.4, `code/diagnostics/cost_trace.py`, `data/diagnostics/cost_trace.txt`): the line was the longest path from qubit 0 and was **not** cleaned of faulty qubits, a design mistake. Positions 8 to 15 contain the cz 27-28 with a 9.9% error (typical: 0.2%) and qubit 11 with a 45% readout error. The success of every type drops sharply when n goes from 8 to 16, as those positions enter the circuit, so the line fitted on n = 4, 8, 16 is made steep by the hardware and the n = 32 point falls below it. Qubit by qubit, the most failing positions at n = 32 are 8, 9, 10, 11 and 15 for every type.
- Direction: at every size and depth B succeeds **more** often than C (ln F_B/F_C from +0.04 to +2.2), the opposite of a simulator saving on generic (non Clifford) states; the difference itself is a known physical effect (errors spread differently in Clifford mirror circuits).
- **Status: candidate explained by the hardware (one faulty stretch of the line).** Not an anomaly. A clean test needs a line that avoids faulty qubits and couplers, chosen from the calibration before collection: a new protocol version.
- Tote: redo it cleanly. `PROTOCOL_COST_v1.1.md`: line cleaned with the calibration (readout error <= 5%, cz error <= 1%; 47 qubits on 9 December, 25 with 3%), sizes 4 to 40, 1,000 shots, two jobs of about 25 s on accounts 5 and 6 (69 s left each; sent only if the account holds at least 50 s). Code `code/cost/cost_v11.py`; self-test: no saving 0 of 40 flagged; a saving of 0.02 in ln F per qubit beyond 16, 20 of 20; 0.01, 11 of 20; 0.005, 0 of 20. Compile check: 84 circuits, identical pulses across types. **Validated by Tote and sealed**, pending Bitcoin confirmation.

## 9 December 2026 (night): cost test v1.1

- `PROTOCOL_COST_v1.1.md.ots` anchored in Bitcoin block 979420 (checked 21:38 Bali time). Collection launched right after, on Tote's earlier go: `dcclk0vtgevs73f13oeg` (account 5, part 1) and `dcclkfntgevs73f13p0g` (account 6, part 2), 84 circuits each, 1,000 shots, about 24 s billed each; 45 s left on both accounts. (Cosmetic: `job.json` still carries the label "cost v1.0"; the data folder, code and design are v1.1.)
- **Primary analysis (section 5, `data/analysis_cost_v1.1.log`): 2 flags of 12 → candidate.** Both on the cost comparison at d = 2: n = 24 (R_B = 0.22 vs line 0.44, p = 0.0001) and n = 40 (0.34 vs 0.73, p = 0.0001). Entanglement comparison: nothing flagged (p = 1 everywhere). Cost comparison at d = 6: not flagged (p = 0.05 to 0.18).
- Traced (section 6, `code/diagnostics/cost_v11_trace.py`, `data/diagnostics/cost_v11_trace.txt`):
  - Direction: B (expensive) succeeds **more** often than C (cheap) at every size and depth, R_B from 0.00 to +0.48, and R_B does not shrink with size (d = 2: 0.25 at n = 16, 0.34 at n = 40). A simulator saving on costly states would make B lose ground as n grows; it does not.
  - Shape: at d = 2, R_B jumps from +0.03 (n = 4) to +0.19 (n = 8) and +0.26 (n = 12), then stays flat. The straight line fitted on n = 4 to 16 follows that jump and rises steeply; the flat points at 24 to 40 then fall under it. The bend is already inside the fit window (n = 16 sits below the line), so it is not a large-size effect.
  - Where: at n = 40, d = 2, the largest single C minus B excess is position 4 (qubit 38, +0.11 error rate), which enters the circuit at n = 8, exactly where the jump happens. Section 6.4 case: one qubit explains the shape.
  - Drift: both jobs show the same curve (d = 2, n = 40: +0.36 and +0.33).
- **Status: candidate explained by the hardware (one qubit bending the fitted trend, plus the known Clifford vs generic difference in coherent error buildup).** Not an anomaly. Two runs of the cost test, two lines, same outcome: the expensive states are never handled worse than the cheap ones.

## 9 December 2026 (night): time test, sealed

- Angle 2 (other random sources) set aside for now: the old ANU endpoint no longer answers and the new one needs a key; the NIST beacon value is a SHA-512 output, which would erase any trace of the physical source. Planned instead: a simultaneity test with ANU once Tote has a key.
- Angle 3, randomness and time: a hidden clock would show as a periodic change of the probability of 1 inside the jobs. `PROTOCOL_TIME_v1.0.md`, code `code/time/timeclock.py`. Spectrum of raw bits from 0.5 to 1,914 Hz on Q1 (ibm_kingston, discovery) and Q2 (ibm_fez, replication), known hardware lines (60 Hz and aliases, pulse tube, control sequence, single qubits) sorted out by rules fixed in advance. Before sealing, only metadata of Q1 and Q2 were read (shot counts, execution times, array shapes); no spectrum of quantum data was computed.
- Self-test on simulated chips (`data/analysis_time_selftest.log`): no clock, 0 of 10 with an unexplained flag (60 Hz line found and labelled 10 of 10); a clock of plus or minus 0.2% on every qubit, 10 of 10; 0.1%, 6 of 10; 0.07%, 0 of 10; 0.2% on 10% of the qubits, 0 of 10.
- **Validated by Tote and sealed** (SHA-256 087528cd…2497), pending Bitcoin confirmation.
- IBM account 7 added (600 s, sees ibm_fez, ibm_kingston and ibm_marrakesh).

## 10 December 2026: time test result

- `PROTOCOL_TIME_v1.0.md.ots` anchored in Bitcoin block 979441 (checked 08:14 Bali time); analysis run right after. First run computed the spectra but failed while saving (a 32 bit float the JSON writer refused); fixed with a cast in `timeclock.py`, no change of method, and run again.
- **Result (`data/analysis/time/result.json`, `data/analysis_time.log`): H0 kept, no unexplained clock.**
  - Q1 (ibm_kingston): 12 flags of about 50,000 frequencies (threshold z = 5.07, robust sigma 0.0156, close to the 1/sqrt(4,056) of pure randomness). 3 lie in the pulse tube band (2.30, 2.72, 5.48 Hz). 9 have no known cause, but every one of the 12 is carried by 5 qubits or fewer (share of the excess 0.91 to 1.16), so each is local hardware. Only one replicates in time on Q2 (2.72 Hz, z = 8.9 on fez): pulse tube band, and local too.
  - Q2 (ibm_fez), scanned on its own (decides nothing): 18 flags, the strongest at 880.4 Hz (z = 44). Descriptive check (`data/diagnostics/time_q2_where.txt`): the 5 strongest Q2 flags are each carried by 5 qubits or fewer too.
  - No 60 Hz line on either machine, and no peak shared across the chip.
- Reading: the chips have narrow rhythms, but each belongs to a handful of qubits and differs from one machine to the other: defects of individual qubits, not a clock of the whole system. A clock moving the odds of the whole chip by about 0.1 to 0.2% would have been seen.

## 10 December 2026: Bell test, sealed

- Angle 4, Bell / CHSH: does entanglement have exactly the quantum shape? T1, S above the Tsirelson bound 2.828; T2, a leak (one side's odds moving with the other side's setting) larger in entangled pairs than in non entangled control pairs. `PROTOCOL_BELL_v1.0.md`, code `code/bell/bell.py`. Machine ibm_marrakesh (new to the experiment), account 7, 24 clean isolated pairs in parallel, 8 circuits, two parts of 20,000 shots.
- Before sealing: the first control circuit (Alice on X, Bob on Z) did not give 50/50 in every setting; the simulated self-test flagged leaks that were not there (22 of 50). Replaced by both control qubits on the Y axis (50/50 in every setting). Exact simulation: S = 2.8284 for entangled pairs, 0 for the control, every single side 50/50. Self-test (`data/analysis_bell_selftest.log`): no false flag with crosstalk up to 2%; a leak of 0.2% seen 32 of 50; T1 sees only an excess above about 20% on realistic pairs (losses hide smaller ones).
- **Validated by Tote and sealed**, pending Bitcoin confirmation.

## 10 December 2026: Bell test result

- `PROTOCOL_BELL_v1.0.md.ots` anchored in Bitcoin block 979490 (checked 10:44 Bali time). Collection right after on ibm_marrakesh, account 7: `dcd14kahqbjc73ad8oug` (part 1) and `dcd15bqhqbjc73ad8q3g` (part 2, 13 min in queue), 8 circuits x 20,000 shots each on 24 pairs; 510 s left on account 7.
- **Result (`data/analysis/bell/result.json`, `data/analysis_bell.log`): H0 kept, quantum as expected.**
  - Chain works: pooled S = 2.602 +- 0.0015, far above the classical limit 2 (23 of 24 pairs above 2.4; one pair, qubits 17 and 27, at 1.75: a poor pair, reported, no effect on the decision).
  - T1: every pair below the Tsirelson bound 2.828 (highest 2.745); pooled z = -146, highest pair z = -11.5 (level +3.39). Nothing above quantum.
  - T2: the four leak tests, entangled minus control, are all within 1 standard error of zero (excess -0.10% to +0.08%, z from -0.97 to +0.81; level 3.58). Raw shifts in both kinds of circuit are about 0.1%, the crosstalk scale, and equal between entangled and control pairs.
- Reading: entanglement on a fresh machine has exactly the quantum shape, as strong as the hardware losses allow and silent: no leak down to about 0.2 to 0.3% of the odds.

## 10 December 2026: simultaneity test (IBM x ANU), sealed

- ANU key obtained by Tote (free plan: 100 requests a month, 1 per second), stored in `secret/`. Requests used before sealing: up to 2 refused while the plan was activating, 1 of 4 numbers to check the key, 1 full size request (1,024 x 160 bits) to learn the request size (`data/anu_probe/`, not used in the test).
- `PROTOCOL_SIMUL_v1.0.md`, code `code/anu/simul.py`: one IBM job with ANU requests once a second during it; agreement of IBM and ANU bits at lags within 2 s compared to lags of 5 s or more. Run 1 ibm_fez (account 5), run 2 ibm_kingston (account 6).
- Design change before sealing: the first statistic pooled all lags within 2 s and diluted a link at one lag (a 0.2% link seen 7 of 20); replaced by a scan of the 9 lags with Bonferroni. Self-test (`data/analysis_simul_selftest.log`): no link, 0 of 40 flagged; 0.2% link, 16 of 20 (17 of 20 with the timing off by 1.5 s); 0.1%, 3 of 20.
- **Validated by Tote and sealed**, pending Bitcoin confirmation.

## 10 December 2026: eraser test, sealed

- Angle 5, delayed choice quantum eraser: does a signal recorded before a later quantum coin decides "erase" or "read the mark" depend on that coin? `PROTOCOL_ERASER_v1.0.md`, code `code/eraser/eraser.py`, ibm_marrakesh, 12 triples, dynamic circuit (the chip decides the erasure at run time from the coin).
- Exact simulation: recorded signal at 0.5 for both choices at every phase; fringes complete once sorted by the erased witness. Pilot (account 3, `dcd1uqo290vc7396cppg`, 1,000 shots, 2 s billed, data not analyzed): 0.28 ms per shot. Collection fixed at 2 parts x 16 circuits x 4,000 shots, accounts 2 and 1 (account 7 kept). Self-test (`data/analysis_eraser_selftest.log`): no leak, 0 of 40; leak 1%, 20 of 20; 0.5%, 12 of 20.
- **Validated by Tote and sealed**, pending Bitcoin confirmation.

## 10 December 2026: simultaneity test, run 1, timing problem

- `PROTOCOL_SIMUL_v1.0.md.ots` anchored in Bitcoin block 979500. Run 1 launched at 12:27 Bali time on ibm_fez (account 5): job `dcd2kfco4aoc73fgubc0`, 34 min in queue, reported RUNNING at 05:01:03 UTC and DONE at 05:07:04 UTC. 40 ANU requests were made from 05:01:04 to 05:02:15 UTC (about 1.8 s apart, the API answering in about 1.5 s). IBM quota left on account 5: 17 s.
- Problem: IBM did not return the execution window of the shots (no `execution_spans` in the result metadata), and the job stayed RUNNING for 6 minutes for 26 s of shots. The protocol's fallback places the shots from the start time; here the shots could lie anywhere in those 6 minutes, so whether they overlap the 71 s of ANU requests cannot be known. Run 2 is held; nothing has been analyzed.
- **Closed as inconclusive** (section 5.2 of the protocol: the overlap of the ANU requests with the IBM shots cannot be established). The free IBM plan does not report when the shots run inside the job's running window, so a test at the scale of one second is not feasible with it. Run 1 data kept as collected and not analyzed; run 2 not sent (account 6 quota and about 55 ANU requests left).

## 10 December 2026 (evening): eraser test, collection

- `PROTOCOL_ERASER_v1.0.md.ots` anchored in Bitcoin block 979506 (checked 19:34 Bali time). Collection launched right after, on Tote's earlier go.
- Part 1, account 2, ibm_marrakesh: `dcd8t2ahqbjc73adlj5g`, 16 circuits x 4,000 shots, 5 min RUNNING, 20 s billed; 20 s left on account 2.
- Part 2, account 1, ibm_marrakesh: `dcd8vmso4aoc73fh96ng`, 11 min RUNNING, 20 s billed; 15 s left on account 1.
- **Result (`data/analysis_eraser.log`): H0 kept, the past does not know the later choice.**
  - Chain works: once sorted by the erased witness, the fringes come back (visibility 0.77 in the marked circuits; 0.001 in the control, as designed).
  - T1, the recorded signal against the later coin: mean shift +0.18% (z = 1.60) and fringe shift +0.21% (z = 1.33) in the marked circuits; control +0.12% (z = 1.44) and -0.03% (z = -0.34). All under the level z = 2.81. Not flagged.
- Reading: on a real chip, the delayed choice to erase or keep the mark leaves no trace on the signal recorded before it, down to about 0.5% of the odds (self-test sensitivity). All five angles of 9 December are now closed: no anomaly.
