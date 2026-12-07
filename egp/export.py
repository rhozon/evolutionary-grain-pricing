"""Write site/data.json for the browser app: the calibrated market of each grain, the weekly CBOT price
in R$ per bag and the observed relative basis (derived weekly series only), one market's pretrained
Q tables, and the results the article reports."""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np

from egp import calibrate, cli, experiments as ex, run, sim

SITE = Path(__file__).resolve().parents[1] / "site"
Q_MARKET = 0  # the app gives every market the tables learned in this one
EP_KEYS = {"2012 drought": "2012", "2020-22 boom": "2020-22", "2023-24 fall": "2023-24"}


def _finite(x):
    if isinstance(x, dict):
        return {k: _finite(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_finite(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return float(x) if np.isfinite(x) else None
    return x


def strict_json(obj) -> str:
    """JSON that browsers parse: NaN and infinities (an experiment with nothing to measure) become null."""
    return json.dumps(_finite(obj), separators=(",", ":"), allow_nan=False)


def encode_q(q) -> str:
    return base64.b64encode(np.ascontiguousarray(q, dtype="<f4").tobytes()).decode("ascii")


def codes(rb) -> list:
    """Relative basis in thousandths, None where the market did not quote that week."""
    return [None if not np.isfinite(v) else int(round(1000 * v)) for v in rb]


def e5_rows(e5: dict) -> list:
    rows = []
    for key, v in e5.items():
        buyers, case = [x.strip() for x in key.split("|")]
        rows.append({"buyers": buyers, "case": case.split(" ")[0], **v})
    return rows


def product_block(product, d):
    fit, fits = ex.best_fit(product)
    theta, n = ex.theta_of(fit), fit["n"]
    wk, F, harv, regions, km = run.inputs(d, product)
    x = d[d["product"] == product].copy()
    x["rb"] = x["price"] / x["F"] - 1
    piv = x.pivot_table(index="week", columns="region", values="rb").reindex(index=wk, columns=regions)
    par = ex.par_of(theta)
    nrel = sim.netback(theta[0], theta[1], km)
    q = np.load(ex.RES / f"q_{product}.npz")
    coords = json.loads((SITE.parent / "data" / "coords.json").read_text(encoding="utf-8"))
    exp = json.loads((ex.RES / f"exp_{product}.json").read_text())
    block = {"n": n, "theta": fit["theta"], "par": list(par), "grid": sim.margin_grid(par[0], par[1], n).tolist(),
             "regions": [{"name": r, "km": round(float(k), 1), "nrel": float(v), "lat": coords[r][0], "lon": coords[r][1]}
                         for r, k, v in zip(regions, km, nrel)],
             "weeks": [str(w.date()) for w in wk], "F": np.round(F, 2).tolist(), "harv": "".join(map(str, harv.tolist())),
             "obs": [codes(piv[r].to_numpy()) for r in regions], "obsMean": codes(piv.mean(axis=1).to_numpy()),
             "Q": {"k1": encode_q(q["k1"][Q_MARKET, :1]), "kn": encode_q(q[f"k{n}"][Q_MARKET, :n])},
             "nashGap": exp["e3"]["nash_gap"]}
    return block, fit, fits, exp


def results_block(product, d, fit, fits, exp):
    obs = json.loads((ex.RES / f"observed_{product}.json").read_text())
    dfit = d[(d["product"] == product) & d["week"].dt.year.between(*cli.FIT_YEARS)]
    sim_fit = dict(zip(calibrate.ALL, calibrate.sim_moments(dfit, product, ex.theta_of(fit), fit["n"]).tolist()))
    rows = exp["e1"]["rows"]
    e1 = []
    for k in sorted({r["learners"] for r in rows}):
        g = [r for r in rows if r["learners"] == k]
        e1.append({"learners": k, **{f: float(np.mean([r[f] for r in g])) for f in
                   ("delta", "delta_harvest", "delta_off", "profit_to_nash", "rb", "rb_harvest", "rb_off", "learner_size_end", "converged_share")}})
    e4 = exp["e4"]
    e4 = {"episodes": {EP_KEYS.get(k, k): v for k, v in e4["episodes"].items()}, "corr_level": e4["corr_level"]}
    return {"best_n": fit["n"], "observed": obs, "sim_fit": sim_fit, "sim_test": exp["oos"]["simulated"][str(fit["n"])],
            "fits": [{"n": f["n"], "J": f["J"], "theta": f["theta"]} for f in sorted(fits, key=lambda f: f["n"])],
            "e1": e1, "e2": exp["e2"], "e3": exp["e3"], "e4": e4, "e5": e5_rows(exp["e5"])}


def main():
    d = cli.panel((cli.FIT_YEARS[0], cli.TEST_YEARS[1]))
    out = {"D0": sim.D0, "products": {}, "results": {}}
    for product in ("soy", "corn"):
        block, fit, fits, exp = product_block(product, d)
        out["products"][product] = block
        out["results"][product] = results_block(product, d, fit, fits, exp)
    c = json.loads((ex.RES / "calvano.json").read_text())
    out["calvano"] = {"delta_mean": c["delta_mean"], "delta_min": c["delta_min"], "delta_max": c["delta_max"], "runs": len(c["runs"]),
                      "converged": sum(r["converged"] for r in c["runs"])}
    (SITE / "data.json").write_text(strict_json(out), encoding="utf-8")


if __name__ == "__main__":
    main()
