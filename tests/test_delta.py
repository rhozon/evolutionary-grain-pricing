import numpy as np
import pytest

from egp import experiments as ex


def _fake_out(margin_fn, T=104, R=3, n=3, mu=0.01, dh=0.1):
    from egp import market
    harv = ((np.arange(T) % 52) < 13).astype(int)
    m = np.zeros((T, R, n)); s = np.zeros((T, R, n))
    for t in range(T):
        A = dh * harv[t] / mu
        mt = margin_fn(n, A, mu)
        m[t] = mt
        s[t] = market.shares(-np.full(n, mt), np.ones(n), A, mu)[0]
    return {"m": m, "s": s, "K": np.ones((T, R, n))}, harv, mu, dh


@pytest.mark.parametrize("which,want", [("nash", 0.0), ("mono", 1.0)])
def test_aggregate_delta_hits_the_benchmarks(which, want):
    from egp import market
    fn = market.nash_margin if which == "nash" else market.monopsony_margin
    out, harv, mu, dh = _fake_out(fn)
    d = ex.aggregate_delta(out, harv, mu, dh)
    for k in ("all", "harvest", "off"):
        assert d[k] == pytest.approx(want, abs=1e-9)
