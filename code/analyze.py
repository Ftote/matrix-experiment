"""Tests (protocol section 6).

- NIST SP 800-22: official C code (sts 2.1.2), 100 sequences of 1,000,000 bits, run in Docker.
- TestU01 Rabbit and Alphabit on the whole extracted file, run in Docker.
- Compression with xz and zstd at maximum settings.
- Correlation map on the raw (shots, qubits) data: between qubits, between
  consecutive shots, and across jobs (drift).
"""

import lzma
import math
import re
import subprocess
from pathlib import Path

import numpy as np
import zstandard
from scipy import stats

DOCKER_IMAGE = "matrix-tests"
STS_DIR = "/opt/sts-2.1.2/sts-2.1.2"
NIST_SEQ_BITS = 1_000_000
NIST_SEQUENCES = 100
ALPHA = 0.01


# ---------------------------------------------------------------- correlations

class CorrelationMap:
    """Streaming statistics over raw jobs, so huge datasets never sit in memory."""

    def __init__(self, qubits):
        self.q = qubits
        self.n = 0
        self.sum = np.zeros(qubits)
        self.cross = np.zeros((qubits, qubits))
        self.lag_n = 0
        self.lag_sum_a = np.zeros(qubits)
        self.lag_sum_b = np.zeros(qubits)
        self.lag_cross = np.zeros(qubits)
        self.lag_sq_a = np.zeros(qubits)
        self.lag_sq_b = np.zeros(qubits)
        self.job_ones = []
        self.job_shots = []

    def add(self, job):
        x = job.astype(np.float64)
        self.n += x.shape[0]
        self.sum += x.sum(0)
        self.cross += x.T @ x
        a, b = x[:-1], x[1:]  # consecutive shots inside the job
        self.lag_n += a.shape[0]
        self.lag_sum_a += a.sum(0)
        self.lag_sum_b += b.sum(0)
        self.lag_cross += (a * b).sum(0)
        self.lag_sq_a += (a * a).sum(0)
        self.lag_sq_b += (b * b).sum(0)
        self.job_ones.append(x.sum(0))
        self.job_shots.append(x.shape[0])

    @staticmethod
    def _p_from_r(r, n):
        # for large n, r * sqrt(n) is standard normal under independence
        z = np.abs(r) * math.sqrt(n)
        return 2 * stats.norm.sf(z)

    def result(self):
        n, q = self.n, self.q
        mean = self.sum / n
        cov = self.cross / n - np.outer(mean, mean)
        sd = np.sqrt(np.diag(cov))
        with np.errstate(invalid="ignore", divide="ignore"):
            corr = cov / np.outer(sd, sd)
        iu = np.triu_indices(q, 1)
        pair_r = corr[iu]
        pair_p = self._p_from_r(pair_r, n)

        m = self.lag_n
        ma, mb = self.lag_sum_a / m, self.lag_sum_b / m
        lag_cov = self.lag_cross / m - ma * mb
        lag_sd = np.sqrt((self.lag_sq_a / m - ma**2) * (self.lag_sq_b / m - mb**2))
        with np.errstate(invalid="ignore", divide="ignore"):
            lag_r = lag_cov / lag_sd
        lag_p = self._p_from_r(lag_r, m)

        # drift: are the ones spread evenly across jobs, per qubit? (chi-square homogeneity)
        ones = np.array(self.job_ones)            # (jobs, qubits)
        shots = np.array(self.job_shots)[:, None]  # (jobs, 1)
        drift_p = np.full(q, np.nan)
        if ones.shape[0] > 1:
            for j in range(q):
                table = np.stack([ones[:, j], shots[:, 0] - ones[:, j]])
                if (table.sum(1) > 0).all():
                    drift_p[j] = stats.chi2_contingency(table)[1]

        all_p = np.concatenate([pair_p, lag_p, drift_p[~np.isnan(drift_p)]])
        n_tests = int(np.sum(~np.isnan(all_p)))
        threshold = ALPHA / n_tests  # Bonferroni
        worst_pair = int(np.nanargmin(pair_p))
        return {
            "shots": int(n),
            "qubits": int(q),
            "ones_fraction_per_qubit": mean.round(6).tolist(),
            "ones_fraction_overall": float(mean.mean()),
            "tests": n_tests,
            "bonferroni_threshold": threshold,
            "pairs_significant": int(np.sum(pair_p < threshold)),
            "lag1_significant": int(np.sum(lag_p < threshold)),
            "drift_significant": int(np.nansum(drift_p < threshold)),
            "strongest_pair": {
                "qubits": [int(iu[0][worst_pair]), int(iu[1][worst_pair])],
                "r": float(pair_r[worst_pair]),
                "p": float(pair_p[worst_pair]),
            },
            "strongest_lag1": {
                "qubit": int(np.nanargmin(lag_p)),
                "r": float(lag_r[np.nanargmin(lag_p)]),
                "p": float(np.nanmin(lag_p)),
            },
            "passed": bool(np.all(all_p[~np.isnan(all_p)] >= threshold)),
        }


