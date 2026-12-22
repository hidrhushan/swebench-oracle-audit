"""Analysis for the cross-oracle study (RQ1-RQ4). Reads results/verdicts.csv and results/gold_checks.csv written by
grade.py and writes tables to results/ and figures to the work folder."""
import itertools, json, os
import numpy as np
import pandas as pd

import os
ROOT = os.environ.get("T3_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def kappa(a, b):
    """Cohen's kappa for two binary vectors."""
    a, b = np.asarray(a, int), np.asarray(b, int)
    po = np.mean(a == b)
    pa, pb = a.mean(), b.mean()
    pe = pa * pb + (1 - pa) * (1 - pb)
    return np.nan if pe == 1 else (po - pe) / (1 - pe)


def fleiss(M):
    """Fleiss' kappa for an items x raters binary matrix."""
    M = np.asarray(M, int)
    n = M.shape[1]
    ones = M.sum(1)
    counts = np.stack([n - ones, ones], 1)
    P_i = (np.sum(counts ** 2, 1) - n) / (n * (n - 1))
    p_j = counts.sum(0) / counts.sum()
    Pe = np.sum(p_j ** 2)
    return (P_i.mean() - Pe) / (1 - Pe)


def hui_walter(df, tests, group, n_iter=2000, tol=1e-10, seed=0):
    """Two-class latent model with conditionally independent binary tests and group-specific prevalence
    (Dawid & Skene 1979; Hui & Walter 1980). Here a test's value 1 means 'accepts the patch'; the latent class is
    'patch correct' (1) or 'incorrect' (0). Returns sensitivity (P(accept|correct)), specificity
    (P(reject|incorrect)) per test, prevalence of incorrect patches per group, and per-row posterior P(correct)."""
    rng = np.random.default_rng(seed)
    X = df[tests].to_numpy(int)
    g = pd.Categorical(df[group])
    G = g.codes
    K = len(g.categories)
    se = np.full(len(tests), 0.95)
    sp = np.full(len(tests), 0.7)
    prev = np.full(K, 0.8)  # P(correct) per group
    ll_old = -np.inf
    for _ in range(n_iter):
        l1 = np.prod(np.where(X == 1, se, 1 - se), 1)
        l0 = np.prod(np.where(X == 1, 1 - sp, sp), 1)
        num = prev[G] * l1
        den = num + (1 - prev[G]) * l0
        post = num / den
        ll = np.sum(np.log(den))
        se = np.clip((post[:, None] * X).sum(0) / post.sum(), 1e-6, 1 - 1e-6)
        sp = np.clip(((1 - post)[:, None] * (1 - X)).sum(0) / (1 - post).sum(), 1e-6, 1 - 1e-6)
        prev = np.clip(np.bincount(G, post, K) / np.bincount(G, minlength=K), 1e-6, 1 - 1e-6)
        if abs(ll - ll_old) < tol:
            break
        ll_old = ll
    return dict(se=dict(zip(tests, se)), sp=dict(zip(tests, sp)),
                prev_correct=dict(zip(g.categories, prev)), loglik=ll, post=post)


if __name__ == "__main__":
    # self-check on synthetic data with known error rates
    rng = np.random.default_rng(1)
    n = 20000
    grp = rng.integers(0, 4, n)
    prev = np.array([0.9, 0.8, 0.7, 0.6])[grp]
    z = rng.random(n) < prev
    se = {"a": 0.97, "b": 0.92}
    sp = {"a": 0.6, "b": 0.85}
    d = pd.DataFrame({"grp": grp})
    for t in se:
        d[t] = np.where(z, rng.random(n) < se[t], rng.random(n) > sp[t]).astype(int)
    r = hui_walter(d, ["a", "b"], "grp")
    print({k: round(v, 3) for k, v in r["se"].items()}, {k: round(v, 3) for k, v in r["sp"].items()},
          {k: round(v, 3) for k, v in r["prev_correct"].items()})
