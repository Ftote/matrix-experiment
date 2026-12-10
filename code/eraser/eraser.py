"""Delayed choice quantum eraser (PROTOCOL_ERASER_v1.0.md): does a choice made after the signal is recorded leak into it?

  python eraser.py check                        picks the triples on ibm_marrakesh, compiles, checks the ideal values, sends nothing
  python eraser.py pilot --account 3            one small job to measure the cost of a shot (data not analyzed)
  python eraser.py collect --account N --part P refused before the Bitcoin anchor
  python eraser.py analyze
  python eraser.py selftest
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

import numpy as np
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
ROOT = HERE.parents[1]
DATA = ROOT / "data" / "eraser_v1.0"
OUT = ROOT / "data" / "analysis" / "eraser"
PROTOCOL = ROOT / "PROTOCOL_ERASER_v1.0.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"

BACKEND = "ibm_marrakesh"
N_TRIPLES = 12
PHASES = [k * np.pi / 4 for k in range(8)]
KINDS = ["marked", "control"]
SHOTS = 4000                      # per circuit and part; fixed from the pilot (section 4)
MIN_QUOTA = 30
RO_MAX, CZ_MAX = 0.03, 0.01
LEVEL = 0.01


# ---------------------------------------------------------------- triples and circuits

def pick_triples(backend, props):
    """Signal and witness on a clean coupler (readout <= 3%, cz <= 1%), lowest cz error first; the coin is a clean qubit.
    No qubit of a triple touches a qubit of another triple."""
    good = {q for q in range(backend.num_qubits) if props.is_qubit_operational(q) and props.readout_error(q) <= RO_MAX}
    nbr, edges = {}, []
    for a, c in backend.coupling_map.get_edges():
        nbr.setdefault(a, set()).add(c); nbr.setdefault(c, set()).add(a)
        if a < c and a in good and c in good:
            try:
                e = props.gate_error("cz", [a, c])
            except Exception:
                continue
            if e <= CZ_MAX:
                edges.append((e, a, c))
    used = set()
    def zone(qs):
        z = set(qs)
        for q in qs:
            z |= nbr.get(q, set())
        return z
    pairs = []
    for e, a, c in sorted(edges):
        if zone([a, c]) & used:
            continue
        pairs.append((a, c)); used |= {a, c}
        if len(pairs) == N_TRIPLES:
            break
    triples = []
    for a, c in pairs:
        coin = next((q for q in sorted(good, key=lambda q: props.readout_error(q))
                     if q not in used and not (zone([q]) & used)), None)
        if coin is None:
            break
        used.add(coin); triples.append([a, c, coin])
    return triples


def build(kind, phase, triples, nq, measure_all_at_end=False):
    """Per triple (S, W, C): S in two paths (H); if marked, W records the path (CX); phase on S; paths recombined (H);
    S measured. Then the coin C is drawn (H, measure); if it gives 1, W is erased (H), else left as is; W measured."""
    from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister
    qr = QuantumRegister(nq, "q"); cr = ClassicalRegister(3 * len(triples), "c")
    qc = QuantumCircuit(qr, cr)
    for s, w, c in triples:
        qc.h(s)
        if kind == "marked":
            qc.cx(s, w)
        qc.rz(phase, s); qc.h(s)
    for k, (s, w, c) in enumerate(triples):
        qc.measure(s, cr[3 * k])                       # the signal is recorded first
    qc.barrier()
    for k, (s, w, c) in enumerate(triples):
        qc.h(c); qc.measure(c, cr[3 * k + 1])          # then the choice is drawn
    for k, (s, w, c) in enumerate(triples):
        if measure_all_at_end:
            pass
        else:
            with qc.if_test((cr[3 * k + 1], 1)):
                qc.h(w)                                # erase: read the witness in the other basis
    for k, (s, w, c) in enumerate(triples):
        qc.measure(w, cr[3 * k + 2])
    qc.metadata = {"kind": kind, "phase_index": PHASES.index(phase)}
    return qc


def circuits(backend, triples, reverse=False):
    from qiskit import transpile
    items = [build(k, ph, triples, backend.num_qubits) for k in KINDS for ph in PHASES]
    items = [transpile(c, backend, optimization_level=1, initial_layout=list(range(backend.num_qubits)), seed_transpiler=1)
             for c in items]
    return items[::-1] if reverse else items


def ideal_check():
    """Exact values on one triple, with the coin and the feed forward written as a controlled H (same statistics)."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Statevector
    rows = []
    for kind in KINDS:
        for ph in PHASES:
            qc = QuantumCircuit(3)       # 0 = S, 1 = W, 2 = C
            qc.h(0)
            if kind == "marked":
                qc.cx(0, 1)
            qc.rz(ph, 0); qc.h(0); qc.h(2); qc.ch(2, 1)
            p = Statevector(qc).probabilities([0, 1, 2])    # index = S + 2 W + 4 C
            P = p.reshape(2, 2, 2)                          # [C, W, S]
            ps1 = {c: P[c, :, 1].sum() / P[c].sum() for c in (0, 1)}
            fr = P[1, 0, 0] / P[1, 0].sum()                 # P(S=0 | erase, W=0)
            rows.append((kind, round(ph, 3), round(ps1[0], 4), round(ps1[1], 4), round(fr, 4)))
    return rows


