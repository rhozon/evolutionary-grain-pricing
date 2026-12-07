import json

import numpy as np
import pandas as pd
import pytest

from egp import experiments as ex

from egp.cli import PANEL

pytestmark = pytest.mark.skipif(not PANEL.exists(), reason="data panel not built (python -m egp.cli data ...)")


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
    res, Qs, pre = ex.e1("soy", setup, t_max=25_000, seeds=(1,))
    assert [r["learners"] for r in res["rows"]] == [0, 1, 2]
    assert set(Qs) == {0, 1, 2}
    for r in res["rows"]:
        assert -0.5 < r["rb"] < 0.1 and np.isfinite(r["delta"]) and 0 <= r["learner_size_end"] <= 1


def test_e2_deviation_against_its_own_baseline(setup):
    _, Qs, pre = ex.e1("soy", setup, t_max=25_000, seeds=(1,))
    r = ex.e2("soy", pre[2], 2, warmup=20, weeks=8)
    assert r["markets_tried"] >= 1 and 0 <= r["markets"] <= r["markets_tried"]
    assert r["nash"] < r["mono"]
    if r["markets"]:
        assert len(r["own_dev"]) == 8 and r["own_dev"][0] != r["own_base"][0]
        assert np.isfinite(r["rival_gap_mean_8w"])

