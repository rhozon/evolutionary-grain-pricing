import numpy as np
import pandas as pd
import pytest

from egp import calibrate, moments, run

from egp.cli import PANEL

pytestmark = pytest.mark.skipif(not PANEL.exists(), reason="data panel not built (python -m egp.cli data ...)")


def small_panel():
    d = pd.read_parquet(PANEL)
    d = d[(d["product"] == "soy") & d["week"].dt.year.between(2010, 2014)]
    keep = d.groupby("region")["km"].first().sort_values().index[::3]
    return d[d["region"].isin(keep)]


def test_objective_is_smallest_at_the_truth():
    d = small_panel()
    truth = (0.07, 0.006, 0.02, 0.05, 0.8, 0.02)
    seeds = (11, 12)
    target = calibrate.sim_moments(d, "soy", truth, 3, seeds)[: len(moments.TARGETS)]
    w = np.ones(len(target))
    at = calibrate.objective(truth, d, "soy", 3, target, w, seeds)
    off = calibrate.objective((0.10, 0.006, 0.02, 0.05, 0.8, 0.02), d, "soy", 3, target, w, seeds)
    assert at < 1e-12 < off


def test_objective_penalises_broken_simulations():
    d = small_panel()
    bad = (0.2, 0.2, 0.002, 0.0, 0.5, 0.0)  # netback below zero for distant markets
    val = calibrate.objective(bad, d, "soy", 3, np.zeros(6), np.ones(6), (1,))
    assert np.isfinite(val) and val >= 1.0
