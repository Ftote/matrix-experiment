# Does the past know a later choice? A delayed choice quantum eraser

**Experiment protocol, eraser test, version 1.0**
Author: Tote
Date: 10 December 2026

Status: draft, to be validated by the author. Once validated it is timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. The controls of section 5.3 were run before sealing, on simulated chips only; a pilot job measured the cost of a shot (section 4). Any change after that creates a new version.

---

## 1. Background

A particle sent through two paths at once makes interference fringes. Mark which path it took, and the fringes vanish. Erase the mark, and they come back. In the delayed choice version, the decision to erase or to read the mark is made **after** the particle has already been detected, and the results, once sorted by that later choice, still match it.

Quantum mechanics is clear on what this does not mean: the later choice never changes the statistics of the particle already detected. The fringes appear only when the recorded results are sorted afterwards; the raw record shows none, whatever is chosen later.

A simulator that prepares its answers by reading the whole circuit in advance could break this: the choice, known to it from the start, could leak into the signal recorded before it. This test makes the choice impossible to know in advance (a quantum coin drawn after the signal is recorded) and checks whether the recorded signal depends on it.

## 2. Hypotheses

**H0.** The chance that the recorded signal reads 1 is the same whether the later coin says "erase" or "read the mark", at every phase.

**H1.** It differs: the past knows the later choice.

## 3. Circuits

- **Machine:** ibm_marrakesh. 12 triples run in parallel, chosen from the calibration at collection time: signal S and witness W on a clean coupler (readout error at most 3% for both, cz error at most 1%, lowest first), coin C a clean qubit (readout at most 3%, lowest first); no qubit of a triple next to a qubit of another triple.
- **Marked circuits:** S in two paths (H); W records the path (CX from S to W); phase on S, 8 values from 0 to 315 degrees; paths recombined (H); **S measured and recorded**. Then, after a barrier, the coin: C put in superposition (H) and measured; if it reads 1, W is erased (H, a dynamic circuit decision taken by the chip at run time), otherwise left as is; W measured.
- **Control circuits:** the same without the CX (no mark): S shows fringes directly, and the later choice has nothing to act on.
- 16 circuits (2 kinds x 8 phases). Exact simulation (with the coin written as a controlled H, same statistics): in marked circuits the chance of S = 1 is 0.5 at every phase for both coin values; sorted by the erased witness, the fringes are complete (P(S = 0 | erase, W = 0) = (1 + cos phase) / 2).

## 4. Collection

- A pilot (10 December, account 3, job `dcd1uqo290vc7396cppg`, 1 marked circuit, 1,000 shots, 2 s billed, data never analyzed) measured 0.28 ms per shot, as for an ordinary circuit.
- Two parts of 16 circuits x 4,000 shots (about 18 s of shots each): part 1 on account 2, part 2 on account 1, in reverse order (drift). A part is sent only if the account holds at least 30 s.
- Raw shots and calibration are kept (`data/eraser_v1.0/`).

## 5. Decision

The counts of both parts are added. For each phase and each triple: d = P(S = 1 | coin = erase) minus P(S = 1 | coin = read).

### 5.1 Check that the chain works

Sorted by the erased witness, the fringes must be there: the visibility, fitted on cos(phase) and averaged over triples, above 0.3. If not, the test is inconclusive.

### 5.2 T1, the past knowing the later choice (marked circuits)

Two statistics: the mean of d over all phases and triples, and its fringe shaped part (d fitted on cos(phase), the shape a leak of the erasure would most naturally take). Each tested two sided at 0.01 / 2 (|z| above 2.81).

**H0 kept** if neither is flagged. **Candidate** otherwise. The control circuits get the same statistics; a flag that shows equally in the control is hardware (the coin or the feed forward disturbing the readout record). A candidate becomes an anomaly only if a new sealed protocol on another machine finds it again.

### 5.3 Reach, checked on simulated chips before the data (`eraser.py selftest`)

Visibility 0.85, readout errors 2%, the same sizes:

- No leak: 0 of 40 flagged; the chain check passes 40 of 40.
- A leak giving the recorded signal fringes of 1% when the later coin says erase: 20 of 20. 0.5%: 12 of 20.

## 6. Explanations to rule out

1. **Order:** the signal must be measured before the coin. The barrier and the measurement order fix it; IBM runs measurements in that order.
2. **Readout crosstalk:** measuring the coin and the witness after the signal cannot change a bit already recorded; a hardware fault in the classical record would show in the control circuits too.
3. **Drift:** two parts in opposite orders; the coin is drawn shot by shot, so both arms always share the same moments.

## 7. Publication

Code (`code/eraser/eraser.py`), raw shots, results and this protocol go into the repository of the experiment. Results are published whatever they show.
