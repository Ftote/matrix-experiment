"""AI follow-up (PROTOCOL_AI_v1.0.md): train a predictor on one dataset, test it on
held-out jobs of the same dataset and on all of another dataset.

usage:
  python ai_run.py A --model mlp --train C1a --cross C1b --kind raw
  python ai_run.py B --train C4_Q1 --cross C3a

Challenge A (sections 4 and 6): next bit of a stream from the previous bits.
  mlp: 128 previous bits, two hidden layers of 256 (written as convolutions so
       every position of a chunk is predicted at once; same function).
  cnn: causal dilated convolutions, 5 layers, 64 channels, kernel 4,
       dilations 1, 4, 16, 64, 256: sees exactly 1,024 previous bits.
  Split of the 100M-bit stream: train 0..20/26, validation 20/26..22/26,
  test 22/26..end; cross test: the whole other stream.
  Score: accuracy, one-sided binomial z against 50%.

Challenge B: qubit j at shot t from the other qubits at shot t (no qubit sees
  itself) and all qubits at shots t-1..t-4 of the same job.
  Jobs 0-19 train, 20-21 validation, 22-25 test; cross test: all 26 jobs of the
  other dataset. On every test set the baseline is each qubit's own fraction of
  1s on that test set, and the model gets a per-qubit offset refitted on that
  test set: both know the bias exactly, so only structure beyond it can count.
  Score: per-shot gain in log-loss (bits, summed over qubits), one-sided z.

Results: data/ai/results/<challenge>_<model>_<train>_<kind>.json
"""

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy import stats

import ai_data

ALPHA = 0.01 / 30  # Bonferroni, protocol section 7
SEED = 2026
LR = 1e-3
CHUNKS, CHUNK = 64, 4096          # one step = 64 chunks x 4,096 predictions (A)
BATCH_B = 8192                    # shots per step (B)
CHECK_EVERY, PATIENCE = 25, 4     # early stopping on validation log-loss
OUT = ai_data.ROOT / "data" / "ai" / "results"
torch.manual_seed(SEED)
np.random.seed(SEED)


def z_to_p(z):
    return float(stats.norm.sf(z))


# ------------------------------------------------------------------ challenge A

class MLP(nn.Module):
    rf = 128

    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Conv1d(1, 256, 128), nn.ReLU(), nn.Conv1d(256, 256, 1), nn.ReLU(),
                                 nn.Conv1d(256, 1, 1))

    def forward(self, x):
        return self.net(x)


class CNN(nn.Module):
    rf = 1024

    def __init__(self):
        super().__init__()
        layers, ch = [], 1
        for d in (1, 4, 16, 64, 256):
            layers += [nn.Conv1d(ch, 64, 4, dilation=d), nn.ReLU()]
            ch = 64
        self.net = nn.Sequential(*layers, nn.Conv1d(64, 1, 1))
        assert 1 + 3 * (1 + 4 + 16 + 64 + 256) == self.rf

    def forward(self, x):
        return self.net(x)


def chunk_batch(s, starts, rf, length):
    """Inputs (B, 1, rf - 1 + length) in +-1 and targets (B, length): output i of a chunk
    sees bits [start+i, start+i+rf) and predicts bit start+i+rf."""
    x = np.stack([s[a:a + rf - 1 + length] for a in starts]).astype(np.float32)
    y = np.stack([s[a + rf:a + rf + length] for a in starts]).astype(np.float32)
    return torch.from_numpy(2 * x[:, None, :] - 1), torch.from_numpy(y)


def eval_stream(model, s, lo, hi):
    """Accuracy and log-loss on predictions of bits lo+rf .. hi-1."""
    rf, length = model.rf, 1 << 18
    right = n = 0
    loss = 0.0
    model.eval()
    with torch.no_grad():
        for a in range(lo, hi - rf, length):
            ln = min(length, hi - rf - a)
            x, y = chunk_batch(s, [a], rf, ln)
            z = model(x[:, :, :rf - 1 + ln])[:, 0, :ln]
            right += int(((z > 0).float() == y).sum())
            loss += float(F.binary_cross_entropy_with_logits(z, y, reduction="sum"))
            n += ln
    model.train()
    return right, n, loss / n / math.log(2)


