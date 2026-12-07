"""One week of the procurement game at a local market.

Farmers offering grain choose among buyers and the option of storing by a logit rule. Measured in
units of the CBOT price, buyer i offers the bid n - m_i, where n is the netback (what the grain is worth
at the port, less freight) and m_i is the buyer's margin. Storing is worth n - delta to the farmer.
The utility of selling to i is ln K_i + (n - m_i)/mu and of storing (n - delta)/mu, so shares depend on
margins only through A = delta/mu:

    s_i = K_i exp(A - m_i/mu) / (1 + sum_j K_j exp(A - m_j/mu)).

This is the logit oligopoly of Calvano et al. (2020) seen from the buying side: the farmer plays the
consumer, the margin plays the markup. Nash margins solve m_i = mu/(1 - s_i); the joint-monopsony
margin solves m = mu/(1 - S) with S the total share of the buyers.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import brentq


def shares(bid_rel, K, A, mu):
    """Shares from bids written relative to the netback (bid_rel = -m). Works on the last axis."""
    u = np.log(np.maximum(K, 1e-300)) + A + np.asarray(bid_rel) / mu
    u = np.where(np.asarray(K) > 0, u, -np.inf)
    top = np.maximum(np.max(u, axis=-1, keepdims=True), 0.0)
    e = np.exp(u - top)
    e0 = np.exp(-top)
    den = e0 + e.sum(axis=-1, keepdims=True)
    return e / den, (e0 / den)[..., 0]


def profits(m, K, A, mu):
    s, _ = shares(-np.asarray(m), K, A, mu)
    return s * m


def total_profit(m, A, mu):
    return float(profits(np.asarray(m, float), np.ones(len(m)), A, mu).sum())


def _sym_share(n, A, mu, m):
    x = np.exp(A - m / mu)
    return x / (1 + n * x)


def nash_margin(n: int, A: float, mu: float) -> float:
    f = lambda m: m - mu / (1 - _sym_share(n, A, mu, m))
    return brentq(f, 1e-12, 50 * mu + 10 * abs(A) * mu + 1)


def monopsony_margin(n: int, A: float, mu: float) -> float:
    f = lambda m: m - mu / (1 - n * _sym_share(n, A, mu, m))
    return brentq(f, 1e-12, 50 * mu + 10 * abs(A) * mu + 1)


def delta(pi, pi_nash, pi_mono):
    """Collusion index of Calvano et al.: 0 at the Nash profit, 1 at the joint-monopsony profit."""
    return (pi - pi_nash) / (pi_mono - pi_nash)
