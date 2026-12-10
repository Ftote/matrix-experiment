# Are two quantum sources linked at the same moment? IBM and ANU

**Experiment protocol, simultaneity test, version 1.0**
Author: Tote
Date: 10 December 2026

Status: draft, to be validated by the author. Once validated it is timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. The controls of section 5.3 were run before sealing, on simulated sources only. Any change after that creates a new version.

---

## 1. Background

If one generator ran the whole of reality, two quantum sources far apart and with nothing in common could still share something: the moment they are asked. This test asks two of them at the same time and checks whether their bits agree more, or less, than chance.

- **IBM:** superconducting qubits in the United States (the same circuit as Q1: every qubit in equal superposition, then measured).
- **ANU:** the quantum random number generator of the Australian National University, which measures the fluctuations of the vacuum with a laser, served over an API (free plan: 100 requests a month, one per second, 163,840 bits per request).

No known physics links them. A link that appears only when the two are taken at the same moment, and not when they are a few seconds apart, would be the candidate.

## 2. Hypotheses

**H0.** The agreement between IBM bits and ANU bits taken at the same moment is the same as for bits taken 5 seconds or more apart.

**H1.** It differs, at some lag within 2 seconds of the same moment.

## 3. Collection

Two runs. In each: one IBM job of 100,000 shots on all 156 qubits; as soon as IBM reports the job as running, one ANU request per second (at most 40 per run, stopping 3 requests after IBM reports it done). Each ANU request is timestamped by the computer that sends it (UTC, before and after; its time is the middle). Each IBM shot is placed in time from the execution window IBM reports (shots spread evenly over it); if IBM does not report it, from the start time and the execution time, which is less precise and is noted.

- **Run 1** (discovery): ibm_fez, IBM account 5.
- **Run 2** (replication): ibm_kingston, IBM account 6.
- A run is sent only if the IBM account holds at least 35 s. About 80 of the 100 ANU requests are used (1 to 4 were used on 10 December to check the key and the request size).
- Raw IBM shots, raw ANU bits and every timestamp are saved (`data/simul_v1.0/`).

## 4. Method

For each ANU request and each lag from -30 to +30 seconds in steps of 0.5 s: take the IBM shots starting at the request's time plus the lag, enough of them to give 163,840 bits (about 1,050 shots, 0.27 s), flattened shot by shot, qubit by qubit; count the share of positions where the IBM bit and the ANU bit agree.

- **Null:** all pairings with |lag| of 5 s or more: their mean and spread.
- **Scan:** for each lag from -2 to +2 s (9 lags), the mean agreement of its pairings, compared to the null in standard errors (z). Windows 0.5 s apart do not overlap, so pairings are independent.

## 5. Decision

### 5.1 Primary (run 1)

The lag with the largest |z| is flagged if |z| exceeds the 1% level, two sided, Bonferroni over the 9 lags (|z| above 3.26).

### 5.2 Replication (run 2)

At the flagged lag of run 1 (plus or minus 0.5 s), run 2 must give z of the same sign, above 2.

**H0 kept** if run 1 flags nothing, or its flag does not replicate. **Candidate** if it replicates. It becomes an anomaly only after a new sealed protocol on new data finds it again.
**Inconclusive** if the ANU requests do not overlap the IBM shots (a queue or timing failure); then the run is redone under a new version.

### 5.3 Reach, checked on simulated sources before the data (`simul.py selftest`)

Simulated IBM job of the real size with biased qubits, 30 ANU requests once a second; a link means a share of the ANU bits copies the IBM bit shot at the same moment.

- No link: 0 of 40 flagged.
- Link of 0.2% of the bits: 16 of 20. The same with the timing off by 1.5 s: 17 of 20.
- Link of 0.1%: 3 of 20; 0.05%: 0 of 20.

So the test sees two sources sharing about 2 bits in 1,000 at the same moment; a smaller link goes unseen.

## 6. Limits and explanations to rule out

1. **When ANU made its numbers is unknown.** It generates continuously but may serve from a buffer; then "the same moment" is only approximate, and a link that exists only at the exact moment could be missed. This test can miss a link; it cannot invent one, because the null comes from the same data at other lags.
2. **Clocks:** the computer's clock (network synchronized) and IBM's clock may differ by a fraction of a second; the scan over plus or minus 2 s covers it.
3. **The computer itself:** it receives both streams but writes neither; IBM bits are measured in New York State, ANU bits in Canberra.
4. **IBM qubit biases** are absorbed by the null (same IBM data, other lags).

## 7. Publication

Code (`code/anu/simul.py`), raw data, results and this protocol go into the repository of the experiment. Results are published whatever they show.
