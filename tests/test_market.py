import numpy as np

from egp import market


def test_shares_sum_to_one_with_outside():
    s, s0 = market.shares(np.array([0.1, 0.2, 0.3]), np.ones(3), A=1.0, mu=0.25)
    assert abs(s.sum() + s0 - 1) < 1e-12


def test_calvano_benchmarks():
    # Calvano et al. (2020) baseline: a=2, c=1, a0=0, mu=0.25, two firms. Nash price ~1.473, monopoly ~1.925.
    # Buyer side mirrors it: margin m = p - c and attraction A = (a - c - a0)/mu.
    A = 1.0 / 0.25
    mN = market.nash_margin(2, A, 0.25)
    mM = market.monopsony_margin(2, A, 0.25)
    assert abs(1 + mN - 1.4729) < 2e-3
    assert abs(1 + mM - 1.9249) < 2e-3


def test_nash_first_order_condition():
    A, mu, n = 0.8, 0.05, 4
    m = market.nash_margin(n, A, mu)
    s, _ = market.shares(-np.full(n, m), np.ones(n), A, mu)
    assert abs(m - mu / (1 - s[0])) < 1e-9


def test_monopsony_beats_nash_and_equals_it_with_one_buyer():
    A, mu = 0.8, 0.05
    for n in (2, 3, 6):
        mN, mM = market.nash_margin(n, A, mu), market.monopsony_margin(n, A, mu)
        assert mM > mN
        tot = lambda m: market.total_profit(np.full(n, m), A, mu)
        grid = np.linspace(0, 1, 2001)
        assert tot(mM) >= max(tot(g) for g in grid) - 1e-9
    assert abs(market.nash_margin(1, A, mu) - market.monopsony_margin(1, A, mu)) < 1e-9


def test_collusion_index():
    assert market.delta(0.5, 0.5, 1.0) == 0 and market.delta(1.0, 0.5, 1.0) == 1
