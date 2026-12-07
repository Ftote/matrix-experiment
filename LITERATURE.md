# Prior work: notes

Read on 5 December 2026, before writing any code.

---

## Root and Becker (2024), *Does True Randomness Exist? Efficacy Testing IBM Quantum Computers via Statistical Randomness*

arXiv: https://arxiv.org/abs/2401.12250

- **Hardware:** nine small IBM machines (5 and 7 qubits, Falcon processors): Perth, Lagos, Nairobi, Oslo, Jakarta, Manila, Quito, Belem, Lima.
- **Circuits:** four designs. Basic (H then measure), Type 1 (X, H, measure), Type 2 (H, discarded mid-circuit measurement, H, measure), Type 3 (four qubits in parallel).
- **Data:** 8,192 shots per run ("the number of shots allowed at our access level"), usually 128 runs per combination, so about 1 million bits per combination.
- **Tests:** the 15 NIST SP 800-22 tests plus three others (Borel normality, Bayesian criteria, topological binary test). Significance 0.01. Strict reading: a single p value below 0.01 counts as a failure. No correction for multiple comparisons.
- **Controls:** binary digits of pi, Python `random` (Mersenne Twister), Python `secrets` (system secure generator), and two deliberately biased generators.
- **Result:** "only a single quantum computer-algorithm combination was found to be statistically random" (Type 2 on Oslo). Most combinations show too many 0s. In the four-qubit design, the authors suspect the qubits become unintentionally correlated.
- **No extraction** (no von Neumann, no hashing).
- **Important detail:** their good controls also failed some tests on the combined data (Mersenne Twister failed 2 tests, the secure `secrets` generator failed 2 tests, even pi failed 1). Part of the "failures" therefore comes from the strict reading of single p values, not from the source.

## Gnatowski, Rudy, Niżyński, Święcicki (2025), *True Random Number Generators on IQM Spark*

arXiv: https://arxiv.org/abs/2512.09862

- **Hardware:** Odra 5, a 5-qubit IQM Spark machine on site at Wrocław University of Science and Technology. Readout fidelity about 97%, single-qubit gate fidelity about 99.9%.
- **Circuits:** 5 families, 105 variants, each with H (not native on this machine, compiled into several pulses), Rx(π/2) or Ry(π/2) (native). Includes one qubit alone (C1), all qubits in parallel (C2), entangled GHZ states (C3).
- **Data:** 1 million bits per circuit. The authors say this is far below the 55 million bits NIST suggests, so their NIST results are "indicative rather than definitive".
- **Bias:** almost every setting gives 48.5% to 50% of 1s. The shift toward 0 is explained by measurement errors: a 1 is misread as a 0 more often than the reverse. Using the machine's own calibration data, they predict 49.09% of 1s and observe about 49.1% to 49.5%.
- **Native gates beat the compiled Hadamard.** On single-qubit circuits H gives about 48.5% of 1s, native gates about 49.5%.
- **All qubits in parallel (C2) gives the best randomness,** likely because errors average out.
- **An unexplained anomaly:** in entangled circuits, the bias flips sign depending on how many qubits are used (2 qubits: too many 0s; 3 or more: too many 1s). Their measurement error model cannot explain it. They suspect crosstalk and leave it for future work.
- **Survey of the field (about 25 papers):** nearly all on IBM hardware; most generate fewer than 1 million bits; over 70% apply no extraction; most read a single NIST p value instead of the 55-sequence proportion and uniformity method; TestU01 and Diehard are "almost never used" for quantum generators.

---

## What this means for our experiment

1. **Expect a bias toward 0 of about 0.5 to 1.5 percentage points.** It is a known measurement effect. To explain it with numbers rather than words, we will save the machine's calibration data (readout errors, T1, T2 per qubit) at the time of each job. This adds data without changing any rule of the protocol.
2. **Our circuit (all qubits in parallel) is the design that performed best** in the IQM study.
3. **Our protocol uses a Hadamard gate,** which is compiled on IBM hardware too and performed slightly worse than native gates on IQM. The extra bias is constant, which von Neumann extraction is built to remove. Kept as sealed.
4. **Our sample size (100 million bits, 100 sequences, NIST proportion and uniformity method) is about 100 times larger than typical studies** and meets the NIST recommendation that these studies did not.
5. **Our controls must pass the same pipeline,** to avoid the trap seen in Root and Becker where good generators also "failed".
6. **Unexplained anomalies exist in this field** (the IQM parity flip), and they are attributed to hardware until proven otherwise. This is exactly why our protocol requires replication on a second machine.
7. **Nobody in this literature frames the question as a test of the simulation hypothesis,** and TestU01 is almost never used for quantum generators.
