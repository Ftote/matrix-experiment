"""Cost test, version 1.1 (PROTOCOL_COST_v1.1.md): same as 1.0, on a line of qubits cleaned with the calibration.

  python cost.py check                  builds and compiles all circuits on ibm_fez, checks identical pulses, sends nothing
  python cost.py collect --account N --part P   sends part P (1: instances 1-2, 2: instances 3-4); refused before the anchor
  python cost.py analyze                section 5, once both parts are saved
  python cost.py selftest               the analysis on simulated chips (no real data read)
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from circuits import build, physical_signature

ROOT = HERE.parents[1]
DATA = ROOT / "data" / "cost_v1.1"
OUT = ROOT / "data" / "analysis" / "cost_v1.1"
PROTOCOL = ROOT / "PROTOCOL_COST_v1.1.md"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
BACKEND, SHOTS, MARGIN = "ibm_fez", 1000, 0
NS, DS, TYPES, INSTANCES = [4, 8, 12, 16, 24, 32, 40], [2, 6], ["A", "C", "B"], 4
RO_MAX, CZ_MAX = 0.05, 0.01
FIT_N, TEST_N, LEVEL, BOOT = [4, 8, 12, 16], [24, 32, 40], 0.01 / 12, 10_000


def long_path(edges, src=0, limit=200_000):
    G = {}
    for a, b in edges:
        G.setdefault(a, set()).add(b); G.setdefault(b, set()).add(a)
    best, st, cnt = [src], [(src, [src])], 0
    while st and cnt < limit:
        u, p = st.pop(); cnt += 1
        if len(p) > len(best):
            best = p
        for v in sorted(G[u], key=lambda x: len(G[x])):
            if v not in p:
                st.append((v, p + [v]))
    return best


def design():
    """Line and random index grids, drawn once with os.urandom and saved before anything is sent."""
    f = DATA / "design.json"
    if f.exists():
        return json.loads(f.read_text())
    return None


def clean_line(backend, props):
    """Section 3: keep qubits with readout error <= 5% and couplers with cz error <= 1% (calibration at design time),
    then the longest path found by depth first search from every qubit with a single clean neighbour."""
    good = {q for q in range(backend.num_qubits) if props.is_qubit_operational(q) and props.readout_error(q) <= RO_MAX}
    edges = []
    for a, c in backend.coupling_map.get_edges():
        if a < c and a in good and c in good:
            try:
                if props.gate_error("cz", [a, c]) <= CZ_MAX:
                    edges.append((a, c))
            except Exception:
                pass
    G = {}
    for a, c in edges:
        G.setdefault(a, set()).add(c); G.setdefault(c, set()).add(a)
    best = []
    for s0 in sorted(q for q in G if len(G[q]) == 1):
        p = long_path(edges, s0, limit=400_000)
        if len(p) > len(best):
            best = p
    return best


def make_design(backend, props):
    DATA.mkdir(parents=True, exist_ok=True)
    line = clean_line(backend, props)
    if len(line) < max(NS):
        sys.exit(f"Clean line of {len(line)} qubits only, {max(NS)} needed: stop, nothing sent.")
    seed = int.from_bytes(os.urandom(8), "big")
    rng = np.random.default_rng(seed)
    grids = {f"{i}_{n}_{d}": rng.integers(0, 4, size=(d, n)).tolist() for i in range(INSTANCES) for n in NS for d in DS}
    order_seed = int.from_bytes(os.urandom(8), "big")
    dz = {"backend": backend.name, "line": line, "seed": seed, "grids": grids, "order_seed": order_seed}
    (DATA / "design.json").write_text(json.dumps(dz))
    return dz


def circuits_for(dz, backend, instances):
    from qiskit import transpile
    items = []
    for i in instances:
        for n in NS:
            for d in DS:
                idx = np.array(dz["grids"][f"{i}_{n}_{d}"])
                sigs = {}
                for t in TYPES:
                    qc = build(t, idx, dz["line"][:n], backend.num_qubits)
                    qc.metadata = {"type": t, "instance": i, "n": n, "d": d}
                    tc = transpile(qc, backend, optimization_level=0, initial_layout=list(range(backend.num_qubits)))
                    sigs[t] = physical_signature(tc)
                    items.append(tc)
                if not (sigs["A"] == sigs["C"] == sigs["B"]):
                    sys.exit(f"Pulses differ between types for instance {i}, n={n}, d={d}: stop (section 6.1).")
    rng = np.random.default_rng(dz["order_seed"] + min(instances))
    order = rng.permutation(len(items))
    return [items[k] for k in order]


def require_seal():
    o = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in o.stdout + o.stderr:
        sys.exit("Refused: the cost protocol is not anchored in a Bitcoin block yet.")


def collect(account, part):
    require_seal()
    from collect import connect, now, remaining_seconds
    from qiskit_ibm_runtime import SamplerV2
    s = connect(account); b = s.backend(BACKEND)
    props = b.properties(refresh=True)
    dz = design() or make_design(b, props)
    inst = [0, 1] if part == 1 else [2, 3]
    out = DATA / f"part{part}"
    if out.exists():
        sys.exit(f"Part {part} already collected.")
    circs = circuits_for(dz, b, inst)
    left = remaining_seconds(s)[0]
    print(f"{len(circs)} circuits, {SHOTS} shots each; quota left {left} s")
    if left is not None and left < 2 * 25:
        sys.exit("Refused: less than twice the expected cost of the job (section 4).")
    job = SamplerV2(mode=b).run(circs, shots=SHOTS)
    sub = now()
    print("Sent", job.job_id(), flush=True)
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
    save_part(job, circs, out, account, part, sub, props)
    print(f"Saved part {part}. Quota left: {remaining_seconds(s)[0]} s")


def save_part(job, circs, out, account, part, sub, props, note=""):
    from collect import now
    res = job.result()
    out.mkdir(parents=True, exist_ok=True)
    meta = []
    for k, (c, r) in enumerate(zip(circs, res)):
        arr = getattr(r.data, c.cregs[0].name).array  # (shots, bytes); the register is "c"
        np.save(out / f"c{k:03d}.npy", arr)
        meta.append(dict(c.metadata, file=f"c{k:03d}.npy"))
    try:
        metrics = job.metrics()
    except Exception as e:
        metrics = {"error": type(e).__name__}
    (out / "job.json").write_text(json.dumps({"protocol": "cost v1.0", "account": account, "part": part,
        "job_id": job.job_id(), "submitted_utc": sub, "finished_utc": now(), "shots": SHOTS, "circuits": meta,
        "metrics": metrics, "note": note}, indent=1, default=str))
    (out / "calibration.json").write_text(json.dumps(props.to_dict() if props else None, default=str))


def recover(account, part, job_id):
    """Save a job that ran but was not saved (8 Dec 2026: the result register is "c", not "meas")."""
    from collect import connect
    s = connect(account); b = s.backend(BACKEND)
    dz = design()
    circs = circuits_for(dz, b, [0, 1] if part == 1 else [2, 3])
    job = s.job(job_id)  # v1.1
    m = job.metrics()
    save_part(job, circs, DATA / f"part{part}", account, part, m.get("timestamps", {}).get("created"),
              b.properties(refresh=True), note="saved by recover(): the first save failed on the register name; "
              "calibration taken at recovery time; circuits rebuilt from design.json in the same order")
    print(f"Recovered part {part} from {job_id}")


# ---------------------------------------------------------------- analysis

def all_zero_counts():
    """{(type, inst, n, d): (successes, shots, mean fraction of qubits at 0)}"""
    res = {}
    for part in (1, 2):
        jd = json.loads((DATA / f"part{part}" / "job.json").read_text())
        for c in jd["circuits"]:
            arr = np.load(DATA / f"part{part}" / c["file"])
            bits = np.unpackbits(arr, axis=1)[:, ::-1][:, :c["n"]]  # classical bit j = column j
            w = bits.sum(1)
            res[(c["type"], c["instance"], c["n"], c["d"])] = (int((w == 0).sum()), len(w), float(1 - w.mean() / c["n"]))
    return res


def analyze_counts(res, rng=None, boot=BOOT):
    rng = rng or np.random.default_rng(12345)
    insts = sorted({k[1] for k in res})
    out = {"F": {}, "checks": [], "flags": 0}
    def F(t, n, d, inst_sel, resample):
        s = 0.0
        for i in inst_sel:
            k, m, _ = res[(t, i, n, d)]
            s += (rng.binomial(m, k / m) if resample else k) / m
        return s / len(inst_sel)
    for d in DS:
        for t in TYPES:
            out["F"][f"{t}_d{d}"] = {n: F(t, n, d, insts, False) for n in NS}
    comps = {"entanglement R_E = ln F_C - ln F_A": ("C", "A"), "cost R_B = ln F_B - ln F_C": ("B", "C")}
    for name, (t1, t2) in comps.items():
        for d in DS:
            obs = {n: np.log(F(t1, n, d, insts, False)) - np.log(F(t2, n, d, insts, False))
                   if min(F(t1, n, d, insts, False), F(t2, n, d, insts, False)) > 0 else None for n in NS}
            usable = [n for n in TEST_N if min(F(t1, n, d, insts, False), F(t2, n, d, insts, False)) >= 0.01]
            resid = {n: [] for n in TEST_N}
            for _ in range(boot):
                sel = list(rng.choice(insts, size=len(insts), replace=True))
                vals = {}
                for n in FIT_N + TEST_N:
                    f1, f2 = F(t1, n, d, sel, True), F(t2, n, d, sel, True)
                    vals[n] = np.log(f1) - np.log(f2) if f1 > 0 and f2 > 0 else np.nan
                b, a = np.polyfit(FIT_N, [vals[n] for n in FIT_N], 1)
                for n in TEST_N:
                    resid[n].append(vals[n] - (a + b * n))
            bo, ao = np.polyfit(FIT_N, [obs[n] for n in FIT_N], 1)
            for n in TEST_N:
                r = np.array(resid[n]); r = r[np.isfinite(r)]
                pred = ao + bo * n
                # one sided: share of bootstrap draws at or above the extrapolated line
                p = float((np.sum(r >= 0) + 1) / (len(r) + 1)) if len(r) else 1.0
                ok = n in usable
                flag = ok and p < LEVEL
                out["checks"].append({"comparison": name, "d": d, "n": n, "observed": obs[n], "extrapolated": pred,
                                      "p_below": p, "usable": ok, "flag": flag})
                out["flags"] += int(flag)
    out["verdict"] = "candidate: drop below the trend" if out["flags"] else "H0 kept: no drop below the trend"
    return out


def analyze():
    res = all_zero_counts()
    out = analyze_counts(res)
    out["mean_fraction_at_0"] = {f"{t}_d{d}_n{n}": float(np.mean([res[(t, i, n, d)][2] for i in range(INSTANCES)]))
                                 for t in TYPES for d in DS for n in NS}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cost.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


def simulate(rng, kink=0.0):
    """Local noise: ln F = -(readout + e_type * 2d) * n, a small random spread per instance, binomial shots.
    kink: extra drop of ln F per qubit beyond 16, for type B only (a simulator saving on cost)."""
    e = {"A": 0.002, "C": 0.003, "B": 0.003}
    res = {}
    for t in TYPES:
        for i in range(INSTANCES):
            jitter = rng.normal(0, 0.0003)
            for n in NS:
                for d in DS:
                    lf = -(0.015 + (e[t] + jitter) * 2 * d) * n
                    if t == "B" and n > 16:
                        lf -= kink * (n - 16)
                    res[(t, i, n, d)] = (int(rng.binomial(SHOTS, np.exp(lf))), SHOTS, 0.0)
    return res


def selftest():
    rng = np.random.default_rng(7)
    fp = [analyze_counts(simulate(rng), rng, boot=2000)["flags"] > 0 for _ in range(40)]
    print(f"No saving: {sum(fp)} of 40 simulated chips flagged (should be about 0)")
    for kink in (0.005, 0.01, 0.02):
        hit = [analyze_counts(simulate(rng, kink=kink), rng, boot=2000)["flags"] > 0 for _ in range(20)]
        print(f"Saving, ln F drops {kink} more per qubit beyond 16 for B: {sum(hit)} of 20 flagged")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["check", "collect", "recover", "analyze", "selftest"])
    ap.add_argument("--account", type=int); ap.add_argument("--part", type=int); ap.add_argument("--job")
    a = ap.parse_args()
    if a.what == "check":
        from collect import connect
        b = connect(6).backend(BACKEND)
        dz = {"line": clean_line(b, b.properties(refresh=True)), "order_seed": 0,
              "grids": {f"{i}_{n}_{d}": np.random.default_rng(i).integers(0, 4, size=(d, n)).tolist()
                        for i in range(INSTANCES) for n in NS for d in DS}}
        c = circuits_for(dz, b, [0, 1])
        print(f"OK: {len(c)} circuits, identical pulses across types; clean line of {len(dz['line'])} qubits starts {dz['line'][:8]}")
    elif a.what == "collect":
        collect(a.account, a.part)
    elif a.what == "recover":
        recover(a.account, a.part, a.job)
    elif a.what == "analyze":
        analyze()
    else:
        selftest()
