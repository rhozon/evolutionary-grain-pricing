"""Q-learning buyers: the Calvano et al. (2020) check and pretraining in the calibrated market.

Calvano's environment, mirrored to the buy side: two firms, logit demand with a - c = 1, mu = 0.25,
outside good 0, so A = 4 in the notation of market.py; margins are p - c. 15 actions on the grid from
10% below Nash to 10% above monopoly; state = both last actions; alpha 0.15, gamma 0.95,
exploration exp(-4e-6 t). Learning stops when no agent's greedy action changes in any state for
100,000 consecutive periods (checked in blocks), or after T_MAX periods.
"""
from __future__ import annotations

import numpy as np

from egp import market, sim

MU, A = 0.25, 4.0
T_MAX = 3_000_000
BLOCK = 25_000
STABLE_BLOCKS = 4  # 4 x 25,000 = 100,000 periods


def calvano_env(n=2):
    return {"m_nash": market.nash_margin(n, A, MU), "m_mono": market.monopsony_margin(n, A, MU),
            "grid": sim.margin_grid(MU, 0.0, n, A * MU)}


def _greedy(Q):
    return Q.argmax(axis=-1)


def _q0(mk):
    """Calvano's initial Q: discounted profit of each action against a rival who randomises uniformly."""
    g = mk.grid
    q = np.empty(len(g))
    for a, ma in enumerate(g):
        pi = [market.profits(np.array([ma, mb]), np.ones(2), A, MU)[0] for mb in g]
        q[a] = np.mean(pi) / (1 - sim.GAMMA)
    mk.Q[:] = q
    return mk


def calvano_run(seed=1, eps_beta=4e-6):
    mk = _q0(sim.Market([1.0], 2, (MU, 0.0, 0.0, 0.0, 0.0, sim.RHO_Z, A * MU), learner_share=1.0, seed=seed))
    F, h = np.ones(BLOCK), np.zeros(BLOCK, np.int64)
    last, stable, t = _greedy(mk.Q), 0, 0
    while t < T_MAX and stable < STABLE_BLOCKS:
        mk.run(F, h, explore=True, eps_beta=eps_beta, step0=t, select=False)
        t += BLOCK
        g = _greedy(mk.Q)
        stable = stable + 1 if np.array_equal(g, last) else 0
        last = g
    out = mk.run(np.ones(1000), np.zeros(1000, np.int64), learn=False, select=False)
    env = calvano_env()
    pi = (out["s"] * out["m"])[-500:, 0, :].mean()
    pn = market.profits(np.full(2, env["m_nash"]), np.ones(2), A, MU)[0]
    pm = market.profits(np.full(2, env["m_mono"]), np.ones(2), A, MU)[0]
    return {"seed": seed, "periods": t, "converged": bool(stable >= STABLE_BLOCKS), "delta": float(market.delta(pi, pn, pm)),
            "margin": float(out["m"][-500:, 0, :].mean())}


def harvest_cycle(product, T, start=0):
    """Harvest flags for weeks start .. start+T-1 of a stationary year (weeks 1 to 52 repeated)."""
    from egp.moments import HARVEST
    w = ((start + np.arange(T)) % 52) + 1
    h = np.zeros(T, np.int64)
    for a, b in HARVEST[product]:
        h |= ((w >= a) & (w <= b)).astype(np.int64)
    return h


def pretrain(nrel, n, par, learner_share, product, seed=1, t_max=T_MAX, eps_beta=4e-6):
    """Let the learners explore in a stationary market (F = 1, the harvest calendar repeating) alongside
    routine buyers who keep searching. Stops when every learner's greedy policy has been unchanged for
    100,000 weeks or at t_max. Selection is off while learning."""
    mk = sim.Market(nrel, n, par, learner_share=learner_share, seed=seed)
    L = mk.typ == 1
    F = np.ones(BLOCK)
    last, stable, t = _greedy(mk.Q)[L], 0, 0
    while t < t_max and stable < STABLE_BLOCKS:
        mk.run(F, harvest_cycle(product, BLOCK, t), explore=True, eps_beta=eps_beta, step0=t, select=False)
        t += BLOCK
        g = _greedy(mk.Q)[L]
        same = (g == last).all(axis=-1)  # per learner
        stable = stable + 1 if same.all() else 0
        last = g
    conv = float(same.mean()) if L.any() and t > 0 else 1.0
    return mk, {"periods": t, "converged_share": conv, "all_converged": bool(stable >= STABLE_BLOCKS)}


def delta_week(s, m, K, A, mu):
    """Collusion index of one market-week: mean profit per alive buyer against the symmetric Nash and
    joint-monopsony profits at the same outside option."""
    alive = K > 0
    n = int(alive.sum())
    if n < 2:  # a lone buyer: Nash and monopsony coincide, the index is undefined
        return float("nan")
    pi = float((s * m)[alive].mean())
    pn = market.profits(np.full(n, market.nash_margin(n, A, mu)), np.ones(n), A, mu)[0]
    pm = market.profits(np.full(n, market.monopsony_margin(n, A, mu)), np.ones(n), A, mu)[0]
    return float(market.delta(pi, pn, pm))
