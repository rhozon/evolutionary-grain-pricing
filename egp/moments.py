"""Moments of the relative basis (price/F - 1) used to calibrate and to check the model.

Targets (calibration): mean relative basis; slope of the market-mean basis on distance (per 100 km);
dispersion of market means around that line; AR(1) and sd of weekly changes of the local basis
(market basis minus the cross-market mean that week); harvest minus off-season basis, within
market and year.
Checks (not targets, because the observed price also carries the unobserved Paranaguá premium):
one-week and four-week pass-through of log changes in F to log changes in the price, and the
asymmetry beta(up) - beta(down).
Gaps: changes are taken only between consecutive weeks of the same market; a gap is never bridged.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HARVEST = {"soy": [(5, 17)], "corn": [(5, 12), (24, 36)]}
TARGETS = ["mean_rb", "km_slope", "disp", "ar1_local", "sd_dlocal", "harvest"]
CHECKS = ["beta1", "beta4", "asym"]


def harvest_mask(weeks: pd.Series, product: str) -> np.ndarray:
    w = pd.to_datetime(weeks).dt.isocalendar().week.to_numpy().clip(max=52)
    m = np.zeros(len(w), bool)
    for a, b in HARVEST[product]:
        m |= (w >= a) & (w <= b)
    return m


def consecutive(g: pd.DataFrame, lag: int = 1) -> np.ndarray:
    """True where the row is exactly `lag` weeks after the row `lag` positions before, in one market."""
    wk = pd.to_datetime(g["week"]).to_numpy()
    ok = np.zeros(len(g), bool)
    if len(g) > lag:
        ok[lag:] = (wk[lag:] - wk[:-lag]) == np.timedelta64(7 * lag, "D")
    return ok


def _ols(x, y):
    X = np.c_[np.ones(len(x)), x]
    return np.linalg.lstsq(X, y, rcond=None)[0]


def compute(df: pd.DataFrame, product: str) -> dict:
    d = df.sort_values(["region", "week"]).copy()
    d["rb"] = d["price"] / d["F"] - 1
    d["local"] = d["rb"] - d.groupby("week")["rb"].transform("mean")
    out = {"mean_rb": float(d["rb"].mean())}
    g = d.groupby("region").agg(km=("km", "first"), rb=("rb", "mean"))
    b = _ols(g["km"].to_numpy() / 100, g["rb"].to_numpy())
    out["km_slope"] = float(b[1])
    out["disp"] = float(np.std(g["rb"].to_numpy() - (b[0] + b[1] * g["km"].to_numpy() / 100)))
    x0, x1, dloc, dlp, dlf, dlp4, dlf4 = [], [], [], [], [], [], []
    for _, r in d.groupby("region", sort=False):
        ok = consecutive(r)
        loc, lp, lf = r["local"].to_numpy(), np.log(r["price"].to_numpy()), np.log(r["F"].to_numpy())
        x0.append(loc[:-1][ok[1:]]); x1.append(loc[1:][ok[1:]]); dloc.append(np.diff(loc)[ok[1:]])
        dlp.append(np.diff(lp)[ok[1:]]); dlf.append(np.diff(lf)[ok[1:]])
        ok4 = consecutive(r, 4)
        dlp4.append((lp[4:] - lp[:-4])[ok4[4:]]); dlf4.append((lf[4:] - lf[:-4])[ok4[4:]])
    x0, x1, dloc = map(np.concatenate, (x0, x1, dloc))
    out["ar1_local"] = float(_ols(x0, x1)[1])
    out["sd_dlocal"] = float(np.std(dloc))
    cal = d["hweek"] if "hweek" in d else d["week"]  # the bootstrap keeps each row's own calendar week
    hm = harvest_mask(cal, product)
    d["yr"] = pd.to_datetime(cal).dt.year
    d["h"] = hm.astype(float)
    grp = d.groupby(["region", "yr"])
    dev = (d["rb"] - grp["rb"].transform("mean")).to_numpy()
    dh = (d["h"] - grp["h"].transform("mean")).to_numpy()
    out["harvest"] = float((dev * dh).sum() / (dh * dh).sum())  # harvest dummy, region-by-year fixed effects
    dlp, dlf, dlp4, dlf4 = map(np.concatenate, (dlp, dlf, dlp4, dlf4))
    lo, hi = np.quantile(dlf, [0.01, 0.99])
    keep = (dlf >= lo) & (dlf <= hi)
    out["beta1"] = float(_ols(dlf[keep], dlp[keep])[1])
    up, dn = np.maximum(dlf[keep], 0), np.minimum(dlf[keep], 0)
    X = np.c_[np.ones(keep.sum()), up, dn]
    c = np.linalg.lstsq(X, dlp[keep], rcond=None)[0]
    out["asym"] = float(c[1] - c[2])
    out["beta4"] = float(_ols(dlf4, dlp4)[1])
    return out


def vector(m: dict, names=TARGETS) -> np.ndarray:
    return np.array([m[k] for k in names])


def bootstrap(df: pd.DataFrame, product: str, B: int = 200, block: int = 52, seed: int = 0) -> np.ndarray:
    """Moving-block bootstrap over weeks (all markets move together): B x len(TARGETS+CHECKS)."""
    rng = np.random.default_rng(seed)
    weeks = np.sort(df["week"].unique())
    nb = int(np.ceil(len(weeks) / block))
    by = {w: g for w, g in df.groupby("week")}
    res = []
    for _ in range(B):
        starts = rng.integers(0, len(weeks) - block, nb)
        parts, shift = [], 0
        for s in starts:
            for w in weeks[s:s + block]:
                g = by[w].copy()
                g["hweek"] = w
                g["week"] = weeks[0] + np.timedelta64(7 * shift, "D")
                parts.append(g)
                shift += 1
            shift += 1  # a one-week hole between blocks, so changes never cross blocks
        m = compute(pd.concat(parts, ignore_index=True), product)
        res.append([m[k] for k in TARGETS + CHECKS])
    return np.array(res)
