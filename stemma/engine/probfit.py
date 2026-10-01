"""Fitting and scoring the link-probability model (probs.py). Fitting needs numpy (a dev dependency); scoring and
the model itself (probs.py) are pure Python.

An example is one mention: feature rows for its candidates, the independent-origin row, a target set (indices of
the options that count as the source; index len(rows) is independent origin) and a weight. The loss is the negative
log of the probability mass on the target set, so a single answer-key parent and a causal set of several sufficient
sources fit the same way. Fisher scoring (Newton with the expected Hessian) with a backtracking line search and an L2
penalty.
"""
from __future__ import annotations

import math

from stemma.engine.probs import FEATURES, INDEPENDENT_FEATURES, softmax_probs

NF, NG = len(FEATURES), len(INDEPENDENT_FEATURES)


def _stack(examples: list[dict]):
    """Flatten examples into one option matrix (candidates use the first NF parameters, independent origin the rest)."""
    import numpy as np

    phis, seg, tgt, wts = [], [], [], []
    for e_i, ex in enumerate(examples):
        n = len(ex["rows"])
        block = np.zeros((n + 1, NF + NG))
        if n:
            block[:n, :NF] = np.asarray(ex["rows"], dtype=float)
        block[n, NF:] = ex["z"]
        phis.append(block)
        seg += [e_i] * (n + 1)
        t = np.zeros(n + 1, dtype=bool)
        t[ex["target"]] = True
        tgt.append(t)
        wts.append(ex.get("weight", 1.0))
    return np.vstack(phis), np.asarray(seg), np.concatenate(tgt), np.asarray(wts)


def _probs_np(phi, seg, theta, n_ex):
    import numpy as np

    u = phi @ theta
    top = np.full(n_ex, -np.inf)
    np.maximum.at(top, seg, u)
    ex = np.exp(u - top[seg])
    s = np.zeros(n_ex)
    np.add.at(s, seg, ex)
    return ex / s[seg]


def loss(examples: list[dict], theta, l2: float, _stacked=None) -> float:
    import numpy as np

    phi, seg, tgt, wts = _stacked or _stack(examples)
    theta = np.asarray(theta, dtype=float)
    p = _probs_np(phi, seg, theta, len(wts))
    mass = np.zeros(len(wts))
    np.add.at(mass, seg[tgt], p[tgt])
    return float(-(wts * np.log(np.maximum(mass, 1e-12))).sum() + 0.5 * l2 * theta @ theta)


def fit(examples: list[dict], l2: float = 1.0, iters: int = 100, tol: float = 1e-8) -> dict:
    """Fitted weights as {"candidate": {feature: w}, "independent": {feature: v}} (numpy needed: dev dependency)."""
    import numpy as np

    st = _stack(examples)
    phi, seg, tgt, wts = st
    n_ex, k = len(wts), NF + NG
    theta = np.zeros(k)
    cur = loss(examples, theta, l2, st)
    for _ in range(iters):
        p = _probs_np(phi, seg, theta, n_ex)
        mass = np.zeros(n_ex)
        np.add.at(mass, seg[tgt], p[tgt])
        q = np.where(tgt, p / np.maximum(mass[seg], 1e-12), 0.0)
        w_o = wts[seg]
        grad = phi.T @ (w_o * (p - q)) + l2 * theta
        mean = np.zeros((n_ex, k))
        np.add.at(mean, seg, p[:, None] * phi)
        hess = (phi * (w_o * p)[:, None]).T @ phi - (mean * wts[:, None]).T @ mean + l2 * np.eye(k)
        step = np.linalg.solve(hess, grad)
        t, new, cand = 1.0, None, theta
        while t > 1e-4:
            cand = theta - t * step
            new = loss(examples, cand, l2, st)
            if new <= cur:
                break
            t /= 2
        if new is None or new > cur:
            break
        theta = cand
        done = cur - new < tol * max(1.0, abs(cur))
        cur = new
        if done:
            break
    return {"candidate": {f: round(float(theta[i]), 4) for i, f in enumerate(FEATURES)},
            "independent": {f: round(float(theta[NF + i]), 4) for i, f in enumerate(INDEPENDENT_FEATURES)}}


def predict(ex: dict, weights: dict) -> list[float]:
    w = [weights["candidate"].get(f, 0.0) for f in FEATURES]
    v = [weights["independent"].get(f, 0.0) for f in INDEPENDENT_FEATURES]
    ps, pi = softmax_probs(ex["rows"], ex["z"], w, v)
    return ps + [pi]


BINS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0000001)


def scores(preds: list[tuple[dict, list[float]]]) -> dict:
    """Log loss, Brier score, top-1 accuracy and a reliability table for single-target examples
    (`target` with one index). Each option of each mention is one forecast in the reliability table."""
    n = len(preds)
    if not n:
        return {"n": 0}
    ll = br = acc = 0.0
    rel = [[0, 0.0, 0] for _ in BINS[:-1]]  # forecasts, summed p, hits
    for ex, p in preds:
        t = ex["target"][0]
        ll -= math.log(max(1e-12, p[t]))
        br += sum((pi - (1.0 if i == t else 0.0)) ** 2 for i, pi in enumerate(p))
        acc += float(max(range(len(p)), key=lambda i: p[i]) == t)
        for i, pi in enumerate(p):
            b = next(j for j in range(len(BINS) - 1) if BINS[j] <= pi < BINS[j + 1])
            rel[b][0] += 1
            rel[b][1] += pi
            rel[b][2] += int(i == t)
    table = [{"bin": f"{BINS[j]:.2f}-{min(1.0, BINS[j + 1]):.2f}", "forecasts": c, "mean_p": round(s / c, 3) if c else None,
              "observed": round(h / c, 3) if c else None} for j, (c, s, h) in enumerate(rel)]
    ece = sum(abs(s - h) for c, s, h in rel) / sum(c for c, _, _ in rel)
    return {"n": n, "log_loss": round(ll / n, 4), "brier": round(br / n, 4), "top1": round(acc / n, 4),
            "ece": round(ece, 4), "reliability": table}
