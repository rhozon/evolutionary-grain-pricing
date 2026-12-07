import json

import numpy as np
import pandas as pd
import pytest

from egp import experiments as ex

PANEL = "C:/Users/rodri/data/evo-grain/work/weekly.parquet"


@pytest.fixture()
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "RES", tmp_path)
    fit = {"n": 2, "J": 1.0, "theta": {"c0": 0.06, "phi": 0.006, "mu": 0.006, "dh": 0.15, "rho_z": 0.6, "sigz": 0.015}}
    (tmp_path / "fit_soy_n2.json").write_text(json.dumps(fit))
    d = pd.read_parquet(PANEL)
    d = d[(d["product"] == "soy") & d["week"].dt.year.between(2011, 2013)]
    keep = d.groupby("region")["km"].first().sort_values().index[::6]
    return d[d["region"].isin(keep)]


def test_e1_rows_cover_every_learner_count(setup):
    res, Qs = ex.e1("soy", setup, t_max=25_000, seeds=(1,))
    assert [r["learners"] for r in res["rows"]] == [0, 1, 2]
    assert set(Qs) == {0, 1, 2}
    for r in res["rows"]:
        assert -0.5 < r["rb"] < 0.1 and np.isfinite(r["delta"]) and 0 <= r["learner_size_end"] <= 1


def test_e2_deviation_lowers_own_margin_first(setup):
    _, Qs = ex.e1("soy", setup, t_max=25_000, seeds=(1,))
    r = ex.e2("soy", setup, Qs[2], 2, weeks=8)
    assert len(r["own"]) == 8 and r["own"][0] <= r["pre_own"] + 1e-12
    assert r["nash"] < r["mono"]
