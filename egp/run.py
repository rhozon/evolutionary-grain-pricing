"""Run the model on the real weekly CBOT path of one product and return a panel shaped like the data."""
from __future__ import annotations

import numpy as np
import pandas as pd

from egp import moments, sim

RHO = 0.25  # weekly probability that a buyer below its aspiration searches (fixed, not estimated)
SIG = 0.01  # size of a routine mutation (fixed, not estimated)
BURN = 520  # ten years at the first observed CBOT price, with harvests, before the real path starts


def inputs(d: pd.DataFrame, product: str):
    x = d[d["product"] == product]
    wk = pd.DatetimeIndex(np.sort(x["week"].unique()))
    F = x.groupby("week")["F"].first().reindex(wk).to_numpy()
    harv = moments.harvest_mask(pd.Series(wk), product).astype(int)
    reg = x.groupby("region")["km"].first().sort_index()
    return wk, F, harv, reg.index.to_list(), reg.to_numpy()


def simulate(d, product, theta, n, learner_share=0.0, seed=1, Q=None, burn=BURN, keep=False):
    """theta = (c0, phi, mu, dh, rho_z, sigz). Returns (panel restricted to observed market-weeks, raw output)."""
    c0, phi, mu, dh, rho_z, sigz = theta
    wk, F, harv, regions, km = inputs(d, product)
    mk = sim.Market(sim.netback(c0, phi, km), n, (mu, dh, RHO, SIG, sigz, rho_z), learner_share=learner_share, seed=seed, Q=Q)
    if burn:
        mk.run(np.full(burn, F[0]), np.resize(harv[:52], burn) if len(harv) >= 52 else np.zeros(burn, int),
               h_next=harv[0])
    out = mk.run(F, harv)
    T, R = out["price"].shape
    p = pd.DataFrame({"week": np.repeat(wk, R), "region": np.tile(regions, T), "km": np.tile(km, T),
                      "F": np.repeat(F, R), "price": out["price"].ravel()})
    obs = d[d["product"] == product][["week", "region"]]
    p = p.merge(obs, on=["week", "region"], how="inner")
    return (p, out, mk) if keep else p