def require_seal():
    o = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in o.stdout + o.stderr:
        sys.exit("Refused: the eraser protocol is not anchored in a Bitcoin block yet.")


def _run(account, cs, shots, out, label):
    from collect import connect, now, remaining_seconds
    from qiskit_ibm_runtime import SamplerV2
    s = connect(account); b = s.backend(BACKEND)
    props = b.properties(refresh=True)
    left = remaining_seconds(s)[0]
    print(f"{len(cs)} circuits x {shots} shots; quota left {left} s")
    if left is not None and left < MIN_QUOTA and label != "pilot":
        sys.exit("Refused: not enough quota.")
    job = SamplerV2(mode=b).run(cs, shots=shots)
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
    json.dump({"protocol": "eraser v1.0", "label": label, "account": account, "job_id": job.job_id(), "submitted_utc": sub,
               "finished_utc": now(), "shots": shots, "circuits": meta, "metrics": metrics},
              open(out / "job.json", "w"), indent=1, default=str)
    json.dump(props.to_dict(), open(out / "calibration.json", "w"), default=str)
    print(f"Saved {label}. Quota left: {remaining_seconds(s)[0]} s; billed {metrics.get('usage', {}).get('quantum_seconds', metrics.get('usage'))}")


def design(b=None, props=None):
    p = DATA / "design.json"
    if p.exists():
        return json.load(open(p))["triples"]
    from collect import now
    t = pick_triples(b, props)
    DATA.mkdir(parents=True, exist_ok=True)
    json.dump({"backend": BACKEND, "triples": t, "picked_utc": now()}, open(p, "w"), indent=1)
    return t


def check():
    from collect import connect
    for r in ideal_check():
        print("  ideal", r)
    s = connect(7); b = s.backend(BACKEND)
    t = pick_triples(b, b.properties(refresh=True))
    print(f"{len(t)} triples: {t}")
    cs = circuits(b, t)
    print(" ", cs[0].metadata, dict(cs[0].count_ops()), "depth", cs[0].depth())


def pilot(account):
    """Section 4: measures the cost of a shot. Its data is never analyzed."""
    from collect import connect
    s = connect(account); b = s.backend(BACKEND)
    t = pick_triples(b, b.properties(refresh=True))
    cs = circuits(b, t)[:1]
    _run(account, cs, 1000, ROOT / "data" / "eraser_pilot", "pilot")


def collect(account, part):
    require_seal()
    from collect import connect
    s = connect(account); b = s.backend(BACKEND)
    out = DATA / f"part{part}"
    if out.exists():
        sys.exit(f"Part {part} already collected.")
    t = design(b, b.properties(refresh=True))
    _run(account, circuits(b, t, reverse=(part == 2)), SHOTS, out, f"part{part}")


# ---------------------------------------------------------------- analysis

def cells_from_data():
    """counts[kind][phase][triple] = array (2 coin, 2 W, 2 S) of counts, both parts added."""
    T = len(json.load(open(DATA / "design.json"))["triples"])
    cnt = {k: np.zeros((8, T, 2, 2, 2)) for k in KINDS}
    for part in (1, 2):
        j = json.load(open(DATA / f"part{part}" / "job.json"))
        for c in j["circuits"]:
            bits = np.unpackbits(np.load(DATA / f"part{part}" / c["file"]), axis=1)[:, ::-1][:, :3 * T]
            S, C, W = bits[:, 0::3], bits[:, 1::3], bits[:, 2::3]
            for cc in (0, 1):
                for ww in (0, 1):
                    for ss in (0, 1):
                        cnt[c["kind"]][c["phase_index"], :, cc, ww, ss] += ((C == cc) & (W == ww) & (S == ss)).sum(0)
    return cnt


