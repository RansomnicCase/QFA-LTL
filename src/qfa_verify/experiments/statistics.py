"""
Statistics for the benchmark evaluation.

The unit of analysis is the *circuit*: the suite has 6 correct and 18 faulty
circuits, and verdicts are strongly correlated within a circuit (the same
circuit is either detectable under its measurement basis or it is not).
Treating seeds or repetitions as independent samples therefore understates
uncertainty: re-running the same 24 circuits with more seeds cannot shrink
the interval below what 18 buggy / 6 correct circuits support.

This module provides:
  * confusion-matrix metrics (recall, precision, false-failure rate, F1)
  * Wilson and Clopper-Pearson binomial intervals
  * a stratified cluster bootstrap over circuits (correct and buggy circuits
    resampled separately, all runs of a resampled circuit kept together)
  * paired comparisons between two strategies evaluated on the *same* runs:
    exact McNemar on circuit-level verdicts and a paired cluster bootstrap
    on metric differences.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from scipy import stats as _st


# --------------------------------------------------------------------------
# Binomial intervals
# --------------------------------------------------------------------------

def wilson_ci(k: int, n: int, conf: float = 0.95) -> Tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n <= 0:
        return (float("nan"), float("nan"))
    z = _st.norm.ppf(0.5 + conf / 2)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z / denom) * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, center - half), min(1.0, center + half))


def clopper_pearson_ci(k: int, n: int, conf: float = 0.95) -> Tuple[float, float]:
    """Exact (Clopper-Pearson) binomial interval."""
    if n <= 0:
        return (float("nan"), float("nan"))
    a = 1 - conf
    lo = 0.0 if k == 0 else _st.beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else _st.beta.ppf(1 - a / 2, k + 1, n - k)
    return (float(lo), float(hi))


# --------------------------------------------------------------------------
# Confusion-matrix metrics
# --------------------------------------------------------------------------

def confusion(failed: Sequence[bool], is_buggy: Sequence[bool],
              weights: Optional[Sequence[float]] = None) -> Dict[str, float]:
    """Positive class = buggy circuit; a FAIL verdict is a positive prediction."""
    f = np.asarray(failed, dtype=bool)
    b = np.asarray(is_buggy, dtype=bool)
    w = np.ones(len(f)) if weights is None else np.asarray(weights, dtype=float)
    tp = float(w[f & b].sum())
    fp = float(w[f & ~b].sum())
    fn = float(w[~f & b].sum())
    tn = float(w[~f & ~b].sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def metrics_from_confusion(c: Dict[str, float]) -> Dict[str, float]:
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    recall = tp / (tp + fn) if tp + fn > 0 else float("nan")
    precision = tp / (tp + fp) if tp + fp > 0 else float("nan")
    ffr = fp / (fp + tn) if fp + tn > 0 else float("nan")
    if np.isnan(recall) or np.isnan(precision) or recall + precision == 0:
        f1 = 0.0 if (recall == 0 or precision == 0) else float("nan")
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {"recall": recall, "precision": precision,
            "false_failure_rate": ffr, "f1": f1}


METRICS = ("recall", "precision", "false_failure_rate", "f1")


# --------------------------------------------------------------------------
# Per-circuit aggregation
# --------------------------------------------------------------------------

@dataclass
class CircuitTable:
    """Per-circuit fail counts for one strategy (rows aligned across strategies)."""
    names: List[str]
    is_buggy: np.ndarray   # bool, shape (C,)
    n_fail: np.ndarray     # int,  shape (C,)
    n_runs: np.ndarray     # int,  shape (C,)

    @property
    def fail_rate(self) -> np.ndarray:
        return self.n_fail / np.maximum(1, self.n_runs)

    def majority_failed(self) -> np.ndarray:
        """Circuit-level verdict: FAIL if more than half of its runs failed."""
        return self.fail_rate > 0.5


def circuit_table(records: Iterable[dict], circuit_order: Sequence[str]) -> CircuitTable:
    idx = {c: i for i, c in enumerate(circuit_order)}
    C = len(circuit_order)
    nf = np.zeros(C, dtype=int)
    nr = np.zeros(C, dtype=int)
    bug = np.zeros(C, dtype=bool)
    for r in records:
        i = idx[r["circuit"]]
        nr[i] += 1
        nf[i] += int(r["failed"])
        bug[i] = r["is_buggy"]
    return CircuitTable(list(circuit_order), bug, nf, nr)


def pooled_metrics(t: CircuitTable, weights: Optional[np.ndarray] = None) -> Dict[str, float]:
    """Run-level pooled metrics; `weights` = bootstrap multiplicity per circuit."""
    w = np.ones(len(t.names)) if weights is None else weights
    tp = float((w * t.n_fail)[t.is_buggy].sum())
    fn = float((w * (t.n_runs - t.n_fail))[t.is_buggy].sum())
    fp = float((w * t.n_fail)[~t.is_buggy].sum())
    tn = float((w * (t.n_runs - t.n_fail))[~t.is_buggy].sum())
    return metrics_from_confusion({"tp": tp, "fp": fp, "fn": fn, "tn": tn})


def circuit_level_summary(t: CircuitTable, conf: float = 0.95) -> Dict[str, dict]:
    """Majority-verdict metrics with exact binomial CIs over circuits.

    This is the most conservative and most honest view: n = number of
    circuits, not number of runs.
    """
    maj = t.majority_failed()
    b = t.is_buggy
    tp, fn = int((maj & b).sum()), int((~maj & b).sum())
    fp, tn = int((maj & ~b).sum()), int((~maj & ~b).sum())
    out = {}
    for name, k, n in (("recall", tp, tp + fn),
                       ("false_failure_rate", fp, fp + tn),
                       ("precision", tp, tp + fp)):
        lo_w, hi_w = wilson_ci(k, n, conf)
        lo_e, hi_e = clopper_pearson_ci(k, n, conf)
        out[name] = {"k": k, "n": n, "estimate": (k / n) if n else float("nan"),
                     "wilson": [lo_w, hi_w], "exact": [lo_e, hi_e]}
    return out


# --------------------------------------------------------------------------
# Stratified cluster bootstrap over circuits
# --------------------------------------------------------------------------

def _bootstrap_weights(is_buggy: np.ndarray, B: int, rng: np.random.Generator) -> np.ndarray:
    """(B, C) multiplicity matrix; correct and buggy strata resampled separately."""
    C = len(is_buggy)
    W = np.zeros((B, C))
    for stratum in (np.where(is_buggy)[0], np.where(~is_buggy)[0]):
        if len(stratum) == 0:
            continue
        draws = rng.integers(0, len(stratum), size=(B, len(stratum)))
        for b in range(B):
            np.add.at(W[b], stratum[draws[b]], 1)
    return W


def _pct(x: np.ndarray, conf: float) -> List[float]:
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return [float("nan"), float("nan")]
    a = (1 - conf) / 2
    return [float(np.quantile(x, a)), float(np.quantile(x, 1 - a))]


def cluster_bootstrap(t: CircuitTable, B: int = 5000, conf: float = 0.95,
                      seed: int = 0, weights: Optional[np.ndarray] = None) -> Dict[str, dict]:
    """Percentile CIs for pooled run-level metrics, resampling circuits."""
    rng = np.random.default_rng(seed)
    W = _bootstrap_weights(t.is_buggy, B, rng) if weights is None else weights
    point = pooled_metrics(t)
    samples = {m: np.empty(len(W)) for m in METRICS}
    for b in range(len(W)):
        m = pooled_metrics(t, W[b])
        for k in METRICS:
            samples[k][b] = m[k]
    return {k: {"estimate": point[k], "ci": _pct(samples[k], conf)} for k in METRICS}


def paired_bootstrap_diff(a: CircuitTable, b: CircuitTable, B: int = 5000,
                          conf: float = 0.95, seed: int = 0) -> Dict[str, dict]:
    """CI for metric(a) - metric(b) using the *same* circuit resamples."""
    assert a.names == b.names
    rng = np.random.default_rng(seed)
    W = _bootstrap_weights(a.is_buggy, B, rng)
    pa, pb = pooled_metrics(a), pooled_metrics(b)
    out = {}
    diffs = {m: np.empty(B) for m in METRICS}
    for i in range(B):
        ma, mb = pooled_metrics(a, W[i]), pooled_metrics(b, W[i])
        for m in METRICS:
            diffs[m][i] = ma[m] - mb[m]
    for m in METRICS:
        d = diffs[m]
        dd = d[~np.isnan(d)]
        # two-sided bootstrap p-value for H0: diff = 0
        if len(dd) == 0 or np.all(dd == 0):
            p = 1.0
        else:
            p = float(min(1.0, 2 * min((dd <= 0).mean(), (dd >= 0).mean())))
        out[m] = {"estimate": pa[m] - pb[m], "ci": _pct(d, conf), "p_boot": p}
    return out


def exact_mcnemar(a: CircuitTable, b: CircuitTable) -> Dict[str, float]:
    """Exact McNemar test on circuit-level *correctness* of majority verdicts.

    A verdict is correct if it FAILs a buggy circuit or PASSes a correct one.
    Discordant circuits: exactly one strategy is correct.
    """
    assert a.names == b.names
    ca = a.majority_failed() == a.is_buggy
    cb = b.majority_failed() == b.is_buggy
    a_only = int((ca & ~cb).sum())
    b_only = int((~ca & cb).sum())
    n = a_only + b_only
    p = 1.0 if n == 0 else float(_st.binomtest(a_only, n, 0.5).pvalue)
    return {"a_only_correct": a_only, "b_only_correct": b_only,
            "discordant": n, "p_value": p}


def holm_adjust(pvals: Dict[str, float]) -> Dict[str, float]:
    """Holm-Bonferroni step-down adjustment."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    adj, running = {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        adj[k] = running
    return adj
