# Is entanglement exactly as strong as quantum mechanics says? A Bell test

**Experiment protocol, Bell test (CHSH), version 1.0**
Author: Tote
Date: 10 December 2026

Status: draft, to be validated by the author. Once validated it is timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. The controls of section 5.4 were run before sealing, on simulated pairs only. Any change after that creates a new version.

---

## 1. Background

Two entangled qubits give correlated results, more correlated than any hidden classical mechanism allows. The CHSH game measures this with one number, S. A classical world gives at most 2. Quantum mechanics gives at most 2√2 = 2.828 (the Tsirelson bound), never more. And whatever one side measures, the other side's own odds must not change: entanglement correlates, it never sends a message (no signalling).

A simulator that produces these correlations must compute both sides together. Two kinds of shortcut or bug would show:

1. **Too strong:** S above 2.828. Quantum mechanics forbids it; a simulator built on a simpler rule ("make the two answers agree as often as possible") would not.
2. **Leaking:** one side's odds change with the other side's setting. Quantum mechanics forbids it; a simulator that computes the pair as one object could leak.

On a chip, the two qubits sit next to each other, so this is not a loophole free Bell test and was never meant to be: the question is not whether the world is local, but whether the numbers have exactly the quantum shape. Hardware can mimic a leak (crosstalk: driving one qubit nudges its neighbour), so every leak is compared to the same leak measured on pairs that are **not** entangled.

## 2. Question and hypotheses

**H0.** S is at most 2.828, and the setting of one side shifts the other side's odds no more in entangled pairs than in non entangled pairs.

**H1.** S above 2.828 (T1), or an extra shift in entangled pairs only (T2).

## 3. Circuits

- **Machine:** ibm_marrakesh (never used in this experiment), account 7 (600 s, unused).
- **Pairs:** up to 24 couplers chosen from the calibration at collection time: both qubits with readout error at most 3%, cz error at most 1%, lowest cz error first, and no qubit of a kept pair next to a qubit of another kept pair. On 10 December this gives 24 pairs. All pairs run in parallel in every circuit.
- **Entangled circuits:** (|00> + |11>)/√2 on each pair, then each side measures along an axis of the X Z plane: Alice at a = 0 or a' = 90°, Bob at b = 45° or b' = -45°. 4 circuits. Ideal: S = E(a,b) + E(a,b') + E(a',b) - E(a',b') = 2.828, every single side 50/50 (checked in exact simulation).
- **Control circuits:** the same measurements on non entangled pairs, both qubits on the Y axis, so every single side is 50/50 too, like the entangled pairs, and nothing is correlated (S = 0, checked). 4 circuits.
- Compiled at optimization level 1, fixed seed.

## 4. Collection

Two jobs (parts) on account 7, 8 circuits x 20,000 shots each; part 2 in reverse order (drift). About 40 to 50 s each. A part is sent only if the account holds at least 150 s. Data in `data/bell_v1.0/`, raw shots and calibration kept.

## 5. Decision

The counts of the two parts are added. For each pair, E is (same results minus different results) / shots, and S follows. Pooled S is the mean over pairs. Tests: T1 pooled, T1 for each pair, T2 four comparisons, so 1 + P + 4 tests (29 with 24 pairs), level 0.01 in all (Bonferroni).

### 5.1 Check that the chain works

Pooled S must exceed 2 by more than 3 standard errors. If not, the test is inconclusive (the hardware is too noisy to say anything), and that is reported.

### 5.2 T1, too strong

Flag if pooled S, or the S of any pair, is above 2.828 beyond the level (one sided). Raw counts only: no correction of readout errors, which would add a model.

### 5.3 T2, leaking

Four shifts: Alice's chance of 1 at a when Bob goes from b to b'; the same at a'; Bob's at b when Alice goes from a to a'; the same at b'. For each, the shift in entangled pairs minus the shift in control pairs, averaged over pairs. Flag if any differs from 0 beyond the level (two sided).

**H0 kept** if neither T1 nor T2 flags. **Candidate** otherwise: traced to the hardware first (section 6), then called an anomaly only if it replicates under a new sealed protocol on another machine.

### 5.4 Reach, checked on simulated pairs before the data (`bell.py selftest`, 50 runs each)

Realistic pairs: visibility 0.85, readout errors around 2%, a crosstalk that shifts the far side's odds by 0.3% in both kinds of circuit.

| Case | T1 flagged | T2 flagged |
|---|---|---|
| No anomaly, crosstalk 0.3% | 0/50 | 0/50 |
| No anomaly, crosstalk 2% | 0/50 | 0/50 |
| Leak in entangled pairs only, 0.2% | 0/50 | 32/50 |
| Leak 0.1% | 0/50 | 3/50 |
| Ideal pairs (no noise at all), no anomaly | 1/50 | 0/50 |
| Ideal pairs, correlations 0.3% above quantum | 49/50 | 0/50 |
| Realistic pairs, correlations 10% above quantum | 0/50 | 0/50 |
| Realistic pairs, correlations 20% above quantum | 19/50 | 0/50 |

So T2 sees a leak of about 0.2 to 0.3% in the odds, even under crosstalk ten times larger. T1 is limited by the hardware: noise and readout errors lower S, so a world slightly stronger than quantum would be hidden under the losses. Only an excess bigger than the losses (about 20%) shows. Flagging T1 on this chip would therefore be a very loud signal.

## 6. Explanations to rule out before calling anything an anomaly

1. **Crosstalk** that depends on the state of the neighbour (entangled or not): compared by pair, and against the calibration.
2. **One bad pair:** the per-pair values are reported; a flag carried by one pair is hardware.
3. **Readout errors that are correlated between the two qubits of a pair:** could raise S. Checked against the calibration and the control pairs.
4. **Drift:** the two parts, in opposite orders, are compared.

## 7. Publication

Code (`code/bell/bell.py`), raw shots, results and this protocol go into the repository of the experiment, and the data onto Zenodo. Results are published whatever they show.