def stats(cnt):
    res = {}
    zt = float(norm.isf(LEVEL / 2 / 2))          # T1: 2 tests (mean, fringe shaped), two sided
    cosph = np.cos(PHASES)
    for kind in KINDS:
        c = cnt[kind]                             # (8, T, coin, W, S)
        n_c = c.sum(axis=(3, 4))                  # (8, T, coin)
        p1 = c[..., 1].sum(axis=3) / n_c          # P(S=1 | coin)   (8, T, coin)
        v = p1 * (1 - p1) / n_c
        d = p1[..., 1] - p1[..., 0]               # erase minus which path, per phase and triple
        vd = v[..., 1] + v[..., 0]
        cells = d.size
        mean, se_mean = d.mean(), np.sqrt(vd.sum()) / cells
        w = np.repeat(cosph[:, None], d.shape[1], 1)
        fr = (d * w).sum() / (w ** 2).sum(); se_fr = np.sqrt((vd * w ** 2).sum()) / (w ** 2).sum()
        # T2: fringes when sorted by the erased witness: P(S=0 | erase, W=0) - P(S=0 | erase, W=1), fitted on cos(phase)
        e = c[:, :, 1]                            # (8, T, W, S)
        q = e[..., 0] / e.sum(-1)                 # P(S=0 | erase, W)
        g = (q[:, :, 0] - q[:, :, 1]).mean(1)     # (8,)
        vis = float((g * cosph).sum() / (cosph ** 2).sum())
        res[kind] = {"T1_mean_shift": float(mean), "T1_mean_z": float(mean / se_mean),
                     "T1_fringe_shift": float(fr), "T1_fringe_z": float(fr / se_fr),
                     "T2_visibility_sorted": vis, "share_S1_by_phase": p1.mean(axis=(1, 2)).tolist()}
    m = res["marked"]
    res["z_level"] = zt
    res["chain_ok"] = bool(m["T2_visibility_sorted"] > 0.3)
    res["T1_flag"] = bool(abs(m["T1_mean_z"]) > zt or abs(m["T1_fringe_z"]) > zt)
    if not res["chain_ok"]:
        res["verdict"] = "inconclusive: no fringes when sorted by the erased witness"
    elif res["T1_flag"]:
        res["verdict"] = "candidate: the later choice shows in the recorded signal"
    else:
        res["verdict"] = "H0 kept: the past does not know the later choice"
    return res


def analyze():
    res = stats(cells_from_data())
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / "result.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


# ---------------------------------------------------------------- self test

def sim(rng, T=N_TRIPLES, shots=2 * SHOTS, vis=0.85, leak=0.0, ro=0.02):
    """Ideal statistics with a fringe visibility, readout flips, and optionally a leak: with erase, S's marginal
    gets fringes of size leak * cos(phase)."""
    cnt = {k: np.zeros((8, T, 2, 2, 2)) for k in KINDS}
    for kind in KINDS:
        for i, ph in enumerate(PHASES):
            for t in range(T):
                v = np.clip(vis + rng.normal(0, 0.03), 0, 1)
                for coin in (0, 1):
                    n = rng.binomial(shots, 0.5) if coin else shots - rng.binomial(shots, 0.5)
                    P = np.zeros((2, 2))               # [W, S]
                    if kind == "marked":
                        if coin:                       # erase: fringes in S, opposite for W = 0 and W = 1
                            for wv in (0, 1):
                                s0 = 0.5 * (1 + v * np.cos(ph) * (1 if wv == 0 else -1))
                                P[wv] = [0.5 * s0, 0.5 * (1 - s0)]
                            P[:, 0] += leak * np.cos(ph) / 2; P[:, 1] -= leak * np.cos(ph) / 2
                        else:                          # which path: S and W agree, no fringes
                            P[0, 0] = P[1, 1] = 0.5 * (0.5 + 0.5 * v); P[0, 1] = P[1, 0] = 0.5 * (0.5 - 0.5 * v)
                    else:                              # not marked: fringes in S directly, W independent
                        s0 = 0.5 * (1 + v * np.cos(ph))
                        P[:, 0] = 0.5 * s0; P[:, 1] = 0.5 * (1 - s0)
                    P = np.clip(P, 0, 1); P /= P.sum()
                    R = np.array([[1 - ro, ro], [ro, 1 - ro]])
                    P = R.T @ P @ R
                    cnt[kind][i, t, coin] = rng.multinomial(n, P.ravel() / P.sum()).reshape(2, 2)
    return cnt


def selftest():
    rng = np.random.default_rng(20261210)
    out = {}
    for name, kw, n in (("no leak", {}, 40), ("leak 2%", {"leak": 0.02}, 20), ("leak 1%", {"leak": 0.01}, 20),
                        ("leak 0.5%", {"leak": 0.005}, 20)):
        rs = [stats(sim(rng, **kw)) for _ in range(n)]
        flags = sum(r["T1_flag"] for r in rs); ok = sum(r["chain_ok"] for r in rs)
        out[name] = {"T1_flagged": f"{flags}/{n}", "chain_ok": f"{ok}/{n}"}
        print(f"{name}: T1 flagged {flags}/{n}, chain ok {ok}/{n}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT / "selftest.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "pilot", "collect", "analyze", "selftest"])
    ap.add_argument("--account", type=int, default=2)
    ap.add_argument("--part", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "collect":
        collect(a.account, a.part)
    elif a.cmd == "pilot":
        pilot(a.account)
    else:
        {"check": check, "analyze": analyze, "selftest": selftest}[a.cmd]()
