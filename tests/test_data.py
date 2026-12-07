import numpy as np
import pandas as pd

from egp import data


def test_bag_conversion_soy():
    # 1000 US cents per bushel, PTAX 5: 10 US$/bu * 2.20462 bu/bag * 5 = 110.231 R$/bag
    assert abs(data.to_brl_bag(1000.0, 5.0, "soy") - 110.231) < 1e-3


def test_bag_conversion_corn():
    assert abs(data.to_brl_bag(500.0, 4.0, "corn") - 5.0 * 2.36210 * 4.0) < 1e-3


def test_km_ponta_grossa_to_port():
    km = data.road_km((-25.1392, -49.9922), (-25.5149, -48.5227))
    assert 100 < km / data.ROAD_FACTOR < 200
    assert abs(km - data.ROAD_FACTOR * data.haversine((-25.1392, -49.9922), (-25.5149, -48.5227))) < 1e-9


def test_weekly_future_uses_week_mean():
    idx = pd.to_datetime(["2020-01-06", "2020-01-07", "2020-01-13"])  # two days in one week, one in the next
    s = pd.Series([1000.0, 1100.0, 900.0], index=idx)
    w = data.weekly_mean(s)
    assert list(w.index) == list(pd.to_datetime(["2020-01-06", "2020-01-13"]))
    assert np.allclose(w.values, [1050.0, 900.0])
