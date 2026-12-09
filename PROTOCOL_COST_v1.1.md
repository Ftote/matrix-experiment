# Does the universe struggle when the computation gets expensive?

**Experiment protocol, cost test, version 1.1**
Author: Tote
Date: 9 December 2026

Status: validated by the author on 9 December 2026. Timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. Any change after that creates a new version.

**Why version 1.1.** Version 1.0 (sealed, collected and analyzed on 9 December 2026) gave one flag of eight, traced to the hardware: its line of qubits was the longest path from qubit 0, not cleaned of faulty qubits, and positions 8 to 15 held a coupler with a 9.9% cz error and a qubit with a 45% readout error. The success of every type dropped as those positions entered the circuit, which bent the fitted trend. Version 1.1 changes only what is needed: the line is chosen from the calibration (section 3), the sizes and the budget follow from the clean line's length (section 4). Everything else is unchanged.

---

## 1. Background

Every earlier test of this experiment looked for a flaw in the *results* of easy questions: is the coin toss of a qubit truly random? A well made simulation would be perfect where computing is cheap. If it has a weakness, it is where computing is expensive.

For a classical computer, simulating qubits is cheap when they stay independent, and its cost explodes when they are entangled: a full description doubles in size with each qubit. Smart shortcuts exist for some entangled states (stabilizer, or Clifford, states can be simulated cheaply), but not for generic ones.

On IBM hardware, one gate, rz, is not a pulse at all: it is a change of reference frame done in software. Two circuits that differ only in their rz angles therefore send **exactly the same pulses** to the chip, yet they can produce states whose cost for a classical simulator is very different. This test compares such circuits. If the machine's success depends on what the computation costs, and not on what the hardware does, that would point beyond the hardware.

## 2. Question and hypotheses

**Question.** With identical physical pulses, does the chip succeed less often when the state it computes is more expensive to simulate, beyond what known physical noise explains?

**H0.** Success depends on the physical noise only. Its decrease with the number of qubits follows the trend of small sizes (section 5).

**H1.** Success falls below that trend for the expensive types, at large sizes: the signature of a simulator saving on cost.

**Reach, stated now.** The largest states here reach 40 qubits and a few bits of entanglement across the chain. A classical laptop can simulate them. The test can only catch a simulator that saves on cost at this modest scale. Finding nothing rules out a simulator that cuts corners at this scale, not a simulator.

## 3. Circuits

A line of n physically connected qubits of ibm_fez, **cleaned with the calibration** read just before the first job: only qubits with a readout error of 5% or less and couplers with a cz error of 1% or less are kept, and the line is the longest path found (depth first search from every kept qubit with a single kept neighbour). It is fixed then and saved; both jobs use it. On 9 December 2026 this rule gave a line of 47 qubits (with 3% and 1% it gave only 25). If the line is shorter than 40 qubits on the day, nothing is sent. One layer: on every qubit `sx`, `rz(θ)`, `sx`; then `cz` on pairs (0,1), (2,3)... for even layers and (1,2), (3,4)... for odd layers. d layers, then the exact inverse of the d layers, then measurement. **The ideal outcome is all zeros, for every type** (checked by exact simulation for small n).

Three types, which differ **only** in the rz angles θ (drawn at random per layer and per qubit):

| Type | θ | State reached in the middle | Cost for a classical simulator |
|---|---|---|---|
| A, classical | 0 or π | qubits in 0/1, not entangled | trivial |
| C, Clifford | π/2 or 3π/2 | entangled stabilizer state | cheap with the stabilizer shortcut, exponential for a plain simulator |
| B, generic | π/4, 3π/4, 5π/4 or 7π/4 | entangled, non Clifford | exponential |

