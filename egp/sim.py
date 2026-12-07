"""The weekly procurement market: routine buyers (Nelson and Winter) and Q-learning buyers.

Everything is measured relative to the CBOT price F_t, so the model is the same in 2001 and 2025.
Each local market r has n buyer slots. The netback of market r is n_r = 1 - c0 - phi * km_r / 100
(port value less freight, as a share of F). Buyer i's margin m_i is n_r minus its bid.

Each week t, in every market:
1. Routine buyers move their bid (in R$) by the routine (m*, kappa, beta, lam): first they pass
   through a share beta of the move in the netback, then close a share lam of the gap to the target
       b' = b_{t-1} + beta (N_t - N_{t-1}),   b_t = b' + lam (N_t - (m* + kappa h_t) F_t - b'),
   where N_t = (n_r + z_rt) F_t, h_t marks harvest weeks and kappa is the routine's harvest discount.
   z_rt is a local AR(1) shock to the netback (local freight, crushing demand), sd sigz.
   Q-learning buyers pick a margin from a 15-point grid by their Q table.
2. Farmers split the grain on offer by the logit of market.py; storing is the outside option, and is
   worth more to the farmer off-season than at harvest, when bins are full: A_t = (d0 + dh h_t)/mu, with
   d0 = 0 (off-season the farmer is indifferent between storing and selling at the netback) and dh the
   loss of value of storing at harvest, as a share of F.
3. Earnings per unit offered are e_i = s_i m_i (share times margin, both relative to F).
4. Satisficing: a routine buyer whose earnings fall below its aspiration searches with probability
   rho; half the time it imitates the routine of the best rival, otherwise it mutates its routine
   locally. Aspirations follow experience.
5. Q-learners update Q(s, a) with the reward e_i (Watkins and Dayan 1992; Calvano et al. 2020).
6. Selection: sizes K grow with earnings relative to the market (replicator); a buyer below K = 0.2
   exits, and after 4 weeks the slot is taken by an entrant copying the most profitable incumbent
   (its routine, or its Q table if it is a learner).

The random stream is mulberry32, implemented identically in site/core.js, so the browser app runs
the same model draw for draw.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from egp import market

RHO_Z = 0.9        # default weekly persistence of the local netback shock (estimated in calibrate.py)
NA = 15            # actions of a Q-learner
D0 = 0.0           # off-season, storing is worth the netback to the farmer: the outside option is 0
G_SIZE = 0.02      # speed of selection on sizes
ASP_W = 0.1        # aspiration update weight
EMA_W = 0.25       # weight of the short earnings average used to pick whom to imitate
SEL_W = 1.0 / 13   # weight of the quarter-long earnings average used by selection
K_EXIT, K_ENTRY, VACANCY = 0.2, 0.5, 4
ALPHA, GAMMA = 0.15, 0.95


# ---------------------------------------------------------------- random numbers (mulberry32)
@njit(cache=True)
def _imul(a, b):
    return (np.uint64(a) * np.uint64(b)) & np.uint64(0xFFFFFFFF)


@njit(cache=True)
def uniform(st):
    """mulberry32: st[0] holds the 32-bit state. Same output as the JS function in site/core.js."""
    a = (st[0] + np.uint64(0x6D2B79F5)) & np.uint64(0xFFFFFFFF)
    st[0] = a
    t = _imul(a ^ (a >> np.uint64(15)), a | np.uint64(1))
    t = ((t + _imul(t ^ (t >> np.uint64(7)), t | np.uint64(61))) & np.uint64(0xFFFFFFFF)) ^ t
    return float((t ^ (t >> np.uint64(14))) & np.uint64(0xFFFFFFFF)) / 4294967296.0


@njit(cache=True)
def normal(st):
    u1 = uniform(st)
    u2 = uniform(st)
    return math.sqrt(-2.0 * math.log(1.0 - u1)) * math.cos(2.0 * math.pi * u2)


# ---------------------------------------------------------------- the core loop
@njit(cache=True)
def core(F, harv, nrel, n, par, typ, mstar, kappa, beta, lam, bid, z, asp, ema, sel, K, vac, kprev, Q, grid,
         mlast, Fprev, hnext, force, st, explore, eps_beta, step0, learn, select, out_price, out_m, out_s, out_K, out_typ, out_search):
    """Run len(F) weeks in place. par = (mu, dh, rho, sig, sigz, rho_z, d0). Arrays are (R, n) per buyer, z is (R,);
    Q is (R, n, 2*NA*NA, NA)."""
    mu, dh, rho, sig, sigz, rz, d0 = par[0], par[1], par[2], par[3], par[4], par[5], par[6]
    zs = math.sqrt(1.0 - rz * rz) * sigz
    R = nrel.shape[0]
    T = F.shape[0]
    m = np.zeros(n)
    s = np.zeros(n)
    e = np.zeros(n)
    act = np.zeros(n, np.int64)
    for t in range(T):
        h = harv[t]
        A = (d0 + dh * h) / mu
        Fp = F[t - 1] if t > 0 else Fprev
        hn = harv[t + 1] if t + 1 < T else hnext
        for r in range(R):
            zp = z[r]
            if sigz > 0.0:
                z[r] = rz * z[r] + zs * normal(st)
            Nt = (nrel[r] + z[r]) * F[t]
            Np = (nrel[r] + zp) * Fp
            # 1. margins
            for i in range(n):
                if K[r, i] <= 0.0:
                    m[i] = 0.0
                    continue
                if typ[r, i] == 0:
                    b1 = bid[r, i] + beta[r, i] * (Nt - Np)
                    b = b1 + lam[r, i] * (Nt - (mstar[r, i] + kappa[r, i] * h) * F[t] - b1)
                    bid[r, i] = b
                    m[i] = (Nt - b) / F[t]
                else:
                    rv, cnt = 0.0, 0
                    for j in range(n):
                        if j != i and K[r, j] > 0.0:
                            rv += mlast[r, j]
                            cnt += 1
                    ridx = _nearest(grid, rv / cnt) if cnt > 0 else NA // 2
                    sidx = h * NA * NA + kprev[r, i] * NA + ridx
                    if explore and uniform(st) < math.exp(-eps_beta * (step0 + t)):
                        a = int(uniform(st) * NA)
                        if a >= NA:
                            a = NA - 1
                    else:
                        a = 0
                        for k in range(1, NA):
                            if Q[r, i, sidx, k] > Q[r, i, sidx, a]:
                                a = k
                    if force[0] == r and force[1] == i:  # a forced action (the punishment experiment)
                        a = force[2]
                    act[i] = a
                    m[i] = grid[a]
                    bid[r, i] = Nt - grid[a] * F[t]
            # 2. shares
            top = 0.0
            for i in range(n):
                if K[r, i] > 0.0:
                    u = math.log(K[r, i]) + A - m[i] / mu
                    if u > top:
                        top = u
            den = math.exp(-top)
            for i in range(n):
                if K[r, i] > 0.0:
                    s[i] = math.exp(math.log(K[r, i]) + A - m[i] / mu - top)
                    den += s[i]
                else:
                    s[i] = 0.0
            num, sw = 0.0, 0.0
            for i in range(n):
                s[i] /= den
                e[i] = s[i] * m[i]
                num += s[i] * (Nt - m[i] * F[t])
                sw += s[i]
                out_m[t, r, i] = m[i]
                out_s[t, r, i] = s[i]
            out_price[t, r] = num / sw if sw > 0 else np.nan
            # 3-5. learning
            for i in range(n):
                if K[r, i] <= 0.0:
                    continue
                ema[r, i] = (1 - EMA_W) * ema[r, i] + EMA_W * e[i]
                sel[r, i] = (1 - SEL_W) * sel[r, i] + SEL_W * e[i]
                if typ[r, i] == 0:
                    if e[i] < asp[r, i] and uniform(st) < rho:
                        out_search[t, r] += 1
                        if uniform(st) < 0.5:
                            best, bv = -1, -1e300
                            for j in range(n):
                                if j != i and K[r, j] > 0.0 and ema[r, j] > bv:
                                    bv = ema[r, j]
                                    best = j
                            if best >= 0:
                                if typ[r, best] == 0:
                                    mstar[r, i] = mstar[r, best]
                                    kappa[r, i] = kappa[r, best]
                                    beta[r, i] = beta[r, best]
                                    lam[r, i] = lam[r, best]
                                else:
                                    mstar[r, i] = m[best] - kappa[r, i] * h
                                mstar[r, i] += 0.25 * sig * normal(st)
                        else:
                            mstar[r, i] += sig * normal(st)
                            beta[r, i] += 5.0 * sig * normal(st)
                            lam[r, i] += 3.0 * sig * normal(st)
                            kappa[r, i] += sig * normal(st)
                        mstar[r, i] = min(max(mstar[r, i], -0.05), 0.4)
                        kappa[r, i] = min(max(kappa[r, i], -0.05), 0.2)
                        beta[r, i] = min(max(beta[r, i], 0.0), 1.2)
                        lam[r, i] = min(max(lam[r, i], 0.02), 1.0)
                    asp[r, i] = (1 - ASP_W) * asp[r, i] + ASP_W * e[i]
                elif learn:
                    rv, cnt = 0.0, 0
                    for j in range(n):
                        if j != i and K[r, j] > 0.0:
                            rv += mlast[r, j]
                            cnt += 1
                    ridx0 = _nearest(grid, rv / cnt) if cnt > 0 else NA // 2
                    s0 = h * NA * NA + kprev[r, i] * NA + ridx0
                    rv, cnt = 0.0, 0
                    for j in range(n):
                        if j != i and K[r, j] > 0.0:
                            rv += m[j]
                            cnt += 1
                    ridx1 = _nearest(grid, rv / cnt) if cnt > 0 else NA // 2
                    s1 = hn * NA * NA + act[i] * NA + ridx1
                    best = Q[r, i, s1, 0]
                    for k in range(1, NA):
                        if Q[r, i, s1, k] > best:
                            best = Q[r, i, s1, k]
                    a = act[i]
                    Q[r, i, s0, a] += ALPHA * (e[i] + GAMMA * best - Q[r, i, s0, a])
                if typ[r, i] == 1:
                    kprev[r, i] = act[i]
            # 6. selection
            if select:
                tot, wbar, alive = 0.0, 0.0, 0
                for i in range(n):
                    if K[r, i] > 0.0:
                        tot += K[r, i]
                        wbar += K[r, i] * sel[r, i]
                        alive += 1
                if alive > 0:
                    wbar /= tot
                    for i in range(n):
                        if K[r, i] > 0.0:
                            K[r, i] *= 1.0 + G_SIZE * (sel[r, i] - wbar) / max(abs(wbar), 1e-9)
                            if K[r, i] < K_EXIT:
                                K[r, i] = 0.0
                                vac[r, i] = VACANCY
                for i in range(n):
                    if K[r, i] <= 0.0:
                        vac[r, i] -= 1
                        if vac[r, i] <= 0:
                            _enter(r, i, n, typ, mstar, kappa, beta, lam, bid, asp, ema, sel, K, kprev, Q, Nt, F[t], grid)
                tot, alive = 0.0, 0
                for i in range(n):
                    if K[r, i] > 0.0:
                        tot += K[r, i]
                        alive += 1
                for i in range(n):
                    if K[r, i] > 0.0:
                        K[r, i] *= alive / tot
            for i in range(n):
                mlast[r, i] = m[i]
                out_K[t, r, i] = K[r, i]
                out_typ[t, r, i] = typ[r, i] if K[r, i] > 0.0 else -1


@njit(cache=True)
def _nearest(grid, x):
    best, bd = 0, abs(grid[0] - x)
    for k in range(1, grid.shape[0]):
        d = abs(grid[k] - x)
        if d < bd:
            bd = d
            best = k
    return best


@njit(cache=True)
def _enter(r, i, n, typ, mstar, kappa, beta, lam, bid, asp, ema, sel, K, kprev, Q, Nt, Ft, grid):
    best, bv = -1, -1e300
    for j in range(n):
        if j != i and K[r, j] > 0.0 and sel[r, j] > bv:
            bv = sel[r, j]
            best = j
    if best < 0:  # the whole market emptied: a routine entrant at the middle of the grid
        typ[r, i] = 0
        mstar[r, i] = grid[NA // 2]
        kappa[r, i] = 0.0
        beta[r, i] = 1.0
        lam[r, i] = 0.2
        asp[r, i] = 0.0
        ema[r, i] = 0.0
        sel[r, i] = 0.0
    else:
        typ[r, i] = typ[r, best]
        mstar[r, i] = mstar[r, best]
        kappa[r, i] = kappa[r, best]
        beta[r, i] = beta[r, best]
        lam[r, i] = lam[r, best]
        asp[r, i] = asp[r, best]
        ema[r, i] = ema[r, best]
        sel[r, i] = sel[r, best]
        kprev[r, i] = kprev[r, best]
        for a in range(Q.shape[2]):
            for k in range(Q.shape[3]):
                Q[r, i, a, k] = Q[r, best, a, k]
    bid[r, i] = Nt - mstar[r, i] * Ft  # an entrant starts at its off-season target
    K[r, i] = K_ENTRY


# ---------------------------------------------------------------- Python side
def margin_grid(mu: float, dh: float, n: int, d0: float = D0) -> np.ndarray:
    """Calvano's grid: from 10% below the off-season Nash margin to 10% above the harvest monopsony margin."""
    mN = market.nash_margin(n, d0 / mu, mu)
    mM = market.monopsony_margin(n, (d0 + dh) / mu, mu)
    span = mM - mN
    return mN - 0.1 * span + 1.2 * span * np.arange(NA) / (NA - 1)


