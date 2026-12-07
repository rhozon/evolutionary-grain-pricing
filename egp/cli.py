"""Command line: python -m egp.cli <step> [args]. Steps write JSON to results/."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from egp import calibrate, moments

DATA = Path(os.environ.get("EGP_DATA", Path.home() / "data" / "evo-grain"))
PANEL = DATA / "work" / "weekly.parquet"
RES = Path(__file__).resolve().parents[1] / "results"
FIT_YEARS, TEST_YEARS = (2001, 2018), (2019, 2025)


def panel(years):
    d = pd.read_parquet(PANEL)
    return d[d["week"].dt.year.between(*years)]


def data(sima_panel):
    """Build work/weekly.parquet from the SIMA weekly panel and CBOT futures (downloaded if missing)."""
    from egp import data as dl
    raw = DATA / "raw"
    if not (raw / "ZS.parquet").exists():
        dl.fetch_cbot(raw)
    dl.build(DATA, Path(sima_panel))


def save(name, obj):
    RES.mkdir(exist_ok=True)
    (RES / name).write_text(json.dumps(obj, indent=1), encoding="utf-8")


def observed(product):
    out = {}
    for tag, yrs in (("fit", FIT_YEARS), ("test", TEST_YEARS)):
        m, sd = calibrate.observed(panel(yrs), product, B=100)
        out[tag] = {"years": yrs, "moments": dict(zip(calibrate.ALL, m.tolist())), "sd": dict(zip(calibrate.ALL, sd.tolist()))}
    save(f"observed_{product}.json", out)


def fit(product, n):
    obs = json.loads((RES / f"observed_{product}.json").read_text())["fit"]
    k = len(moments.TARGETS)
    target = np.array([obs["moments"][x] for x in moments.TARGETS])
    sd = np.array([obs["sd"][x] for x in moments.TARGETS])
    t = time.time()
    r = calibrate.fit(panel(FIT_YEARS)[lambda x: x["product"] == product], product, int(n), target, sd)
    r["seconds"] = round(time.time() - t)
    save(f"fit_{product}_n{n}.json", r)



def calvano():
    from egp import qlearn
    runs = [qlearn.calvano_run(seed=s) for s in range(1, 11)]
    d = np.array([r["delta"] for r in runs])
    env = qlearn.calvano_env()
    save("calvano.json", {"runs": runs, "delta_mean": float(d.mean()), "delta_min": float(d.min()), "delta_max": float(d.max()),
                          "m_nash": env["m_nash"], "m_mono": env["m_mono"]})
    print(d.round(3), d.mean().round(3), [r["periods"] for r in runs])



def experiments(product, t_max="2000000"):
    from egp import experiments as ex
    d = panel((FIT_YEARS[0], TEST_YEARS[1]))
    d = d[d["product"] == product]
    t0 = time.time()
    r1, Qs, pre = ex.e1(product, d, t_max=int(t_max))
    np.savez_compressed(RES / f"q_{product}.npz", **{f"k{k}": q.astype(np.float32) for k, q in Qs.items()})
    n = r1["n"]
    out = {"e1": r1,
           "e2": {"learners": ex.e2(product, pre[n], n), "one_learner": ex.e2(product, pre[1], 1)},
           "e3": ex.e3_kappa(product, d),
           "e4": ex.e4(product, d, Qs),
           "e5": ex.e5(product, d, Qs),
           "oos": ex.out_of_sample(product, panel(TEST_YEARS)),
           "seconds": round(time.time() - t0)}
    save(f"exp_{product}.json", out)


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
