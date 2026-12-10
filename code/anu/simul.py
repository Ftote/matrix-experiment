"""Simultaneity test (PROTOCOL_SIMUL_v1.0.md): are two independent quantum sources, IBM and ANU, linked at the same moment?

  python simul.py selftest                          simulated sources only, no request sent
  python simul.py run --run R --account N --backend B   one IBM job + ANU requests during it; refused before the anchor
  python simul.py analyze                           section 5, once both runs are saved
"""
import argparse, json, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
ROOT = HERE.parents[1]
DATA = ROOT / "data" / "simul_v1.0"
OUT = ROOT / "data" / "analysis" / "simul"
PROTOCOL = ROOT / "PROTOCOL_SIMUL_v1.0.md"
SECRET = ROOT / "secret"
OTS_CLI = Path.home() / "AppData/Local/npm-cache/_npx/cc504a31cbc3f36d/node_modules/opentimestamps/ots-cli.js"
ANU_URL = "https://api.quantumnumbers.anu.edu.au?length=1024&type=hex16&size=10"

SHOTS = 100_000
BITS = 1024 * 160               # bits per ANU request (1,024 blocks of 160 bits)
MAX_REQUESTS = 40               # per run
NEAR = 2.0                      # seconds: |lag| <= NEAR counts as "same moment"
FAR = 5.0                       # seconds: |lag| >= FAR counts as "not the same moment" (null)
LEVEL = 0.01
Z_REPLICATE = 2.0
MIN_QUOTA = 35


def utc():
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- collection

def anu_request():
    import urllib.request
    key = (SECRET / "anu-api-key.txt").read_text().strip()
    req = urllib.request.Request(ANU_URL, headers={"x-api-key": key})
    t0 = utc()
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.loads(r.read())
    t1 = utc()
    if not body.get("success"):
        raise RuntimeError(str(body)[:200])
    raw = bytes.fromhex("".join(body["data"]))
    return t0, t1, np.unpackbits(np.frombuffer(raw, dtype=np.uint8))


def require_seal():
    o = subprocess.run(["node", str(OTS_CLI), "info", str(PROTOCOL) + ".ots"], capture_output=True, text=True)
    if "BitcoinBlockHeaderAttestation" not in o.stdout + o.stderr:
        sys.exit("Refused: the simultaneity protocol is not anchored in a Bitcoin block yet.")


def run(run_id, account, backend_name):
    require_seal()
    from collect import connect, build_circuit, unpack, remaining_seconds
    from qiskit_ibm_runtime import SamplerV2
    out = DATA / f"run{run_id}"
    if out.exists():
        sys.exit(f"Run {run_id} already collected.")
    s = connect(account); b = s.backend(backend_name)
    left = remaining_seconds(s)[0]
    print(f"{backend_name}, account {account}, quota left {left} s")
    if left is not None and left < MIN_QUOTA:
        sys.exit("Refused: not enough IBM quota.")
    qc = build_circuit(b)
    job = SamplerV2(mode=b).run([qc], shots=SHOTS)
    print("Sent", job.job_id(), flush=True)
    anu, last, done_after = [], None, 0
    while True:                                   # wait for RUNNING, then 1 ANU request per second
        try:
            st = str(job.status())
        except Exception as e:
            st = last or "UNKNOWN"
        if st != last:
            print(f"  {time.strftime('%H:%M:%S')}  {st}", flush=True); last = st
        if st in ("ERROR", "CANCELLED"):
            sys.exit(f"Job {st}")
        if st in ("RUNNING", "DONE") and len(anu) < MAX_REQUESTS:
            t_next = time.monotonic() + 1.05
            try:
                anu.append(anu_request())
            except Exception as e:
                print("  ANU error", type(e).__name__, str(e)[:100])
            time.sleep(max(0, t_next - time.monotonic()))
            if st == "DONE":
                done_after += 1
                if done_after >= 3:
                    break
            continue
        if st == "DONE":
            break
        time.sleep(1)
    res = job.result()
    out.mkdir(parents=True)
    packed, bits = unpack(res[0].data.meas, b.num_qubits)
    np.save(out / "ibm_packed.npy", packed)
    meta = {}
    try:
        spans = res.metadata["execution"]["execution_spans"]
        meta["spans"] = [{"start": sp.start.isoformat(), "stop": sp.stop.isoformat(), "size": int(sp.size)} for sp in spans]
    except Exception as e:
        meta["spans_error"] = repr(e)
    try:
        meta["metrics"] = job.metrics()
    except Exception as e:
        meta["metrics_error"] = repr(e)
    np.save(out / "anu_bits.npy", np.array([a[2] for a in anu], dtype=np.uint8))
    json.dump({"protocol": "simul v1.0", "run": run_id, "account": account, "backend": backend_name,
               "job_id": job.job_id(), "shots": SHOTS, "qubits": b.num_qubits,
               "anu_times": [[a[0].isoformat(), a[1].isoformat()] for a in anu], **meta},
              open(out / "run.json", "w"), indent=1, default=str)
    print(f"Saved run {run_id}: {len(anu)} ANU requests. IBM quota left {remaining_seconds(s)[0]} s")