# ---------------------------------------------------------------- compression

def compression(path):
    data = Path(path).read_bytes()
    xz = len(lzma.compress(data, preset=9 | lzma.PRESET_EXTREME))
    zs = len(zstandard.ZstdCompressor(level=22).compress(data))
    return {
        "original_bytes": len(data),
        "xz_bytes": xz,
        "zstd_bytes": zs,
        "passed": xz >= len(data) and zs >= len(data),
    }


# ---------------------------------------------------------------- docker helpers

def _docker(workdir, command, timeout):
    workdir = Path(workdir).resolve()
    return subprocess.run(
        ["docker", "run", "--rm", "-v", f"{workdir}:/work", DOCKER_IMAGE, "sh", "-c", command],
        capture_output=True, text=True, timeout=timeout,
    )


# ---------------------------------------------------------------- NIST SP 800-22

def nist(path, out_dir, sequences=NIST_SEQUENCES):
    """Runs the official assess program; answers its prompts through stdin."""
    path, out_dir = Path(path), Path(out_dir)
    answers = "0\\n/work/{f}\\n1\\n0\\n{n}\\n1\\n".format(f=path.name, n=sequences)
    cmd = (
        # assess returns 1 even on success, so its exit code is ignored and the report is checked instead
        f"cd {STS_DIR} && (printf '{answers}' | ./assess {NIST_SEQ_BITS} > /dev/null; true) && "
        f"mkdir -p /work/{out_dir.name} && cp experiments/AlgorithmTesting/finalAnalysisReport.txt /work/{out_dir.name}/"
    )
    proc = _docker(path.parent, cmd, timeout=6 * 3600)
    report = path.parent / out_dir.name / "finalAnalysisReport.txt"
    if proc.returncode != 0 or not report.exists() or "RandomExcursions" not in report.read_text():
        raise RuntimeError(f"NIST run failed: {proc.stderr[-2000:]}")
    return parse_nist(report.read_text())


_NIST_LINE = re.compile(
    r"^\s*(?:\d+\s+){10}(?P<pv>[0-9.]+|-+)\s*(?P<pv_flag>\*?)\s+(?P<ok>\d+)/(?P<total>\d+)\s*(?P<prop_flag>\*?)\s+(?P<name>\w+)"
)


def parse_nist(text):
    """One row per subtest. A '*' marks a failed uniformity or proportion check."""
    rows = []
    for line in text.splitlines():
        m = _NIST_LINE.match(line)
        if m:
            rows.append({
                "test": m["name"],
                "uniformity_p": None if m["pv"].startswith("-") else float(m["pv"]),
                "passed_sequences": int(m["ok"]),
                "sequences": int(m["total"]),
                "uniformity_failed": m["pv_flag"] == "*",
                "proportion_failed": m["prop_flag"] == "*",
            })
    per_test = {}
    for r in rows:
        t = per_test.setdefault(r["test"], {"subtests": 0, "flagged": 0})
        t["subtests"] += 1
        t["flagged"] += int(r["uniformity_failed"] or r["proportion_failed"])
    return {"subtests": len(rows), "flagged": sum(t["flagged"] for t in per_test.values()),
            "per_test": per_test, "rows": rows}


# ---------------------------------------------------------------- TestU01

