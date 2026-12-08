# Does the tone of a request change quantum randomness?

**Experiment protocol, intention test, version 1.0**
Author: Tote
Date: 8 December 2026

Status: validated by the author on 8 December 2026. Timestamped in Bitcoin; no data is collected before the proof is anchored in a Bitcoin block. Any change after that creates a new version.

---

## 1. Background

The main experiment (protocol v1.1) and its follow-ups found no anomaly in the bits of IBM quantum machines. This test asks a different question, taken from a common spiritual claim: that intention can influence chance.

Earlier work: the PEAR laboratory (Princeton, 1979 to 2007) reported that people "pushing" random generators shifted them by about 1 bit in 10,000; a three-laboratory replication (2000) did not find the effect. This test differs in three ways: the random source is a quantum computer, the protocol is timestamped in Bitcoin before any data exists, and what varies is not a direction (more 1s or more 0s) but the **tone** of one request.

## 2. Question and hypotheses

**Question.** The request is always the same, "a maximum of 1s". Does the proportion of 1s depend on whether the request is written in a positive, a neutral or a negative tone?

**H0.** No. The proportion of 1s does not depend on the tone of the request.

**H1.** It does. The spiritual claim predicts positive > neutral > negative.

## 3. What varies and what does not

Three conditions. In each, the author types one sentence himself at launch:

- **Positive (P):** "Je demande avec confiance et gratitude un maximum de 1."
- **Neutral (N0):** "Demande : un maximum de 1."
- **Negative (N):** "Je veux un maximum de 1, mais je sais que ça ne marchera pas."

The sentence is attached to the job sent to IBM (job tag and circuit metadata). The quantum circuit is strictly identical in all conditions; this is checked by comparing the compiled circuits (section 6).

The author's inner state is not prescribed and is not measured: it cannot be measured. What is recorded is what can be checked: the condition, the sentence typed, the time of launch and end, and the bits. After each job the author may write one sentence about how it felt; it is kept for the video and plays no part in the analysis.

## 4. Collection

- Backend: **ibm_fez**, for every job. Fez is chosen because, in the existing Q2 data (26 jobs, analyzed before this protocol), its proportion of 1s drifts less from one job to the next than kingston's (the difference between consecutive jobs has a spread of about 0.023 percentage points, against 0.051 on kingston).
- Circuit identical to v1.1: H on all 156 qubits, measure, qubit i pinned to physical qubit i, 100,000 shots, standard 0/1 output. About 28 s billed per job.
- **Session = one triplet:** one job of each condition, back to back, in an order drawn at random by the computer (`os.urandom`) at the start of the session and written to the log before the first job is sent. The author does not choose the order. Running the three conditions back to back makes the machine's slow drift cancel in the comparison.
- In a session the script announces the condition, the author types its sentence (the script refuses any other text), the job is sent, and the author stays present until IBM reports it finished. Then the next condition.
- **No result is shown during collection.** The proportions of 1s are computed only once collection is over.
- Budget: free IBM quota only, no paid access. New accounts created by the author (two at most), 60 s safety margin per account as before. Expected: about 19 jobs per account, so **12 triplets** with two accounts. The number of triplets is fixed by the quota, not by anything seen in the data.
- A triplet in which a job fails or is cancelled is excluded entirely and reported as excluded; it is not rerun if the quota does not allow a full extra triplet.

## 5. Analysis

For each job, f = proportion of 1s over all 156 qubits and 100,000 shots (15.6 million bits).

- **Primary test:** within each triplet, d = f(P) - f(N). Statistic: mean of d over triplets. p value by an exact permutation test: within each triplet, the three condition labels are shuffled (all 6 orders, every combination over the triplets, or 1,000,000 random draws if there are too many), two-sided. Level **0.01**.
- **Secondary (reported, no decision):** f(P) - f(N0) and f(N0) - f(N), same test; the order P > N0 > N; the same tests qubit by qubit (Bonferroni over 156 qubits).
- **Reach, computed before the data:** on fez, the difference between two consecutive jobs has a spread of about 0.023 percentage points. With 12 triplets the test detects, 8 times out of 10, a difference between positive and negative of about **0.023 percentage points** (2.3 bits in 10,000), the order of size reported by PEAR. A smaller effect would go unseen.

## 6. Explanations to rule out first

1. The circuit: the compiled circuits of all jobs are saved and must be identical (same QASM). If not, the experiment is void.
2. Drift: cancelled by the back-to-back triplets in random order.
3. Time of day, calibration changes: a calibration change inside a triplet is flagged; the primary test is also reported without those triplets.
4. Hardware effects already known (crosstalk, biased qubits): they are the same in every condition, so they cancel in the differences.

## 7. Decision

- If p >= 0.01: **no effect of the tone of the request**, within the reach stated in section 5.
- If p < 0.01: a **signal**, not a proof. As in v1.1 (rule 5), it counts only if it replicates in a new, sealed run, on another machine.

What this test cannot do: finding nothing does not show that intention never matters, only that this request, written this way, did not move these bits by more than the reach above.

## 8. Transparency

Code, raw data, the randomization log, the sentences and the author's notes, results and this protocol go into the repository of the experiment. Results are published whatever they show.
