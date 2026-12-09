# Does quantum randomness tick? Searching for a hidden clock

**Experiment protocol, time test, version 1.0**
Author: Tote
Date: 9 December 2026

Status: draft, to be validated by the author. Once validated it is timestamped in Bitcoin; the spectra of quantum data are computed only after the proof is anchored in a Bitcoin block. The controls of section 5.3 are run before sealing, on simulated chips only. Any change after that creates a new version.

---

## 1. Background

A simulation runs on a clock: it updates its state step by step, refreshes, recomputes. If quantum outcomes were produced by such a machine, its rhythm could leak into them as a tiny periodic pattern: the chance of reading 1 would rise and fall at a fixed frequency.

Real hardware has rhythms too, and they are known: the power grid (60 Hz in the United States, where the IBM chips are), the pulse tube cryocooler that keeps the chip cold (around 1 Hz), and the control electronics that repeat patterns every few shots. This test looks for every periodicity in the shots, then removes those explained by known hardware. What remains, if it is spread over the chip and comes back on a second machine, is the candidate.

Time of day was already tested in the main protocol (v1.1, correlation map), with nothing found. This test looks at a much finer scale: from 0.5 Hz to about 1,900 Hz, inside each job.

The data already exists (Q1 and Q2) and was analyzed by other tests, but no spectrum has ever been computed on it. This protocol fixes the method, the thresholds and the decision before that.

## 2. Question and hypotheses

**Question.** Does the probability of reading 1 oscillate at a fixed frequency, beyond what known hardware explains?

**H0.** No: apart from known hardware lines, the spectrum of the shots is flat (white noise).

**H1.** Yes: a peak stands out at a frequency that no known hardware explains, is spread over many qubits, and comes back on a second machine at the same frequency in hertz.

## 3. Data

- **Q1** (discovery): 26 jobs on ibm_kingston, 6 December 2026, 100,000 shots each on 156 qubits, one shot every 261.19 microseconds (from the execution time reported by IBM divided by the shots). 4,056 streams of 100,000 bits.
- **Q2** (replication): 26 jobs on ibm_fez, 7 December 2026, same circuit and size, one shot every 258.55 microseconds.
- Raw bits (`bits.npy`, before extraction), because extraction (von Neumann) would erase a slow change of the probability of 1, which is exactly what is searched.
- The shots are taken in the order IBM returns them, assumed to be the order of execution. If they are not, a periodicity is scrambled and the test sees nothing (a limit, not a false positive).
- No new quantum data and no IBM quota are needed.

## 4. Method

For each stream (one qubit in one job), the bits minus their mean are transformed (Fourier), and the power at each frequency is divided by its value for pure randomness, so that every frequency is worth 1 on average under H0. The powers are averaged over the 4,056 streams of a dataset: a periodicity shared by many qubits adds up, the randomness averages out.

The spectrum is compared to its own local level (running median over 201 frequencies, about 7.7 Hz), which absorbs slow, broad features. The distance to that level is expressed in robust standard deviations (z).

**Band tested:** 0.5 Hz to just below 1,914 Hz (half the shot rate), about 50,000 frequencies, 0.038 Hz apart. Below 0.5 Hz, slow calibration drift dominates and is not tested.

## 5. Decision

### 5.1 Primary test (Q1)

A frequency is **flagged** when z exceeds the threshold giving a 1% chance of any flag in the whole band under H0 (Bonferroni, one sided: z of about 5.07 for 50,000 frequencies).

### 5.2 Sorting each flag (fixed before the data)

1. **Known cause.** The flag matches, within 0.1 Hz:
   - a harmonic of 60 Hz, or its alias (a frequency above half the shot rate folds back into the band);
   - the pulse tube band, 0.8 to 4.8 Hz (fundamental to 3rd harmonic). A higher harmonic counts only if its fundamental also stands out (z above 3);
   - a pattern repeating every 2, 3, 4, 5, 6, 8 or 10 shots (control electronics).
2. **Replication on Q2,** in two ways, within 1 frequency step:
   - same frequency in hertz with z above 3: a rhythm in **time**;
   - same frequency in shots (same bin) with z above 3: a rhythm of the **control sequence**, which counts as hardware.

   The two machines have different shot periods, so the two kinds land at different places.
3. **Where.** For the 20 strongest flags, the excess power is broken down by qubit. If 5 qubits carry half of it or more, the cause is local (a faulty qubit or coupler), which counts as hardware.

**H0 kept** if no flag passes all three: unknown cause, replicated in time on Q2, spread over the chip.
**Candidate** otherwise. It is then reported with its frequency and size. It becomes an anomaly only if a new protocol on new data (another machine or another day, sealed in advance) finds it at the same frequency.

Q2 is also scanned on its own, and its flags are reported, but they decide nothing.

### 5.3 Reach, checked on simulated chips before the data

`timeclock.py selftest`: the same pipeline on simulated datasets of the same size (4,056 streams of 100,000 shots), with qubit biases spread like real ones (50% plus or minus 1%), a slow drift shared by all qubits, and a 60 Hz line.

- No clock: 0 of 10 datasets have an unexplained flag; the 60 Hz line is found and labelled in 10 of 10.
- A clock modulating the probability of 1 by plus or minus 0.2% on every qubit: found 10 times of 10; 0.1%: 6 of 10; 0.07%: 0 of 10. Plus or minus 0.2% on only 10% of the qubits: 0 of 10.

So the test sees a clock shared by the whole chip that moves the odds by about 0.1 to 0.2%. A clock touching only a few qubits needs to be stronger. A smaller rhythm, or one whose frequency drifts during a job (it then spreads over many frequencies), goes unseen.

## 6. Explanations to rule out before calling anything an anomaly

1. Power grid and its aliases, cryocooler, control electronics (section 5.2).
2. A single qubit or coupler (section 5.2, point 3).
3. Shared facility: both machines are in the same IBM building, so a rhythm of the building (ventilation, a pump, a shared clock) would replicate in time on both. A candidate is therefore checked against the frequencies of shared equipment when they can be found, and a new protocol on a machine in another place is needed before calling it an anomaly.
4. Readout of the previous shot (known, section v1.1): it acts at a lag of one shot, i.e. at the highest frequencies; it shows as a slope near 1,914 Hz, not a narrow peak.

## 7. Publication

Code (`code/time/timeclock.py`), spectra (`data/analysis/time/`), results and this protocol go into the repository of the experiment. Results are published whatever they show.
