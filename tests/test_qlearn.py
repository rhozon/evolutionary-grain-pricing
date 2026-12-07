import numpy as np

from egp import market, qlearn, sim


def test_calvano_environment_benchmarks():
    env = qlearn.calvano_env()
    assert np.isclose(env["m_nash"], 0.4729, atol=1e-3) and np.isclose(env["m_mono"], 0.9249, atol=1e-3)
    assert np.isclose(env["grid"][0], env["m_nash"] - 0.1 * (env["m_mono"] - env["m_nash"]))


def test_calvano_learners_converge_above_nash():
    r = qlearn.calvano_run(seed=1)
    assert r["converged"]
    assert 0.4 < r["delta"] <= 1.05


def test_d0_override_changes_outside_option():
    mk = sim.Market([1.0], 2, (0.25, 0.0, 0.0, 0.0, 0.0, 0.9, 1.0), learner_share=1.0)
    assert np.allclose(mk.grid, qlearn.calvano_env()["grid"])


def test_pretrain_reports_learner_policies_and_stops():
    nrel = sim.netback(0.07, 0.006, [100, 300])
    mk, info = qlearn.pretrain(nrel, 2, (0.02, 0.05, 0.25, 0.005, 0.0), 0.5, "soy", seed=3, t_max=50_000)
    assert info["periods"] <= 50_000 and 0.0 <= info["converged_share"] <= 1.0
    assert (mk.typ[:, 0] == 1).all() and (mk.typ[:, 1] == 0).all()
    assert np.abs(mk.Q[:, 0]).sum() > 0 and np.abs(mk.Q[:, 1]).sum() == 0


def test_delta_series_is_zero_at_nash_and_one_at_monopsony():
    mu, n, A = 0.02, 3, 2.0
    mN, mM = market.nash_margin(n, A, mu), market.monopsony_margin(n, A, mu)
    for m, want in ((mN, 0.0), (mM, 1.0)):
        s = market.shares(-np.full(n, m), np.ones(n), A, mu)[0]
        got = qlearn.delta_week(s, np.full(n, m), np.ones(n), A, mu)
        assert np.isclose(got, want, atol=1e-9)


def test_delta_week_undefined_for_a_lone_buyer():
    s = market.shares(-np.array([0.02, 0.0]), np.array([1.0, 0.0]), 2.0, 0.02)[0]
    assert np.isnan(qlearn.delta_week(s, np.array([0.02, 0.0]), np.array([1.0, 0.0]), 2.0, 0.02))
