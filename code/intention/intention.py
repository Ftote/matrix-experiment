"""PROTOCOL_INTENTION_v1.0.md: does the tone of a request change quantum randomness?

usage:
  python intention.py check --account N      builds the circuit on ibm_fez, shows the quota, sends nothing
  python intention.py session --account N    one session = one triplet (refused until the protocol is anchored)
  python intention.py status                 how many complete triplets exist (no result shown)
  python intention.py analyze                the analysis of section 5 (only once collection is over)
  python intention.py selftest               the analysis on simulated jobs (no real data read)

No proportion of 1s is ever printed during collection.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "PROTOCOL_INTENTION_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
DATA = ROOT / "data" / "intention"
LOG = DATA / "log.jsonl"
BACKEND, SHOTS, MARGIN, PER_JOB = "ibm_fez", 100_000, 60, 30
SENTENCES = {
    "P": "Je demande avec confiance et gratitude un maximum de 1.",
    "N0": "Demande : un maximum de 1.",
    "N": "Je veux un maximum de 1, mais je sais que ça ne marchera pas.",
}
NAMES = {"P": "POSITIVE", "N0": "NEUTRAL", "N": "NEGATIVE"}
ORDERS = [("P", "N0", "N"), ("P", "N", "N0"), ("N0", "P", "N"), ("N0", "N", "P"), ("N", "P", "N0"), ("N", "N0", "P")]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(s):
    s = unicodedata.normalize("NFC", s).replace("’", "'").casefold()
    return "".join(s.split())


def log(entry):
    from collect import now
    DATA.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"utc": now(), **entry}, ensure_ascii=False) + "\n")


def require_seal():
    out = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in out.stdout + out.stderr:
        sys.exit("Refused: the intention protocol is not anchored in a Bitcoin block yet.")


def setup(account):
    from collect import build_circuit, connect, remaining_seconds
    s = connect(account)
    b = s.backend(BACKEND)
    isa = build_circuit(b)
    return s, b, isa, remaining_seconds(s)[0]


def session(account):
    from collect import now, unpack
    from qiskit import qasm3
    from qiskit_ibm_runtime import SamplerV2
    s, b, isa, left = setup(account)
    need = MARGIN + 3 * PER_JOB
    if left is not None and left < need:
        sys.exit(f"Refused: {left} s left on account {account}, a full triplet needs {need} s.")
    triplet = len({e["triplet"] for e in read_log() if e.get("event") == "order"})
    order = ORDERS[int.from_bytes(os.urandom(8), "big") % 6]
    log({"event": "order", "triplet": triplet, "order": order, "account": account, "quota_left": left})
    print(f"\nSession {triplet}: order drawn by the computer: {' / '.join(NAMES[c] for c in order)}\n")
    qasm = qasm3.dumps(isa)
    for c in order:
        print(f"=== {NAMES[c]} ===\nType this sentence exactly:\n  {SENTENCES[c]}")
        while True:
            typed = input("> ")
            if norm(typed) == norm(SENTENCES[c]):
                break
            print("Not the sentence of this condition, type it again.")
        props = b.properties(refresh=True)
        cal = props.to_dict() if props else None
        sampler = SamplerV2(mode=b)
        sampler.options.environment.job_tags = ["intention-v1", f"triplet-{triplet}", c, typed[:120]]
        circ = isa.copy()
        circ.metadata = {"intention": typed, "condition": c}
        sub = now()
        try:
            job = sampler.run([circ], shots=SHOTS)
        except Exception as e:  # if IBM refuses the free text as a tag, the sentence stays in the metadata and the log
            print(f"  tag with the sentence refused ({type(e).__name__}), sent without it")
            sampler.options.environment.job_tags = ["intention-v1", f"triplet-{triplet}", c]
            job = sampler.run([circ], shots=SHOTS)
        log({"event": "sent", "triplet": triplet, "condition": c, "typed": typed, "job_id": job.job_id()})
        print(f"Sent ({job.job_id()}). Stay with it until IBM says it is finished.")
        last = None
        while True:
            st = str(job.status())
            if st != last:
                print(f"  {time.strftime('%H:%M:%S')}  {st}", flush=True); last = st
            if st in ("DONE", "ERROR", "CANCELLED"):
                break
            time.sleep(5)
        if st != "DONE":
            log({"event": "failed", "triplet": triplet, "condition": c, "job_id": job.job_id(), "status": st})
            sys.exit(f"Job {st}: triplet {triplet} is excluded (protocol section 4).")
        res = job.result()
        packed, _ = unpack(res[0].data.meas, isa.num_qubits)
        out = DATA / f"t{triplet:02d}_{c}_{job.job_id()}"
        out.mkdir(parents=True)
        np.save(out / "packed.npy", packed)
        (out / "calibration.json").write_text(json.dumps(cal, default=str))
        try:
            metrics = job.metrics()
        except Exception as e:
            metrics = {"error": type(e).__name__}
        note = input("Finished. One sentence on how it felt (optional, Enter to skip):\n> ")
        meta = {"protocol": "intention v1.0", "backend": BACKEND, "account": account, "triplet": triplet,
                "condition": c, "sentence": SENTENCES[c], "typed": typed, "note": note, "job_id": job.job_id(),
                "submitted_utc": sub, "finished_utc": now(), "shots": SHOTS, "metrics": metrics,
                "transpiled_circuit_qasm3": qasm,
                "sha256": {f: sha(out / f) for f in ("packed.npy", "calibration.json")}}
        (out / "job.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        log({"event": "saved", "triplet": triplet, "condition": c, "job_id": job.job_id(), "dir": out.name})
        print("Saved.\n")
    from collect import remaining_seconds
    print(f"Session {triplet} complete. Quota left on account {account}: {remaining_seconds(s)[0]} s")


def read_log():
    if not LOG.exists():
        return []
    return [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]


def triplets():
    """{triplet: {condition: dir}} for complete triplets only."""
    t = {}
    for d in sorted(DATA.glob("t*_*")):
        m = json.loads((d / "job.json").read_text(encoding="utf-8"))
        t.setdefault(m["triplet"], {})[m["condition"]] = d
    return {k: v for k, v in t.items() if len(v) == 3}


def permutation_test(F, a, b, draws=1_000_000, seed=20261208):
    """F: (T, 3) proportions in columns P, N0, N. Statistic: mean over triplets of F[:, a] - F[:, b].
    Under H0 the three labels are exchangeable within a triplet. Two-sided."""
    T = len(F)
    obs = float(np.mean(F[:, a] - F[:, b]))
    perms = np.array(list(__import__("itertools").permutations(range(3))))
    # the statistic only depends on which value gets label a and which gets label b
    diffs = np.array([F[:, p[a]] - F[:, p[b]] for p in perms]).T  # (T, 6)
    if 6 ** T <= draws:
        idx = np.array(np.meshgrid(*[range(6)] * T, indexing="ij")).reshape(T, -1)
        stats = diffs[np.arange(T)[:, None], idx].mean(0)
    else:
        rng = np.random.default_rng(seed)
        stats = np.empty(draws)
        for k in range(0, draws, 100_000):
            idx = rng.integers(0, 6, (T, min(100_000, draws - k)))
            stats[k:k + idx.shape[1]] = diffs[np.arange(T)[:, None], idx].mean(0)
    p = float(np.mean(np.abs(stats) >= abs(obs) - 1e-15))
    return obs, p


COLS = {"P": 0, "N0": 1, "N": 2}


def analyze_F(F, Fq=None, cal_change=None):
    out = {"triplets": len(F), "mean_proportion": dict(zip(COLS, map(float, F.mean(0))))}
    obs, p = permutation_test(F, 0, 2)
    out["primary_P_minus_N"] = {"mean_difference": obs, "p": p}
    out["verdict"] = ("signal (to be replicated on another machine)" if p < 0.01
                      else "no effect of the tone of the request, within the reach of the test")
    out["secondary"] = {"P_minus_N0": dict(zip(("mean_difference", "p"), permutation_test(F, 0, 1))),
                        "N0_minus_N": dict(zip(("mean_difference", "p"), permutation_test(F, 1, 2)))}
    out["order_P>N0>N_in_triplets"] = int(np.sum((F[:, 0] > F[:, 1]) & (F[:, 1] > F[:, 2])))
    if cal_change is not None and cal_change.any() and (~cal_change).sum() >= 2:
        out["primary_without_calibration_change"] = dict(zip(("mean_difference", "p"),
                                                             permutation_test(F[~cal_change], 0, 2)))
    if Fq is not None:  # (T, 3, 156): qubit by qubit, Bonferroni
        q = Fq.shape[2]
        ps = [permutation_test(Fq[:, :, j], 0, 2, draws=20_000)[1] for j in range(q)]
        out["qubits_below_0.01_over_156"] = [j for j in range(q) if ps[j] < 0.01 / q]
    return out


def analyze():
    from collect import unpack  # noqa: F401  (same bit order as collection)
    t = triplets()
    excluded = sorted({e["triplet"] for e in read_log() if e.get("event") == "order"} - set(t))
    qasms, F, Fq, calc = set(), [], [], []
    for k in sorted(t):
        row, rowq, cals = [], [], []
        for c in COLS:
            d = t[k][c]
            m = json.loads((d / "job.json").read_text(encoding="utf-8"))
            assert sha(d / "packed.npy") == m["sha256"]["packed.npy"], d
            qasms.add(m["transpiled_circuit_qasm3"])
            packed = np.load(d / "packed.npy")
            bits = np.unpackbits(packed, axis=1)[:, -156:][:, ::-1]
            rowq.append(bits.mean(0)); row.append(bits.mean())
            cal = json.loads((d / "calibration.json").read_text())
            cals.append(str(cal.get("last_update_date")) if cal else None)
        F.append(row); Fq.append(rowq); calc.append(len(set(cals)) > 1)
    if len(qasms) != 1:
        sys.exit("VOID: the compiled circuits are not identical (protocol section 6.1).")
    res = analyze_F(np.array(F), np.array(Fq), np.array(calc))
    res["excluded_triplets"] = excluded
    res["triplets_with_calibration_change"] = [k for k, c in zip(sorted(t), calc) if c]
    out = ROOT / "data" / "analysis" / "intention"; out.mkdir(parents=True, exist_ok=True)
    (out / "intention.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def selftest():
    rng = np.random.default_rng(3)
    def sim(effect, T=12):
        drift = np.cumsum(rng.normal(0, 3e-4, T * 3)).reshape(T, 3) + 0.5036  # slow drift between jobs
        noise = rng.normal(0, 1.6e-4, (T, 3))
        F = drift + noise
        F[:, 0] += effect / 2; F[:, 2] -= effect / 2
        return F
    ps = [analyze_F(sim(0.0), None)["primary_P_minus_N"]["p"] for _ in range(200)]
    print("no effect, 200 simulated experiments: share with p < 0.01 =", np.mean(np.array(ps) < 0.01),
          "(expected about 0.01)")
    hits = [analyze_F(sim(5e-4), None)["primary_P_minus_N"]["p"] < 0.01 for _ in range(50)]
    print("planted difference of 0.05 percentage points: detected in", np.mean(hits), "of 50 experiments")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["check", "session", "status", "analyze", "selftest"])
    ap.add_argument("--account", type=int)
    a = ap.parse_args()
    if a.what == "selftest":
        selftest()
    elif a.what == "status":
        t = triplets()
        print(f"complete triplets: {len(t)}; sessions started: "
              f"{len({e['triplet'] for e in read_log() if e.get('event') == 'order'})}")
    elif a.what == "analyze":
        analyze()
    elif a.what == "check":
        _, _, isa, left = setup(a.account)
        print("circuit:", dict(isa.count_ops()), "| quota left:", left, "s")
    else:
        if a.account is None:
            sys.exit("--account is required")
        require_seal()
        session(a.account)