# ---------------------------------------------------------------- analysis

def shot_times(rj):
    """UTC seconds of each shot: spread evenly over the execution spans (one span expected)."""
    if rj.get("spans"):
        t, n = [], 0
        for sp in rj["spans"]:
            a = datetime.fromisoformat(sp["start"]).timestamp(); z = datetime.fromisoformat(sp["stop"]).timestamp()
            k = sp["size"] if sp["size"] else SHOTS
            t.append(np.linspace(a, z, k, endpoint=False)); n += k
        return np.concatenate(t)[:SHOTS], "execution spans"
    ts = rj["metrics"]["timestamps"]
    a = datetime.fromisoformat(ts["running"].replace("Z", "+00:00")).timestamp()
    dur = rj["metrics"]["circuits_execution_time_ns"] / 1e9
    return a + np.arange(SHOTS) * dur / SHOTS, "running timestamp (less precise)"


def pairings(ibm_bits, t_shot, anu_bits, anu_t):
    """For every ANU request k and every IBM second window centred at anu_t[k] + lag, the share of agreeing bits.
    Returns arrays (lag, agreement)."""
    lags, agree = [], []
    flat_n = ibm_bits.shape[1]
    need = int(np.ceil(BITS / flat_n))                 # shots needed for one request's worth of bits
    for k, tk in enumerate(anu_t):
        for lag in np.arange(-30, 30.5, 0.5):
            t0 = tk + lag
            i = np.searchsorted(t_shot, t0)
            if i + need > len(t_shot) or i == 0:
                continue
            x = ibm_bits[i: i + need].reshape(-1)[:BITS]
            agree.append(float((x == anu_bits[k]).mean())); lags.append(lag)
    return np.array(lags), np.array(agree)


def statistic(lags, agree):
    """Scan of the lags within +-NEAR seconds (0.5 s steps): each lag compared to the null of far lags (|lag| >= FAR).
    One window is about 0.27 s of shots, so windows 0.5 s apart are independent."""
    far = np.abs(lags) >= FAR
    if far.sum() < 10:
        return None
    m0, sd = agree[far].mean(), agree[far].std(ddof=1)
    scan = {}
    for L in np.arange(-NEAR, NEAR + 0.25, 0.5):
        sel = lags == L
        if sel.sum():
            scan[float(L)] = {"n": int(sel.sum()), "mean": float(agree[sel].mean()),
                              "z": float((agree[sel].mean() - m0) / (sd / np.sqrt(sel.sum())))}
    if not scan:
        return None
    best = max(scan, key=lambda L: abs(scan[L]["z"]))
    return {"far_mean": float(m0), "far_sd": float(sd), "far_pairings": int(far.sum()), "scan": scan,
            "best_lag": best, "z": scan[best]["z"], "lags_tested": len(scan)}