class Market:
    """State of R local markets with n buyer slots each."""

    def __init__(self, nrel, n, par, learner_share=0.0, seed=1, Q=None):
        self.nrel = np.asarray(nrel, float)
        R = len(self.nrel)
        par = list(par) + [RHO_Z, D0][len(par) - 5:] if len(par) < 7 else list(par)
        self.n, self.par = n, np.asarray(par, float)  # (mu, dh, rho, sig, sigz, rho_z, d0); the last two default
        mu, dh = self.par[0], self.par[1]
        self.d0 = self.par[6]
        self.grid = margin_grid(mu, dh, n, self.d0)
        self.st = np.array([np.uint64(seed & 0xFFFFFFFF)], np.uint64)
        nl = int(round(learner_share * n))
        self.typ = np.zeros((R, n), np.int64)
        self.typ[:, :nl] = 1
        mN = market.nash_margin(n, self.d0 / mu, mu)
        self.mstar = np.empty((R, n))
        self.beta = np.empty((R, n))
        self.lam = np.empty((R, n))
        for r in range(R):
            for i in range(n):
                self.mstar[r, i] = mN * (1 + 0.2 * normal(self.st))
                self.beta[r, i] = 0.6 + 0.4 * uniform(self.st)
                self.lam[r, i] = 0.05 + 0.25 * uniform(self.st)
        self.kappa = np.zeros((R, n))
        self.z = np.zeros(R)
        self.bid = np.zeros((R, n))
        self.asp = np.full((R, n), mN / (n + 1))
        self.ema = self.asp.copy()
        self.sel = self.asp.copy()
        self.K = np.ones((R, n))
        self.vac = np.zeros((R, n), np.int64)
        self.kprev = np.full((R, n), NA // 2, np.int64)
        self.Q = np.zeros((R, n, 2 * NA * NA, NA)) if Q is None else Q.copy()
        self.mlast = np.full((R, n), self.grid[NA // 2])  # last week's margins, seen by the learners
        self.Flast = None
        self.started = False

    def run(self, F, harv, explore=False, eps_beta=4e-6, step0=0, learn=True, select=True, h_next=None, force=None):
        """Advance len(F) weeks. h_next is the harvest flag of the week after the last one (the learners'
        next state); by default the last flag repeats. Successive calls continue the same history."""
        F = np.asarray(F, float)
        harv = np.asarray(harv, np.int64)
        R, n, T = len(self.nrel), self.n, len(F)
        if not self.started:
            self.bid[:] = (self.nrel[:, None] - self.mstar) * F[0]
            self.Flast = F[0]
            self.started = True
        hn = int(harv[-1] if h_next is None else h_next)
        out = dict(price=np.zeros((T, R)), m=np.zeros((T, R, n)), s=np.zeros((T, R, n)), K=np.zeros((T, R, n)),
                   typ=np.zeros((T, R, n), np.int64), search=np.zeros((T, R), np.int64))
        core(F, harv, self.nrel, n, self.par, self.typ, self.mstar, self.kappa, self.beta, self.lam, self.bid, self.z, self.asp,
             self.ema, self.sel, self.K, self.vac, self.kprev, self.Q, self.grid, self.mlast, float(self.Flast), hn,
             np.array(force if force is not None else (-1, -1, -1), np.int64), self.st, explore, eps_beta,
             step0, learn, select, out["price"], out["m"], out["s"], out["K"], out["typ"], out["search"])
        self.Flast = F[-1]
        return out


def netback(c0: float, phi: float, km) -> np.ndarray:
    return 1.0 - c0 - phi * np.asarray(km, float) / 100.0
