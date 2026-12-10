"""Bell / CHSH test (PROTOCOL_BELL_v1.0.md): is entanglement exactly as strong as quantum mechanics allows, and silent?

  python bell.py check                     picks the pairs on ibm_marrakesh, compiles, sends nothing
  python bell.py collect --account 7 --part P   P = 1 or 2; refused before the Bitcoin anchor
  python bell.py analyze                   section 5, once both parts are saved
  python bell.py selftest                  the analysis on simulated pairs (no real data read)
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

import numpy as np
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
ROOT = HERE.parents[1]
DATA = ROOT / "data" / "bell_v1.0"
OUT = ROOT / "data" / "analysis" / "bell"
PROTOCOL = ROOT / "PROTOCOL_BELL_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"

BACKEND = "ibm_marrakesh"
SHOTS = 20_000                     # per circuit and part
MIN_QUOTA = 150                    # seconds left on the account, or the part is not sent
MAX_PAIRS = 24
RO_MAX, CZ_MAX = 0.03, 0.01
A_SET = {"a": 0.0, "a'": np.pi / 2}            # angle of the measured axis in the X-Z plane
B_SET = {"b": np.pi / 4, "b'": -np.pi / 4}
SETTINGS = [(x, y) for x in A_SET for y in B_SET]
KINDS = ["bell", "product"]
TSIRELSON = 2 * np.sqrt(2)
LEVEL = 0.01


# ---------------------------------------------------------------- pairs and circuits

def pick_pairs(backend, props):
    """Clean couplers (both readout errors <= 3%, cz error <= 1%), lowest cz error first; a pair is kept only if
    none of its qubits touches a qubit of a pair already kept (no shared neighbours, less crosstalk)."""
    good = {q for q in range(backend.num_qubits) if props.is_qubit_operational(q) and props.readout_error(q) <= RO_MAX}
    nbr = {}
    edges = []
    for a, c in backend.coupling_map.get_edges():
        nbr.setdefault(a, set()).add(c); nbr.setdefault(c, set()).add(a)
        if a < c and a in good and c in good:
            try:
                e = props.gate_error("cz", [a, c])
            except Exception:
                continue
            if e <= CZ_MAX:
                edges.append((e, a, c))
    used, pairs = set(), []
    for e, a, c in sorted(edges):
        zone = {a, c} | nbr.get(a, set()) | nbr.get(c, set())
        if zone & used:
            continue
        pairs.append([a, c]); used |= {a, c}
        if len(pairs) == MAX_PAIRS:
            break
    return pairs


def build(kind, sa, sb, pairs, nq):
    from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister
    qr = QuantumRegister(nq, "q"); cr = ClassicalRegister(2 * len(pairs), "c")
    qc = QuantumCircuit(qr, cr)
    for k, (qa, qb) in enumerate(pairs):
        qc.h(qa)
        if kind == "bell":
            qc.cx(qa, qb)                       # (|00> + |11>)/sqrt(2): every marginal is 50/50
        else:
            qc.s(qa); qc.h(qb); qc.s(qb)        # both on the Y axis: every marginal is 50/50 too, no correlation
        qc.ry(-A_SET[sa], qa)                   # measure along the chosen axis
        qc.ry(-B_SET[sb], qb)
    qc.barrier()
    for k, (qa, qb) in enumerate(pairs):
        qc.measure(qa, cr[2 * k]); qc.measure(qb, cr[2 * k + 1])
    qc.metadata = {"kind": kind, "sa": sa, "sb": sb}
    return qc


def circuits(backend, pairs, reverse=False):
    from qiskit import transpile
    items = [build(k, sa, sb, pairs, backend.num_qubits) for k in KINDS for sa, sb in SETTINGS]
    items = [transpile(c, backend, optimization_level=1, initial_layout=list(range(backend.num_qubits)), seed_transpiler=1)
             for c in items]
    return items[::-1] if reverse else items


def design_path():
    return DATA / "design.json"


def check():
    from collect import connect
    s = connect(7); b = s.backend(BACKEND)
    props = b.properties(refresh=True)
    pairs = pick_pairs(b, props)
    cs = circuits(b, pairs)
    print(f"{BACKEND}: {b.num_qubits} qubits, {len(pairs)} clean isolated pairs: {pairs}")
    for c in cs:
        ops = c.count_ops()
        print(f"  {c.metadata['kind']:7s} {c.metadata['sa']:2s} {c.metadata['sb']:2s}  depth {c.depth()}  {dict(ops)}")


def require_seal():
    o = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in o.stdout + o.stderr:
        sys.exit("Refused: the Bell protocol is not anchored in a Bitcoin block yet.")


def collect(account, part):
    require_seal()
    from collect import connect, now, remaining_seconds
    from qiskit_ibm_runtime import SamplerV2
    s = connect(account); b = s.backend(BACKEND)
    props = b.properties(refresh=True)
    out = DATA / f"part{part}"
    if out.exists():
        sys.exit(f"Part {part} already collected.")
    if design_path().exists():
        pairs = json.load(open(design_path()))["pairs"]
    else:
        pairs = pick_pairs(b, props)
        DATA.mkdir(parents=True, exist_ok=True)
        json.dump({"backend": BACKEND, "pairs": pairs, "picked_utc": now()}, open(design_path(), "w"), indent=1)
    cs = circuits(b, pairs, reverse=(part == 2))
    left = remaining_seconds(s)[0]
    print(f"{len(cs)} circuits x {SHOTS} shots on {len(pairs)} pairs; quota left {left} s")
    if left is not None and left < MIN_QUOTA:
        sys.exit("Refused: not enough quota (section 4).")
    job = SamplerV2(mode=b).run(cs, shots=SHOTS)
    sub = now(); print("Sent", job.job_id(), flush=True)
    last = None
    while True:
        try:
            st = str(job.status())
        except Exception as e:
            print("  status error, retrying", type(e).__name__); time.sleep(15); continue
        if st != last:
            print(f"  {time.strftime('%H:%M:%S')}  {st}", flush=True); last = st
        if st in ("DONE", "ERROR", "CANCELLED"):
            break
        time.sleep(5)
    if st != "DONE":
        sys.exit(f"Job {st}")
    res = job.result()
    out.mkdir(parents=True)
    meta = []
    for k, (c, r) in enumerate(zip(cs, res)):
        np.save(out / f"c{k}.npy", getattr(r.data, c.cregs[0].name).array)
        meta.append(dict(c.metadata, file=f"c{k}.npy"))
    try:
        metrics = job.metrics()
    except Exception as e:
        metrics = {"error": type(e).__name__}
    json.dump({"protocol": "bell v1.0", "account": account, "part": part, "job_id": job.job_id(), "submitted_utc": sub,
               "finished_utc": now(), "shots": SHOTS, "circuits": meta, "metrics": metrics},
              open(out / "job.json", "w"), indent=1, default=str)
    json.dump(props.to_dict(), open(out / "calibration.json", "w"), default=str)
    print(f"Saved part {part}. Quota left: {remaining_seconds(s)[0]} s")


# ---------------------------------------------------------------- analysis

def unpack(arr, npairs):
    """(shots, bytes) -> (shots, 2*npairs) bits, column 2k = Alice of pair k, 2k+1 = Bob."""
    bits = np.unpackbits(arr, axis=1)[:, ::-1]
    return bits[:, : 2 * npairs]


def load_counts():
    """counts[kind][(sa, sb)] = array (npairs, 4) of outcome counts 00, 01, 10, 11 (Alice, Bob)."""
    pairs = json.load(open(design_path()))["pairs"]
    P = len(pairs)
    counts = {k: {s: np.zeros((P, 4)) for s in SETTINGS} for k in KINDS}
    for part in (1, 2):
        j = json.load(open(DATA / f"part{part}" / "job.json"))
        for c in j["circuits"]:
            bits = unpack(np.load(DATA / f"part{part}" / c["file"]), P)
            a, b = bits[:, 0::2], bits[:, 1::2]
            code = 2 * a + b
            for v in range(4):
                counts[c["kind"]][(c["sa"], c["sb"])][:, v] += (code == v).sum(0)
    return counts, pairs


def stats(counts):
    """Section 5 from the counts."""
    def E(c):
        n = c.sum(1)
        e = (c[:, 0] + c[:, 3] - c[:, 1] - c[:, 2]) / n
        return e, (1 - e ** 2) / n
    bell = counts["bell"]
    sign = {("a", "b"): 1, ("a", "b'"): 1, ("a'", "b"): 1, ("a'", "b'"): -1}
    S = 0; V = 0
    for s, g in sign.items():
        e, v = E(bell[s]); S = S + g * e; V = V + v
    P = len(S)
    S_pool, se_pool = S.mean(), np.sqrt(V.sum()) / P
    ntest = 1 + P + 4
    z_level = norm.isf(LEVEL / ntest)
    res = {"pairs": P, "tests": ntest, "z_level_one_sided": float(z_level), "z_level_two_sided": float(norm.isf(LEVEL / ntest / 2)),
           "S_per_pair": S.tolist(), "S_pooled": float(S_pool), "S_pooled_se": float(se_pool),
           "sanity_violation_of_2": bool(S_pool - 2 > 3 * se_pool)}
    z_sq = (S_pool - TSIRELSON) / se_pool
    z_pp = (S - TSIRELSON) / np.sqrt(V)
    res["T1_pooled_z_above_tsirelson"] = float(z_sq)
    res["T1_max_pair_z_above_tsirelson"] = float(z_pp.max())
    res["T1_flag"] = bool(z_sq > z_level or z_pp.max() > z_level)

    def marg(c, who):          # P(Alice = 1) or P(Bob = 1), with its variance
        n = c.sum(1)
        p = (c[:, 2] + c[:, 3]) / n if who == "A" else (c[:, 1] + c[:, 3]) / n
        return p, p * (1 - p) / n
    sig = {}
    for label, who, s1, s2 in (("Alice at a, Bob b vs b'", "A", ("a", "b"), ("a", "b'")),
                               ("Alice at a', Bob b vs b'", "A", ("a'", "b"), ("a'", "b'")),
                               ("Bob at b, Alice a vs a'", "B", ("a", "b"), ("a'", "b")),
                               ("Bob at b', Alice a vs a'", "B", ("a", "b'"), ("a'", "b'"))):
        d = {}
        for k in KINDS:
            p1, v1 = marg(counts[k][s1], who); p2, v2 = marg(counts[k][s2], who)
            d[k] = (p1 - p2, v1 + v2)
        ex = d["bell"][0] - d["product"][0]; vex = d["bell"][1] + d["product"][1]
        ex_pool, se = ex.mean(), np.sqrt(vex.sum()) / P
        sig[label] = {"bell_shift": float(d["bell"][0].mean()), "product_shift": float(d["product"][0].mean()),
                      "excess": float(ex_pool), "se": float(se), "z": float(ex_pool / se)}
    res["T2_signalling"] = sig
    res["T2_flag"] = bool(any(abs(v["z"]) > res["z_level_two_sided"] for v in sig.values()))
    if not res["sanity_violation_of_2"]:
        res["verdict"] = "chain not good enough: no violation of 2, test inconclusive"
    elif res["T1_flag"] or res["T2_flag"]:
        res["verdict"] = "candidate"
    else:
        res["verdict"] = "H0 kept: quantum as expected"
    return res


def analyze():
    counts, pairs = load_counts()
    res = stats(counts)
    res["pair_qubits"] = pairs
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / "result.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


# ---------------------------------------------------------------- self test

def sim_counts(rng, P=20, shots=2 * SHOTS, vis=0.85, ro=0.02, xtalk=0.003, extra_signal=0.0, superq=0.0):
    """Ideal correlations cos(a - b) times a visibility, readout flips, a crosstalk that shifts the far marginal by the
    same amount in both kinds of circuit, and optionally a signal only in entangled circuits or a superquantum S."""
    counts = {k: {} for k in KINDS}
    v = np.clip(rng.uniform(vis - 0.05, vis + 0.05, P), 0, 1) if vis < 1 else np.ones(P)
    r = rng.uniform(0.5 * ro, 1.5 * ro, (P, 2))
    for k in KINDS:
        for sa, sb in SETTINGS:
            ta, tb = A_SET[sa], B_SET[sb]
            if k == "bell":
                E = np.clip(v * np.cos(ta - tb) * (1 + superq), -1, 1)
                pa = np.full(P, 0.5); pb = np.full(P, 0.5)
            else:      # both on the Y axis: 50/50 marginals, no correlation
                E = None
                pa = np.full(P, 0.5); pb = np.full(P, 0.5)
            # crosstalk: the remote setting nudges the local marginal, same in both kinds
            pa = pa + xtalk * (1 if sb == "b" else -1)
            pb = pb + xtalk * (1 if sa == "a" else -1)
            if k == "bell" and extra_signal:
                pa = pa + extra_signal * (1 if sb == "b" else -1)
            if E is None:
                p11 = pa * pb
            else:
                p11 = (1 + E) / 4 + (pa - 0.5) / 2 + (pb - 0.5) / 2
                p11 = np.clip(p11, 0, np.minimum(pa, pb))
            p10 = pa - p11; p01 = pb - p11; p00 = 1 - p11 - p10 - p01
            probs = np.stack([p00, p01, p10, p11], 1).clip(0, 1)
            # readout flips
            fa, fb = r[:, 0], r[:, 1]
            M = []
            for q in range(P):
                Ra = np.array([[1 - fa[q], fa[q]], [fa[q], 1 - fa[q]]]); Rb = np.array([[1 - fb[q], fb[q]], [fb[q], 1 - fb[q]]])
                M.append(probs[q] @ np.kron(Ra, Rb))
            M = np.array(M); M /= M.sum(1, keepdims=True)
            counts[k][(sa, sb)] = np.array([rng.multinomial(shots, m) for m in M], dtype=float)
    return counts


def selftest():
    rng = np.random.default_rng(20261210)
    out = {}
    runs = 50
    def rate(**kw):
        hits = {"T1": 0, "T2": 0, "sane": 0}
        for _ in range(runs):
            r = stats(sim_counts(rng, **kw))
            hits["T1"] += r["T1_flag"]; hits["T2"] += r["T2_flag"]; hits["sane"] += r["sanity_violation_of_2"]
        return hits
    cases = {"null (visibility 0.85, crosstalk 0.3%)": {},
             "null, strong crosstalk 2%": {"xtalk": 0.02},
             "signal only in entangled pairs 0.2%": {"extra_signal": 0.002},
             "signal only in entangled pairs 0.1%": {"extra_signal": 0.001},
             "signal only in entangled pairs 0.05%": {"extra_signal": 0.0005},
             "ideal pairs (visibility 1, no readout error), no excess": {"vis": 1.0, "ro": 0.0},
             "ideal pairs, correlations 0.3% above quantum": {"vis": 1.0, "ro": 0.0, "superq": 0.003},
             "ideal pairs, correlations 0.1% above quantum": {"vis": 1.0, "ro": 0.0, "superq": 0.001},
             "realistic pairs, correlations 10% above quantum": {"superq": 0.10},
             "realistic pairs, correlations 20% above quantum": {"superq": 0.20}}
    for name, kw in cases.items():
        h = rate(**kw)
        out[name] = {k: f"{v}/{runs}" for k, v in h.items()}
        print(f"{name}: T1 flagged {h['T1']}/{runs}, T2 flagged {h['T2']}/{runs}, S > 2 in {h['sane']}/{runs}")
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT / "selftest.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "collect", "analyze", "selftest"])
    ap.add_argument("--account", type=int, default=7)
    ap.add_argument("--part", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "collect":
        collect(a.account, a.part)
    else:
        {"check": check, "analyze": analyze, "selftest": selftest}[a.cmd]()