def analyze():
    from collect import unpack as _u
    res = {}
    for r in (1, 2):
        d = DATA / f"run{r}"
        rj = json.load(open(d / "run.json"))
        packed = np.load(d / "ibm_packed.npy")
        bits = np.unpackbits(packed, axis=1)[:, -rj["qubits"]:][:, ::-1]
        t_shot, how = shot_times(rj)
        anu_bits = np.load(d / "anu_bits.npy")
        anu_t = np.array([(datetime.fromisoformat(a).timestamp() + datetime.fromisoformat(b).timestamp()) / 2
                          for a, b in rj["anu_times"]])
        lags, agree = pairings(bits, t_shot, anu_bits, anu_t)
        st = statistic(lags, agree) or {}
        st.update({"backend": rj["backend"], "job_id": rj["job_id"], "anu_requests": len(anu_t), "timing": how,
                   "anu_share_of_1": float(anu_bits.mean()),
                   "profile": {str(l): float(agree[lags == l].mean()) for l in np.unique(lags)}})
        res[f"run{r}"] = st
    n_lags = int(2 * NEAR / 0.5 + 1)
    zstar = float(norm.isf(LEVEL / 2 / n_lags))
    z1 = res["run1"].get("z")
    res["z_level"] = zstar
    z2 = None
    if z1 is not None and res["run2"].get("scan"):
        L = res["run1"]["best_lag"]
        near2 = [v["z"] for l, v in res["run2"]["scan"].items() if abs(float(l) - L) <= 0.5]
        z2 = max(near2, key=lambda z: z * np.sign(z1)) if near2 else None
        res["run2_z_at_run1_lag"] = z2
    if z1 is None or z2 is None:
        res["verdict"] = "inconclusive: the ANU requests did not overlap the IBM shots"
    elif abs(z1) > zstar and np.sign(z2) == np.sign(z1) and abs(z2) > Z_REPLICATE:
        res["verdict"] = "candidate: link at the same moment, replicated"
    elif abs(z1) > zstar:
        res["verdict"] = "flag on run 1, not replicated: H0 kept"
    else:
        res["verdict"] = "H0 kept: no link at the same moment"
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / "result.json", "w"), indent=1)
    print(json.dumps({k: (v if not isinstance(v, dict) else {a: b for a, b in v.items() if a != "profile"})
                      for k, v in res.items()}, indent=1))


# ---------------------------------------------------------------- self test

def sim_run(rng, eps=0.0, offset=0.0, qubits=156):
    """A 26 s IBM job with biased qubits, 30 ANU requests once per second starting 2 s before the shots.
    With eps > 0, a share eps of ANU bits copies the IBM bit shot at the same moment (shifted by offset seconds)."""
    period = 261.19e-6
    t_shot = 1000.0 + np.arange(SHOTS) * period
    p = rng.normal(0.5, 0.01, qubits)
    bits = (rng.random((SHOTS, qubits)) < p).astype(np.uint8)
    anu_t = 998.0 + np.arange(30) * 1.05 + rng.uniform(0, 0.2, 30)
    need = int(np.ceil(BITS / qubits))
    anu = (rng.random((30, BITS)) < 0.5).astype(np.uint8)
    if eps:
        for k, tk in enumerate(anu_t):
            i = np.searchsorted(t_shot, tk + offset)
            if 0 < i and i + need <= SHOTS:
                src = bits[i: i + need].reshape(-1)[:BITS]
                m = rng.random(BITS) < eps
                anu[k, m] = src[m]
    return statistic(*pairings(bits, t_shot, anu, anu_t))


def selftest():
    rng = np.random.default_rng(20261210)
    zstar = norm.isf(LEVEL / 2 / int(2 * NEAR / 0.5 + 1))
    out = {}
    for name, kw, n in (("no link", {}, 40), ("link 0.2%", {"eps": 0.002}, 20), ("link 0.1%", {"eps": 0.001}, 20),
                        ("link 0.05%", {"eps": 0.0005}, 20), ("link 0.2%, timing off by 1.5 s", {"eps": 0.002, "offset": 1.5}, 20)):
        zs = [sim_run(rng, **kw)["z"] for _ in range(n)]
        hits = int(np.sum(np.abs(zs) > zstar))
        out[name] = {"flagged": f"{hits}/{n}", "median_z": float(np.median(zs))}
        print(f"{name}: flagged {hits}/{n}, median z {np.median(zs):.2f}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT / "selftest.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["selftest", "run", "analyze"])
    ap.add_argument("--run", type=int); ap.add_argument("--account", type=int); ap.add_argument("--backend")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.run, a.account, a.backend)
    else:
        {"selftest": selftest, "analyze": analyze}[a.cmd]()
