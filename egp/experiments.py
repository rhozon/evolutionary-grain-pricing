"""Experiments on the calibrated market (results/fit_<product>_n<N>.json; N with the lowest J).

E1  Share of Q-learning buyers, 0 to 100%: collusion index, farm-gate basis, who survives selection.
E2  Punishment: one buyer raises its bid for one week (its one-week best response); how do rivals answer?
E3  Selection on the real CBOT path: sizes of learners against routines; the routines' harvest discount.
E4  Real episodes (2012 drought, 2020-22 boom, 2023-24 fall): model basis against the observed one.
E5  Storage and freight: halve the harvest pressure dh; cut freight phi by 30%.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np

from egp import calibrate, market, moments, qlearn, run, sim

RES = Path(__file__).resolve().parents[1] / "results"
SEEDS = (1, 2, 3)


# ---------------------------------------------------------------- the calibrated market
def best_fit(product):
    fits = [json.loads(p.read_text()) for p in sorted(RES.glob(f"fit_{product}_n*.json"))]
    return min(fits, key=lambda r: r["J"]), fits


def theta_of(fit):
    return tuple(fit["theta"][k] for k in calibrate.NAMES)


def par_of(theta):
    c0, phi, mu, dh, rz, sigz = theta
    return (mu, dh, run.RHO, run.SIG, sigz, rz)


def nrel_of(d, product, theta):
    return sim.netback(theta[0], theta[1], run.inputs(d, product)[4])


def warm(mk, F, harv):
    """The burn-in of run.simulate: ten stationary years at the first price."""
    mk.run(np.full(run.BURN, F[0]), np.resize(harv[:52], run.BURN), h_next=harv[0])


# ---------------------------------------------------------------- summaries
def delta_path(out, harv, mu, dh):
    """Weekly collusion index, averaged over markets with an alive buyer."""
    T, R, _ = out["m"].shape
    res = np.full(T, np.nan)
    for t in range(T):
        A = (sim.D0 + dh * harv[t]) / mu
        v = [qlearn.delta_week(out["s"][t, r], out["m"][t, r], out["K"][t, r], A, mu)
             for r in range(R) if (out["K"][t, r] > 0).any()]
        if v and np.isfinite(v).any():
            res[t] = np.nanmean(v)
    return res


def profit_parts(out, harv, mu, dh):
    """Weekly mean profit per alive buyer, and the symmetric Nash and joint-monopsony profits at the same
    outside option, averaged over markets with at least two alive buyers (NaN where there is none)."""
    T, R, _ = out["m"].shape
    pi, pn, pm = np.full(T, np.nan), np.full(T, np.nan), np.full(T, np.nan)
    cache = {}
    for t in range(T):
        A = (sim.D0 + dh * harv[t]) / mu
        a, b, c = [], [], []
        for r in range(R):
            alive = out["K"][t, r] > 0
            k = int(alive.sum())
            if k < 2:
                continue
            if (k, harv[t]) not in cache:
                cache[k, harv[t]] = tuple(market.profits(np.full(k, f(k, A, mu)), np.ones(k), A, mu)[0]
                                          for f in (market.nash_margin, market.monopsony_margin))
            a.append(float((out["s"][t, r] * out["m"][t, r])[alive].mean()))
            b.append(cache[k, harv[t]][0]); c.append(cache[k, harv[t]][1])
        if a:
            pi[t], pn[t], pm[t] = np.mean(a), np.mean(b), np.mean(c)
    return pi, pn, pm


def aggregate_delta(out, harv, mu, dh):
    """Collusion index of Calvano et al. on mean profits over the weeks (not a mean of weekly ratios,
    which explodes off-season, where Nash and joint-monopsony profits are close): all weeks, harvest, off."""
    pi, pn, pm = profit_parts(out, harv, mu, dh)
    ok = np.isfinite(pi)
    res = {}
    for k, w in (("all", ok), ("harvest", ok & (harv == 1)), ("off", ok & (harv == 0))):
        res[k] = float(market.delta(pi[w].mean(), pn[w].mean(), pm[w].mean())) if w.any() else float("nan")
        res["profit_to_nash_" + k] = float(pi[w].mean() / pn[w].mean()) if w.any() else float("nan")
    return res


def summarize(out, harv, theta, F, every=4):
    mu, dh = theta[2], theta[3]
    dl = delta_path(out, harv, mu, dh)
    ag = aggregate_delta(out, harv, mu, dh)
    pi, pn, pm = profit_parts(out, harv, mu, dh)
    yearly = []
    for a in range(0, len(pi), 52):
        w = np.isfinite(pi[a:a + 52])
        yearly.append(round(float(market.delta(pi[a:a + 52][w].mean(), pn[a:a + 52][w].mean(), pm[a:a + 52][w].mean())), 4)
                      if w.any() else None)
    alive = out["K"] > 0
    mh = float(out["m"][(harv == 1)[:, None, None] & alive].mean())
    mo = float(out["m"][(harv == 0)[:, None, None] & alive].mean())
    rb = out["price"] / F[:, None] - 1
    K, typ = out["K"], out["typ"]
    lk = np.where(typ == 1, K, 0).sum(axis=(1, 2)) / np.maximum(K.sum(axis=(1, 2)), 1e-12)
    return {"delta": ag["all"], "delta_harvest": ag["harvest"], "delta_off": ag["off"],
            "profit_to_nash": ag["profit_to_nash_all"], "profit_to_nash_harvest": ag["profit_to_nash_harvest"],
            "profit_to_nash_off": ag["profit_to_nash_off"], "margin_harvest": mh, "margin_off": mo,
            "delta_weekly_mean": float(np.nanmean(dl)), "rb": float(np.nanmean(rb)),
            "rb_harvest": float(np.nanmean(rb[harv == 1])), "rb_off": float(np.nanmean(rb[harv == 0])),
            "learner_size_end": float(lk[-1]), "learner_size_path": lk[::every].round(4).tolist(),
            "delta_year": yearly, "rb_path": np.round(np.nanmean(rb, axis=1)[::every], 5).tolist()}


# ---------------------------------------------------------------- E1 and E3
def e1(product, d, t_max=qlearn.T_MAX, seeds=SEEDS):
    """For each learner share: pretrain the learners in the stationary calibrated market, then run the
    real 2001-2025 path with selection on (learners keep learning, without exploring)."""
    fit, _ = best_fit(product)
    theta, n = theta_of(fit), fit["n"]
    wk, F, harv, _, _ = run.inputs(d, product)
    rows, Qs, pre = [], {}, {}
    for k in range(n + 1):
        share = k / n
        for seed in seeds:
            mk, info = qlearn.pretrain(nrel_of(d, product, theta), n, par_of(theta), share, product, seed=seed, t_max=t_max)
            if seed == seeds[0]:
                Qs[k] = mk.Q.copy()
                pre[k] = copy.deepcopy(mk)
            warm(mk, F, harv)
            s = summarize(mk.run(F, harv), harv, theta, F)
            s.update({"share": share, "learners": k, "seed": seed, **info})
            rows.append(s)
    return {"product": product, "n": n, "theta": fit["theta"], "weeks": [str(w.date()) for w in wk[::4]], "rows": rows}, Qs, pre


def e3_kappa(product, d, seeds=SEEDS):
    """Routines only, real path: the harvest discount kappa and the margin target m* as selection runs."""
    fit, _ = best_fit(product)
    theta, n = theta_of(fit), fit["n"]
    wk, F, harv, _, _ = run.inputs(d, product)
    res = []
    for seed in seeds:
        mk = sim.Market(nrel_of(d, product, theta), n, par_of(theta), seed=seed)
        warm(mk, F, harv)
        kap, ms = [], []
        for a in range(0, len(F), 52):
            mk.run(F[a:a + 52], harv[a:a + 52], h_next=harv[min(a + 52, len(F) - 1)])
            alive = mk.K > 0
            kap.append(float(mk.kappa[alive].mean()))
            ms.append(float(mk.mstar[alive].mean()))
        res.append({"seed": seed, "kappa": kap, "mstar": ms})
    mN = market.nash_margin(n, sim.D0 / theta[2], theta[2])
    mNh = market.nash_margin(n, (sim.D0 + theta[3]) / theta[2], theta[2])
    return {"years": [str(w.year) for w in wk[::52]], "runs": res, "nash_off": mN, "nash_harvest": mNh,
            "nash_gap": mNh - mN}


# ---------------------------------------------------------------- E2
def best_response(grid, m, K, A, mu, i):
    best, bv = 0, -np.inf
    for a, g in enumerate(grid):
        x = m.copy()
        x[i] = g
        v = market.profits(x, K, A, mu)[i]
        if v > bv:
            best, bv = a, v
    return best


def e2(product, mk0, learners, warmup=156, weeks=26):
    """Impulse response of a one-week deviation. From the end of pretraining (stationary market, F = 1,
    the harvest calendar repeating), play greedily without learning or selection for `warmup` weeks; in
    the next off-season week, buyer 0 of one market (a learner) plays its one-week best response against
    its rivals' last margins. The same market is also run without the deviation; both paths are kept,
    and the response is the difference, averaged over the markets."""
    fit, _ = best_fit(product)
    theta, n = theta_of(fit), fit["n"]
    mu, dh = theta[2], theta[3]
    mk = copy.deepcopy(mk0)
    h = qlearn.harvest_cycle(product, warmup + 52 + weeks + 1)
    t0 = warmup + int(np.argmax(h[warmup:] == 0))
    mk.run(np.ones(t0), h[:t0], learn=False, select=False, h_next=h[t0])
    R = len(mk.nrel)
    A = (sim.D0 + dh * h[t0]) / mu
    paths = {"own_dev": [], "own_base": [], "riv_dev": [], "riv_base": []}
    tried = 0
    for r in range(R):
        dev, base = copy.deepcopy(mk), copy.deepcopy(mk)
        alive = mk.K[r] > 0
        if not alive[0] or alive.sum() < 2:
            continue
        a = best_response(mk.grid, mk.mlast[r].copy(), mk.K[r], A, mu, 0)
        od, ob, rd, rb = [], [], [], []
        for j in range(weeks):
            t = t0 + j
            md = dev.run(np.ones(1), h[t:t + 1], learn=False, select=False, h_next=h[t + 1],
                         force=(r, 0, a) if j == 0 else None)["m"][0, r]
            mb = base.run(np.ones(1), h[t:t + 1], learn=False, select=False, h_next=h[t + 1])["m"][0, r]
            od.append(md[0]); ob.append(mb[0])
            rd.append(md[1:][dev.K[r, 1:] > 0].mean()); rb.append(mb[1:][base.K[r, 1:] > 0].mean())
        tried += 1
        if abs(od[0] - ob[0]) < 1e-12:  # the best response is what it plays anyway: no deviation to answer
            continue
        for k, v in zip(paths, (od, ob, rd, rb)):
            paths[k].append(v)
    out = {k: (np.mean(v, axis=0).tolist() if v else []) for k, v in paths.items()}
    gap = (float(np.mean(np.array(out["riv_dev"][1:9]) - np.array(out["riv_base"][1:9]))) if paths["own_dev"] else float("nan"))
    out.update({"learners": learners, "n": n, "markets": len(paths["own_dev"]), "markets_tried": tried,
                "harvest": h[t0:t0 + weeks].tolist(), "nash": market.nash_margin(n, A, mu),
                "mono": market.monopsony_margin(n, A, mu), "rival_gap_mean_8w": gap})
    return out


# ---------------------------------------------------------------- E4
EPISODES = {"2012": ("2012-05-01", "2012-12-31"), "2020-22": ("2020-03-01", "2022-06-30"),
            "2023-24": ("2023-01-01", "2024-12-31")}


def e4(product, d, Qs, seeds=SEEDS):
    """Weekly cross-market mean relative basis: observed against routines-only and learners-only models."""
    fit, _ = best_fit(product)
    theta, n = theta_of(fit), fit["n"]
    wk, F, harv, regions, km = run.inputs(d, product)
    x = d[d["product"] == product]
    obs = (x["price"] / x["F"] - 1).groupby(x["week"]).mean().reindex(wk).to_numpy()
    sims = {}
    for label, k in (("routines", 0), ("learners", n)):
        paths = []
        for seed in seeds:
            mk = sim.Market(nrel_of(d, product, theta), n, par_of(theta), learner_share=k / n, seed=seed, Q=Qs[k])
            warm(mk, F, harv)
            paths.append(np.nanmean(mk.run(F, harv)["price"] / F[:, None] - 1, axis=1))
        sims[label] = np.mean(paths, axis=0)
    ep = {}
    for name, (a, b) in EPISODES.items():
        m = (wk >= np.datetime64(a)) & (wk <= np.datetime64(b))
        ep[name] = {"weeks": [str(w.date()) for w in wk[m]], "F": F[m].round(2).tolist(), "observed": np.round(obs[m], 4).tolist(),
                    **{k: np.round(v[m], 4).tolist() for k, v in sims.items()}}
    ok = np.isfinite(obs)
    corr = {k: float(np.corrcoef(obs[ok], v[ok])[0, 1]) for k, v in sims.items()}
    return {"episodes": ep, "corr_level": corr}


# ---------------------------------------------------------------- E5
def e5(product, d, Qs, seeds=SEEDS):
    fit, _ = best_fit(product)
    theta, n = theta_of(fit), fit["n"]
    wk, F, harv, _, km = run.inputs(d, product)
    cases = {"base": theta, "storage (dh x 0.5)": theta[:3] + (theta[3] * 0.5,) + theta[4:],
             "freight (phi x 0.7)": theta[:1] + (theta[1] * 0.7,) + theta[2:]}
    out = {}
    for label, k in (("routines", 0), ("learners", n)):
        for cname, th in cases.items():
            rb, rbh, far = [], [], []
            for seed in seeds:
                mk = sim.Market(nrel_of(d, product, th), n, par_of(th), learner_share=k / n, seed=seed, Q=Qs[k])
                warm(mk, F, harv)
                o = mk.run(F, harv)
                r = o["price"] / F[:, None] - 1
                rb.append(np.nanmean(r))
                rbh.append(np.nanmean(r[harv == 1]) - np.nanmean(r[harv == 0]))
                far.append(np.nanmean(r[:, km > np.median(km)]))
            out[f"{label} | {cname}"] = {"rb": float(np.mean(rb)), "harvest_gap": float(np.mean(rbh)),
                                         "rb_far": float(np.mean(far))}
    return out


# ---------------------------------------------------------------- out of sample
def out_of_sample(product, d_test):
    fit, fits = best_fit(product)
    obs = json.loads((RES / f"observed_{product}.json").read_text())["test"]
    rows = {}
    for f in fits:
        m = calibrate.sim_moments(d_test[d_test["product"] == product], product, theta_of(f), f["n"])
        rows[f["n"]] = dict(zip(calibrate.ALL, m.tolist()))
    return {"best_n": fit["n"], "observed": obs, "simulated": rows}


def save(name, obj):
    RES.mkdir(exist_ok=True)
    (RES / name).write_text(json.dumps(obj, indent=1), encoding="utf-8")
