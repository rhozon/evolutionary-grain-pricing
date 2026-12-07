import base64

import numpy as np

from egp import export


def test_q_tables_round_trip_as_float32():
    q = np.random.default_rng(0).normal(size=(2, 450, 15))
    back = np.frombuffer(base64.b64decode(export.encode_q(q)), dtype="<f4").reshape(q.shape)
    assert np.allclose(back, q.astype(np.float32))


def test_basis_codes_keep_gaps():
    assert export.codes(np.array([-0.0951, np.nan, 0.0004])) == [-95, None, 0]


def test_e5_rows_carry_buyers_and_case():
    rows = export.e5_rows({"routines | base": {"rb": -0.1, "harvest_gap": -0.02, "rb_far": -0.12},
                           "learners | storage (dh x 0.5)": {"rb": -0.09, "harvest_gap": -0.01, "rb_far": -0.11}})
    assert [(r["buyers"], r["case"]) for r in rows] == [("routines", "base"), ("learners", "storage")]


def test_strict_json_turns_non_finite_into_null():
    import json
    s = export.strict_json({"a": float("nan"), "b": [1.0, float("inf"), {"c": np.float64("nan")}], "d": 2})
    assert json.loads(s) == {"a": None, "b": [1.0, None, {"c": None}], "d": 2}