def run_a(a):
    model = {"mlp": MLP, "cnn": CNN}[a.model]()
    s = ai_data.stream(a.train, a.kind)
    N = len(s)
    tr, va = N * 20 // 26, N * 22 // 26
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    rf = model.rf
    rng = np.random.default_rng(SEED)
    steps_per_pass = tr // (CHUNKS * CHUNK)
    val_hi = tr + 4_000_000  # fixed validation subset for early stopping
    best, best_state, bad, step, t0 = float("inf"), None, 0, 0, time.time()
    log = []
    while step < steps_per_pass:  # at most one pass (protocol section 6)
        starts = rng.integers(0, tr - rf - CHUNK, CHUNKS)
        x, y = chunk_batch(s, starts, rf, CHUNK)
        loss = F.binary_cross_entropy_with_logits(model(x)[:, 0, :], y)
        opt.zero_grad(); loss.backward(); opt.step(); step += 1
        if step % CHECK_EVERY == 0:
            _, _, vl = eval_stream(model, s, tr, val_hi)
            log.append((step, round(time.time() - t0), vl))
            print(f"  step {step}/{steps_per_pass}  train {loss.item() / math.log(2):.6f}  val {vl:.6f} bits", flush=True)
            if vl < best - 1e-6:
                best, bad = vl, 0
                best_state = {k: v.clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= PATIENCE:
                    break
    if best_state:
        model.load_state_dict(best_state)
    res = {"challenge": "A", "model": a.model, "kind": a.kind, "train": a.train, "steps": step,
           "train_seconds": round(time.time() - t0), "val_log": log, "tests": {}}
    tests = [(f"{a.train} held-out", s, va, N)]
    if a.cross:
        tests.append((f"{a.cross} (other)", ai_data.stream(a.cross, a.kind), 0, a.cross_bits or N))
    for label, st, lo, hi in tests:
        right, n, ll = eval_stream(model, st, lo, hi)
        acc = right / n
        z = (right - n / 2) / math.sqrt(n / 4)
        p = z_to_p(z)
        res["tests"][label] = {"predictions": n, "accuracy": acc, "log_loss_bits": ll, "z": z, "p": p,
                               "significant": p < ALPHA}
        print(f"  TEST {label}: accuracy {acc:.6f} on {n:,}  z={z:+.2f}  p={p:.2e}  "
              f"{'SIGNIFICANT' if p < ALPHA else 'not significant'}", flush=True)
    return res, model


# ------------------------------------------------------------------ challenge B

LAGS, Q = 4, ai_data.QUBITS


class ModelB(nn.Module):
    def __init__(self):
        super().__init__()
        self.b = nn.Parameter(torch.zeros(Q))
        self.W = nn.Parameter(torch.zeros(Q, Q))
        self.register_buffer("mask", 1 - torch.eye(Q))
        self.past = nn.Sequential(nn.Linear(LAGS * Q, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(),
                                  nn.Linear(256, Q))

    def forward(self, cur, past):
        return self.b + cur @ (self.W * self.mask).T + self.past(past)


def shots_b(job, idx):
    """For shot indices idx (>= LAGS) of one job: target (n, Q), current +-1 (n, Q), past +-1 (n, LAGS*Q)."""
    y = np.asarray(job[idx], dtype=np.float32)
    past = np.concatenate([np.asarray(job[idx - k], dtype=np.float32) for k in range(1, LAGS + 1)], axis=1)
    return torch.from_numpy(y), torch.from_numpy(2 * y - 1), torch.from_numpy(2 * past - 1)


def bce_bits(z, y):
    return F.binary_cross_entropy_with_logits(z, y, reduction="none") / math.log(2)


def eval_b(model, job_list):
    """Per-shot gain over the bias baseline, both with the bias of this test set.
    Streams over the data (several passes) so the test set never sits in memory."""
    def batches():
        for job in job_list:
            idx = np.arange(LAGS, job.shape[0])
            for c in range(0, len(idx), 50_000):
                y, cur, past = shots_b(job, idx[c:c + 50_000])
                yield model(cur, past), y

    model.eval()
    with torch.no_grad():
        ones = torch.zeros(Q, dtype=torch.float64); n = 0
        for _, y in batches():
            ones += y.sum(0).double(); n += len(y)
        p = (ones / n).clamp(1e-6, 1 - 1e-6).float()
        base_logit = torch.log(p / (1 - p))
        off = torch.zeros(Q)
        for _ in range(6):  # Newton steps: per-qubit offset fitted on this test set
            g = torch.zeros(Q, dtype=torch.float64); h = torch.zeros(Q, dtype=torch.float64)
            for z, y in batches():
                s_ = torch.sigmoid(z + off)
                g += (s_ - y).sum(0).double(); h += (s_ * (1 - s_)).sum(0).double()
            off -= (g / h.clamp_min(1e-9)).float()
        tot = tot2 = 0.0
        per_q = torch.zeros(Q, dtype=torch.float64)
        for z, y in batches():
            gain = bce_bits(base_logit.expand_as(y), y) - bce_bits(z + off, y)  # positive = model better
            ps = gain.sum(1).double()
            tot += float(ps.sum()); tot2 += float((ps * ps).sum()); per_q += gain.sum(0).double()
    model.train()
    mean = tot / n
    sd = math.sqrt(max(tot2 / n - mean * mean, 1e-30))
    zsc = mean / (sd / math.sqrt(n))
    per_q = (per_q / n).numpy()
    return {"shots": n, "gain_bits_per_shot": mean, "z": zsc, "p": z_to_p(zsc), "significant": z_to_p(zsc) < ALPHA,
            "top_qubits": [(int(i), float(per_q[i])) for i in np.argsort(-per_q)[:10]]}


def run_b(a):
    model = ModelB()
    J = ai_data.jobs(a.train)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    rng = np.random.default_rng(SEED)
    train_jobs, val_jobs, test_jobs = J[:20], J[20:22], J[22:]
    val = [j[:20_000] for j in val_jobs]
    steps_per_pass = 20 * (ai_data.SHOTS - LAGS) // BATCH_B
    best, best_state, bad, step, t0, log = float("inf"), None, 0, 0, time.time(), []
    while step < steps_per_pass:
        job = train_jobs[rng.integers(20)]
        idx = np.sort(rng.integers(LAGS, job.shape[0], BATCH_B))
        y, cur, past = shots_b(job, idx)
        loss = F.binary_cross_entropy_with_logits(model(cur, past), y)
        opt.zero_grad(); loss.backward(); opt.step(); step += 1
        if step % CHECK_EVERY == 0:
            with torch.no_grad():
                vl = 0.0
                for vj in val:
                    yv, cv, pv = shots_b(vj, np.arange(LAGS, vj.shape[0]))
                    vl += float(bce_bits(model(cv, pv), yv).sum(1).mean())
                vl /= len(val)
            log.append((step, round(time.time() - t0), vl))
            print(f"  step {step}/{steps_per_pass}  val {vl:.6f} bits/shot", flush=True)
            if vl < best - 1e-6:
                best, bad, best_state = vl, 0, {k: v.clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= PATIENCE:
                    break
    if best_state:
        model.load_state_dict(best_state)
    W = (model.W * model.mask).detach()
    Ws = (W + W.T) / 2
    iu = torch.triu_indices(Q, Q, 1)
    vals = Ws[iu[0], iu[1]]
    top = torch.argsort(vals.abs(), descending=True)[:10]
    res = {"challenge": "B", "model": "B", "train": a.train, "steps": step, "train_seconds": round(time.time() - t0),
           "val_log": log, "strongest_same_shot_pairs": [(int(iu[0][k]), int(iu[1][k]), float(vals[k])) for k in top],
           "tests": {}}
    tests = [(f"{a.train} held-out", test_jobs)]
    if a.cross:
        tests.append((f"{a.cross} (other)", ai_data.jobs(a.cross)))
    for label, jl in tests:
        r = eval_b(model, jl)
        res["tests"][label] = r
        print(f"  TEST {label}: gain {r['gain_bits_per_shot']:+.6f} bits/shot on {r['shots']:,} shots  "
              f"z={r['z']:+.2f}  p={r['p']:.2e}  {'SIGNIFICANT' if r['significant'] else 'not significant'}  "
              f"top qubits {[q for q, _ in r['top_qubits'][:5]]}", flush=True)
    print("  strongest same-shot pairs:", res["strongest_same_shot_pairs"][:5])
    return res, model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("challenge", choices=["A", "B"])
    ap.add_argument("--model", choices=["mlp", "cnn"], default="mlp")
    ap.add_argument("--kind", choices=["raw", "extracted"], default="extracted")
    ap.add_argument("--train", required=True)
    ap.add_argument("--cross")
    ap.add_argument("--cross-bits", type=int, help="challenge A: test only the first N bits of the other stream (controls)")
    a = ap.parse_args()
    torch.set_num_threads(8)
    name = f"A_{a.model}_{a.train}_{a.kind}" if a.challenge == "A" else f"B_{a.train}"
    print(f"[{name}] cross={a.cross}", flush=True)
    res, model = run_a(a) if a.challenge == "A" else run_b(a)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1))
    torch.save(model.state_dict(), OUT / f"{name}.pt")


if __name__ == "__main__":
    main()
