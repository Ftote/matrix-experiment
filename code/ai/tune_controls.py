"""Method tuning on CONTROLS ONLY (protocol AI section 6): can a network reach the
count-table ceiling on RANDU (about 50.06%)? usage: python tune_controls.py <window> <hidden> <lr> <steps>"""
import sys, math, time, numpy as np, torch, torch.nn as nn, torch.nn.functional as F
import ai_data, ai_run
W, H, LR, STEPS = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
torch.manual_seed(2026); torch.set_num_threads(8)
class M(nn.Module):
    rf = W
    def __init__(s):
        super().__init__(); s.net = nn.Sequential(nn.Conv1d(1, H, W), nn.ReLU(), nn.Conv1d(H, H, 1), nn.ReLU(), nn.Conv1d(H, 1, 1))
        nn.init.zeros_(s.net[-1].weight); nn.init.zeros_(s.net[-1].bias)  # start at exactly 50%
    def forward(s, x): return s.net(x)
for name in ("C1a", "C3a"):
    s = ai_data.stream(name, "raw"); N = len(s); tr = N * 20 // 26
    m = M(); opt = (torch.optim.SGD(m.parameters(), lr=-LR) if LR < 0 else torch.optim.Adam(m.parameters(), lr=LR)); rng = np.random.default_rng(2026); t = time.time()
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda k: 1 - k / STEPS)  # linear decay to 0
    for k in range(STEPS):
        x, y = ai_run.chunk_batch(s, rng.integers(0, tr - W - 4096, 64), W, 4096)
        l = F.binary_cross_entropy_with_logits(m(x)[:, 0, :], y); opt.zero_grad(); l.backward(); opt.step(); sched.step()
    r, n, ll = ai_run.eval_stream(m, s, N * 22 // 26, N)
    print(f"{name} window={W} hidden={H} lr={LR} steps={STEPS}: held-out acc {r/n:.6f} z={(r-n/2)/math.sqrt(n/4):+.1f} logloss {ll:.7f}  ({time.time()-t:.0f}s)", flush=True)
