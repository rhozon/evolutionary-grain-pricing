"""Simulated minimum distance (Grazzini and Richiardi 2015): choose theta = (c0, phi, mu, dh, rho_z, sigz)
so that the model's moments, averaged over a few seeds (common random numbers), match the observed
ones, each weighted by the inverse of its moving-block bootstrap variance. N, the number of buyers per
local market, is discrete and is chosen by comparing the best fit on the grid {2, 3, 4, 6}."""
from __future__ import annotations

import numpy as np
from scipy.optimize import differential_evolution

from egp import moments, run

NAMES = ["c0", "phi", "mu", "dh", "rho_z", "sigz"]
BOUNDS = [(0.0, 0.2), (0.0, 0.02), (0.002, 0.08), (0.0, 0.3), (0.0, 0.98), (0.0, 0.12)]
N_GRID = (2, 3, 4, 6)
SEEDS = (1, 2, 3, 4, 5)
BAD = 1e6
ALL = moments.TARGETS + moments.CHECKS


def sim_moments(d, product, theta, n, seeds=SEEDS, learner_share=0.0, Q=None):
    """Mean over seeds of the target and check moments of the simulated panel; NaN if a run breaks."""
    out = []
    for s in seeds:
        p = run.simulate(d, product, theta, n, learner_share=learner_share, seed=s, Q=Q)
        if not np.isfinite(p["price"]).all() or (p["price"] <= 0).any():
            return np.full(len(ALL), np.nan)
        out.append(moments.vector(moments.compute(p, product), ALL))
    return np.mean(out, axis=0)


def objective(theta, d, product, n, target, w, seeds=SEEDS):
    m = sim_moments(d, product, theta, n, seeds)[: len(target)]
    if not np.isfinite(m).all():
        return BAD
    return float(np.sum(w * (m - target) ** 2))


def observed(d, product, B=100, seed=0):
    m = moments.compute(d[d["product"] == product], product)
    bs = moments.bootstrap(d[d["product"] == product], product, B=B, seed=seed)
    return moments.vector(m, ALL), bs.std(axis=0, ddof=1)


def fit(d, product, n, target, sd, seeds=SEEDS, maxiter=40, popsize=8, seed=0):
    w = 1.0 / sd[: len(target)] ** 2
    res = differential_evolution(objective, BOUNDS, args=(d, product, n, target, w, seeds), maxiter=maxiter,
                                 popsize=popsize, seed=seed, polish=False, tol=1e-8, init="sobol")
    S = len(seeds)
    return {"n": n, "theta": dict(zip(NAMES, map(float, res.x))), "objective": float(res.fun),
            "J": float(res.fun / (1 + 1 / S)), "nfev": int(res.nfev)}
