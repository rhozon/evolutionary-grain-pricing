"""Command line: python -m egp.cli <step> [args]. Steps write JSON to results/."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from egp import calibrate, moments

PANEL = Path("C:/Users/rodri/data/evo-grain/work/weekly.parquet")
RES = Path(__file__).resolve().parents[1] / "results"
FIT_YEARS, TEST_YEARS = (2001, 2018), (2019, 2025)


def panel(years):
    d = pd.read_parquet(PANEL)
    return d[d["week"].dt.year.between(*years)]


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


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