**Paired instances:** for each instance one grid of random indices is drawn and used by the three types (θ taken from the type's set by the index), so A, B and C of an instance share their random structure.

Checked before writing this protocol: after compilation for ibm_fez (optimization level 0, fixed layout), the three types contain the same non rz instructions on the same qubits in the same order; this check is repeated on every circuit before sending (section 6.1). At d = 4 and n = 8, the entanglement across the middle of the chain is 0 bits for A, 2 bits for C and about 1 bit for B: C is the most entangled, B is the hardest to simulate by other shortcuts. The two comparisons below therefore test two different kinds of saving.

## 4. Collection

- Sizes n = 4, 8, 12, 16, 24, 32, 40; depths d = 2 and 6; 4 instances; 3 types: 168 circuits, 1,000 shots each (168,000 shots).
- Two jobs: instances 1 and 2 on account 5, instances 3 and 4 on account 6 (69 s left on each; about 25 s expected per job). The 60 s margin of earlier protocols cannot be kept; a job is sent only if the account holds at least twice its expected cost (50 s). Inside a job, the circuits are in an order drawn at random (`os.urandom`) and saved, so that slow drift does not favour one type.
- Calibration data saved at submission, as before.
- No result is looked at before both jobs are saved.

## 5. Analysis

For each circuit, F = proportion of shots giving all zeros. For a type and a size, F is averaged over instances.

Two comparisons, each at each depth:

- **Entanglement comparison:** R_E(n) = ln F_C(n) - ln F_A(n). Physical noise predicts a straight line in n: every extra qubit adds the same local errors (readout cancels in the ratio, since the ideal outcome is the same). A and C are not equal in physical noise: qubits in superposition (C) lose coherence (dephasing) where qubits in 0/1 (A) do not. This lowers the line, it does not bend it.
- **Cost comparison:** R_B(n) = ln F_B(n) - ln F_C(n). Same pulses, both entangled, both in superposition: physical noise predicts a line near 0, possibly sloped by state dependent effects.

**Decision (primary).** For each comparison and each depth, a straight line R = a + b n is fitted on n = 4, 8, 12, 16, and extrapolated to n = 24, 32 and 40. Its uncertainty is computed by bootstrap (resampling instances and shots, 10,000 draws). A point at a tested size **below** the extrapolated line is flagged when the share of bootstrap draws at or above the line is below the level (one sided). 2 comparisons x 2 depths x 3 sizes = 12 checks; level 0.01 / 12 each.

- **H0 kept** if nothing is flagged.
- **Candidate** if something is. It is then traced to the hardware first (section 6), and called an anomaly only if nothing explains it and it replicates under a new protocol on another machine.

**Reported, no decision:** F for every type, size and depth; the same fits on all sizes; the mean fraction of qubits returning 0 (less sensitive to n than F).

If F is below 1% for a type at a tested size (too few successes to measure), that size is reported as out of reach and not used.

**Reach, checked on simulated chips before the data** (`cost_v11.py selftest`; local noise of the size reported by IBM for fez, readout included): with no saving, 0 of 40 simulated chips are flagged. If B loses 0.02 more in ln F per qubit beyond 16 (at 40 qubits, B succeeds about 38% less often than its trend), the test flags it 20 times out of 20; for 0.01 (about 21% less at 40 qubits), 11 times out of 20; for 0.005, never. Smaller savings go unseen.

## 6. Explanations to rule out before calling anything an anomaly

1. **Not the same pulses:** checked on every compiled circuit before sending; any difference outside rz voids the circuit.
2. **State dependent noise:** ZZ crosstalk between neighbours and decay of the 1 state depend on the state, so they differ between types. They are local, so they change the slope of R, not its shape. A bend at large n would have to come from an effect that grows faster than the number of qubits; known candidates (correlated noise across the chip, leakage spreading) are checked in the calibration data and in which qubits fail.
3. **Drift during the job:** circuits in random order; the two jobs are compared.
4. **One bad qubit in the line:** made less likely by the cleaning of section 3; at the tested sizes the failures are still located qubit by qubit, and a single qubit or coupler explaining a drop is reported as hardware.

## 7. Publication

Code (`code/cost/cost_v11.py`), circuits, raw counts, results and this protocol go into the repository of the experiment, and the data onto Zenodo. Results are published whatever they show.