_U01_COUNT = re.compile(r"Number of statistics:\s+(\d+)")
_U01_FAIL = re.compile(r"^\s*\d+\s+(.+?)\s{2,}(eps|1 - eps1|[0-9.e\-]+|1\s*-\s*[0-9.e\-]+)\s*$")


def testu01(path, battery, nbits, out_dir):
    path, out_dir = Path(path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = _docker(path.parent, f"testu01_run {battery} /work/{path.name} {nbits}", timeout=6 * 3600)
    (out_dir / f"testu01_{battery}.txt").write_text(proc.stdout)
    if proc.returncode != 0:
        raise RuntimeError(f"TestU01 {battery} failed: {proc.stderr[-2000:]}")
    return parse_testu01(proc.stdout)


def _u01_p(value):
    v = value.replace(" ", "")
    if v == "eps":
        return 1e-300
    if v.startswith("1-eps"):
        return 1 - 1e-15
    if v.startswith("1-"):
        return 1 - float(v[2:])
    return float(v)


def parse_testu01(text):
    """TestU01 lists only the p values outside [0.001, 0.999]. Protocol: a value counts as a
    failure only beyond the same bounds divided by the number of statistics (Bonferroni)."""
    count = int(_U01_COUNT.search(text).group(1)) if _U01_COUNT.search(text) else None
    flagged = []
    if "All tests were passed" not in text:
        section = text.split("gave p-values outside", 1)[-1]
        for line in section.splitlines():
            m = _U01_FAIL.match(line)
            if m:
                flagged.append({"test": m[1].strip(), "p": _u01_p(m[2])})
    bound = 0.001 / count if count else 0.001
    failures = [f for f in flagged if f["p"] < bound or f["p"] > 1 - bound]
    return {"statistics": count, "flagged": flagged, "failures": failures,
            "passed": len(failures) == 0}


# ---------------------------------------------------------------- independence test (protocol v1.1)

INDEPENDENCE_LENGTHS = (2, 3, 4, 5, 6, 8)


def independence(path, qubits, bits=None):
    """Bias-aware serial test on the raw stream.

    Model under H0: every bit is independent and is 1 with probability p[q] for its qubit q,
    p estimated from the stream itself. For each block length L, the stream is cut into
    consecutive non-overlapping blocks of L bits. The expected count of each of the 2^L
    patterns is computed exactly under the model (each block's probability depends on the
    qubits its bits come from), summed over all blocks, and compared with the observed counts
    (chi-square, 2^L - 1 degrees of freedom). Dependence between neighbouring bits shows up;
    a constant or per-qubit bias does not. Bonferroni across the block lengths.
    """
    data = np.unpackbits(np.fromfile(path, dtype=np.uint8))
    if bits is not None:
        data = data[:bits]
    n = len(data)
    qubit_of = np.arange(n) % qubits
    p = np.bincount(qubit_of, weights=data, minlength=qubits) / np.bincount(qubit_of, minlength=qubits)
    out = {"bits": int(n), "ones_fraction_per_qubit_min": float(p.min()),
           "ones_fraction_per_qubit_max": float(p.max()), "lengths": {}}
    for L in INDEPENDENCE_LENGTHS:
        nb = n // L
        blocks = data[: nb * L].reshape(nb, L).astype(np.int64)
        pattern = blocks @ (1 << np.arange(L - 1, -1, -1))
        cells = 1 << L
        observed = np.bincount(pattern, minlength=cells).astype(np.float64)
        starts = np.bincount((np.arange(nb) * L) % qubits, minlength=qubits)  # blocks per first qubit
        bitsmat = (np.arange(cells)[:, None] >> np.arange(L - 1, -1, -1)) & 1  # (cells, L)
        expected = np.zeros(cells)
        for g in np.nonzero(starts)[0]:
            pq = p[(g + np.arange(L)) % qubits]
            expected += starts[g] * np.prod(np.where(bitsmat == 1, pq, 1 - pq), axis=1)
        chi = float(np.sum((observed - expected) ** 2 / expected))
        out["lengths"][str(L)] = {"chi2": chi, "dof": cells - 1, "p": float(stats.chi2.sf(chi, cells - 1))}
    out["threshold"] = ALPHA / len(INDEPENDENCE_LENGTHS)
    out["passed"] = min(v["p"] for v in out["lengths"].values()) >= out["threshold"]
    return out
