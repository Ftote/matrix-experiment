# To do

## Tote

- [x] Create an IBMid and an IBM Quantum account on quantum.cloud.ibm.com
- [x] Create an instance on the free **Open Plan** (10 minutes of QPU time every 28 days)
- [x] Copy the API key into `secret/ibm-api-key.txt` (never paste it in the chat)
- [ ] Check eligibility for the 2026 bonus (up to 180 extra minutes over 12 months)
- [x] Decide on OSF preregistration: no (5 Dec 2026), the Bitcoin timestamp is enough

## Claude

- [x] Control run and validation of the test chain (protocol v1.1, 5 Dec 2026)
- [x] Upgrade the v1.1 timestamp proof (sealed in Bitcoin block 978843, 6 Dec 2026)
- [x] Write the IBM collection code (`code/collect.py`)
- [x] Measure the real shot rate (pilot job, 6 Dec 2026: 261 µs per shot, 28 s billed per 100,000 shots)
- [x] Create the private GitHub repository (github.com/Ftote/matrix-experiment, 7 Dec 2026; `secret/` and `data/` excluded, bytes kept exact so the sealed protocols still match their SHA-256)

## Ideas for after the main experiment

- **Before the bit (Tote, important):** collect IBM's raw measurement signal (level 1 data) instead of 0/1, and study the shots that fall between 0 and 1 or leak into a third state. Its own protocol, sealed before collection.
- [x] Q1 part 2: 6 jobs of 100,000 shots on ibm_kingston (second API key from Tote, or quota refill around 3 Jan 2027)
- [x] Q2: 26 jobs of 100,000 shots on ibm_fez, on 7 Dec 2026 or later (accounts 2 then 3)
