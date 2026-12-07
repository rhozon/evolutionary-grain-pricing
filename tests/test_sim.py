import numpy as np

from egp import market, sim

PAR = (0.03, 0.04, 0.3, 0.01, 0.0)  # mu, dh, rho, sig, sigz


def test_mulberry32_matches_js():
    st = np.array([np.uint64(12345)], np.uint64)
    got = [sim.uniform(st) for _ in range(5)]
    js = [0.9797282677609473, 0.3067522644996643, 0.484205421525985, 0.817934412509203, 0.5094283693470061]
    assert np.allclose(got, js, atol=0, rtol=0)


def path(T=300, seed=0):
    rng = np.random.default_rng(seed)
    F = 50 * np.exp(np.cumsum(rng.normal(0, 0.03, T)))
    harv = ((np.arange(T) % 52) >= 5) & ((np.arange(T) % 52) <= 17)
    return F, harv.astype(int)


def test_same_seed_same_path():
    F, h = path()
    a = sim.Market(sim.netback(0.05, 0.6, [100, 400]), 4, PAR, seed=7).run(F, h)
    b = sim.Market(sim.netback(0.05, 0.6, [100, 400]), 4, PAR, seed=7).run(F, h)
    assert np.array_equal(a["price"], b["price"])


def test_no_search_full_passthrough_tracks_netback():
    F, h = path()
    mk = sim.Market(sim.netback(0.05, 0.0, [0]), 3, (0.03, 0.0, 0.0, 0.0, 0.0), seed=1)
    mk.beta[:] = 1.0
    mk.lam[:] = 0.0
    out = mk.run(F, h, select=False)
    N = 0.95 * F
    for i in range(3):
        bid = N - out["m"][:, 0, i] * F
        assert np.allclose(N - bid, mk.mstar[0, i] * F[0])  # beta 1, lam 0: the bid moves real for real with the netback


def test_routines_settle_near_nash_in_a_stationary_market():
    mu, n = 0.03, 3
    T = 30000
    F, h = np.ones(T), np.zeros(T, int)
    mk = sim.Market(sim.netback(0.0, 0.0, [0] * 8), n, (mu, 0.0, 0.3, 0.003, 0.0), seed=3)
    out = mk.run(F, h, select=False)
    mN = market.nash_margin(n, sim.D0 / mu, mu)
    mM = market.monopsony_margin(n, sim.D0 / mu, mu)
    late = out["m"][-5000:].mean()
    assert mN * 0.7 < late < mM  # satisficing imitation keeps margins at or above Nash, below monopsony


def test_extinction_triggers_reentry():
    F, h = path(60)
    mk = sim.Market(sim.netback(0.05, 0.0, [0]), 3, PAR, seed=2)
    mk.K[:] = 0.0
    mk.vac[:] = 1
    out = mk.run(F, h)
    assert (out["K"][-1] > 0).any() and np.isfinite(out["price"][5:]).all()


def test_learners_only_market_runs_and_uses_grid():
    F, h = path(200)
    mk = sim.Market(sim.netback(0.05, 0.0, [0, 0]), 2, PAR, learner_share=1.0, seed=5)
    out = mk.run(F, h, explore=True, step0=0)
    used = np.unique(np.round(out["m"], 12))
    assert np.isin(used, np.round(mk.grid, 12)).all()


def test_harvest_markup_raises_margin_in_harvest_weeks():
    F, h = path(120)
    mk = sim.Market(sim.netback(0.05, 0.0, [0]), 2, (0.03, 0.0, 0.0, 0.0, 0.0), seed=1)
    mk.lam[:] = 1.0
    mk.kappa[:] = 0.05
    out = mk.run(F, h, select=False)
    m = out["m"][:, 0, 0]
    want = mk.mstar[0, 0] + 0.05 * h
    assert np.allclose(m, want)


def test_local_shock_separates_identical_markets():
    F, h = path(200)
    calm = sim.Market(sim.netback(0.05, 0.0, [0, 0]), 2, (0.03, 0.0, 0.0, 0.0, 0.0), seed=4)
    calm.mstar[1] = calm.mstar[0]
    calm.beta[1] = calm.beta[0]
    calm.lam[1] = calm.lam[0]
    a = calm.run(F, h, select=False)["price"]
    assert np.allclose(a[:, 0], a[:, 1])
    shock = sim.Market(sim.netback(0.05, 0.0, [0, 0]), 2, (0.03, 0.0, 0.0, 0.0, 0.02), seed=4)
    shock.mstar[1] = shock.mstar[0]
    shock.beta[1] = shock.beta[0]
    shock.lam[1] = shock.lam[0]
    b = shock.run(F, h, select=False)["price"]
    d = (b[:, 0] - b[:, 1]) / F
    assert d.std() > 0.005


def test_running_in_chunks_equals_one_run():
    F, h = path(300)
    a = sim.Market(sim.netback(0.05, 0.0, [0, 0]), 2, PAR, learner_share=0.5, seed=5)
    b = sim.Market(sim.netback(0.05, 0.0, [0, 0]), 2, PAR, learner_share=0.5, seed=5)
    one = a.run(F, h, explore=True)
    p1 = b.run(F[:150], h[:150], explore=True, h_next=h[150])
    p2 = b.run(F[150:], h[150:], explore=True, step0=150)
    assert np.allclose(one["price"], np.r_[p1["price"], p2["price"]])
