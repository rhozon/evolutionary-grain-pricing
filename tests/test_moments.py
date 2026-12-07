import numpy as np
import pandas as pd

from egp import moments


def panel(rb, price=None, F=None, regions=("a", "b"), km=(100.0, 300.0), start="2010-01-04"):
    T = rb.shape[0]
    wk = pd.date_range(start, periods=T, freq="W-MON")
    F = np.full(T, 50.0) if F is None else F
    rows = []
    for j, r in enumerate(regions):
        p = F * (1 + rb[:, j]) if price is None else price[:, j]
        rows.append(pd.DataFrame({"week": wk, "region": r, "km": km[j], "F": F, "price": p}))
    return pd.concat(rows, ignore_index=True)


def test_ar1_of_local_basis_recovered():
    rng = np.random.default_rng(0)
    T = 4000
    x = np.zeros(T)
    for t in range(1, T):
        x[t] = 0.8 * x[t - 1] + rng.normal(0, 0.01)
    rb = np.c_[-0.05 + x, -0.05 - x]
    m = moments.compute(panel(rb), "soy")
    assert abs(m["ar1_local"] - 0.8) < 0.05


def test_pass_through_and_symmetry():
    rng = np.random.default_rng(1)
    T = 3000
    F = 50 * np.exp(np.cumsum(rng.normal(0, 0.03, T)))
    lp = np.log(F) * 0.6 + rng.normal(0, 0.002, T).cumsum() * 0
    # price follows 60% of each log change in F, plus noise
    dl = 0.6 * np.diff(np.log(F)) + rng.normal(0, 0.005, T - 1)
    p = 40 * np.exp(np.r_[0, np.cumsum(dl)])
    m = moments.compute(panel(np.zeros((T, 2)), price=np.c_[p, p], F=F), "soy")
    assert abs(m["beta1"] - 0.6) < 0.05
    assert abs(m["asym"]) < 0.06


def test_gap_not_bridged():
    rb = np.full((60, 2), -0.05)
    df = panel(rb)
    df = df[~((df.region == "a") & df.week.isin(df.week.unique()[20:32]))]
    pairs = moments.consecutive(df[df.region == "a"].sort_values("week"))
    assert pairs.sum() == 60 - 12 - 2  # 48 rows remain in a: runs of 20 and 28 rows give 19 + 27 pairs


def test_km_slope():
    T = 200
    rb = np.c_[np.full(T, -0.02), np.full(T, -0.06)]
    m = moments.compute(panel(rb), "soy")
    assert abs(m["km_slope"] - (-0.02)) < 1e-9  # -0.04 over 200 km, per 100 km


def test_bootstrap_keeps_harvest_calendar():
    wk = pd.date_range("2005-01-03", periods=52 * 8, freq="7D")
    rows = []
    for k, w in enumerate(wk):
        h = moments.harvest_mask(pd.Series([w]), "soy")[0]
        for r, km in (("a", 100.0), ("b", 300.0)):
            rows.append({"week": w, "region": r, "km": km, "F": 50.0, "price": 50.0 * (0.9 - 0.03 * h)})
    df = pd.DataFrame(rows)
    obs = moments.compute(df, "soy")["harvest"]
    bs = moments.bootstrap(df, "soy", B=5, seed=1)[:, moments.TARGETS.index("harvest")]
    assert abs(obs + 0.03) < 1e-9
    assert np.allclose(bs, obs, atol=0.003)
