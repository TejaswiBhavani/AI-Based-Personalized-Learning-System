"""Small statistics helpers (numpy only)."""

import numpy as np

# two-sided 95% t critical values for small samples (df -> t)
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
        8: 2.306, 9: 2.262, 10: 2.228, 14: 2.145, 19: 2.093, 20: 2.086, 29: 2.045,
        39: 2.023, 49: 2.010, 69: 1.995, 99: 1.984}


def mean_ci(values):
    """Mean and half-width of the 95% t-interval."""
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n < 2:
        return float(x.mean()) if n else float("nan"), 0.0
    df = n - 1
    # exact table value, else the nearest smaller df (conservative), else the normal value
    t = _T95.get(df) or (1.96 if df > 99 else _T95[max(k for k in _T95 if k <= df)])
    return float(x.mean()), float(t * x.std(ddof=1) / np.sqrt(n))


def paired_effect(a, b):
    """Paired effect a - b: mean difference, its 95% t half-width and Cohen's d_z."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    mu, h = mean_ci(d)
    sd = float(d.std(ddof=1)) if len(d) > 1 else 0.0
    return {"diff": mu, "ci95": h, "d_z": (mu / sd) if sd > 0 else float("nan"), "n": int(len(d))}


def paired_permutation_p(a, b, n_perm=20000, seed=0):
    """Two-sided paired sign-flip permutation test on per-seed differences."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(seed)
    obs = abs(d.mean())
    signs = rng.choice([-1.0, 1.0], size=(n_perm, len(d)))
    perm = np.abs((signs * d).mean(axis=1))
    return float((np.sum(perm >= obs - 1e-12) + 1) / (n_perm + 1))


def auc(scores, labels):
    """ROC AUC via the Mann-Whitney U statistic (ties get half credit)."""
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=bool)
    pos, neg = s[y], s[~y]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order))
    allv = np.concatenate([pos, neg])[order]
    i = 0
    r = np.empty(len(allv))
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        r[i:j + 1] = (i + j) / 2.0 + 1
        i = j + 1
    ranks[order] = r
    u = ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2.0
    return float(u / (len(pos) * len(neg)))


def fmt(m, h, digits=1, pct=False):
    k = 100.0 if pct else 1.0
    return f"{m * k:.{digits}f} ± {h * k:.{digits}f}"
