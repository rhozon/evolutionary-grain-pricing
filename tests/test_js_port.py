"""site/core.js must reproduce egp/sim.py: same seed, inputs and grid give the same path."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from egp import market, sim

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _run_js(tmp_path, case):
    case_path, out_path = tmp_path / "case.json", tmp_path / "out.json"
    case_path.write_text(json.dumps(case))
    subprocess.run(["node", str(ROOT / "tests" / "js_checks.js"), str(case_path), str(out_path)], check=True, cwd=ROOT)
    return json.loads(out_path.read_text())


@pytest.mark.parametrize("ls,select,explore", [(0.0, True, False), (1 / 3, True, True), (1.0, False, True)])
def test_js_matches_python(tmp_path, ls, select, explore):
    case, py = _zero_q_case(ls, select, explore)  # learners start from zero Q in both
    js = _run_js(tmp_path, case)
    assert np.allclose(js["grid"], case["grid"], rtol=0, atol=0)
    assert np.allclose(np.array(js["price"]), np.array(py["price"]), rtol=1e-10, atol=1e-8)
    # sizes compound weekly; exp and log differ by an ulp between libm and V8, so allow 1e-6
    assert np.allclose(np.array(js["K"]), np.array(py["K"]), rtol=1e-6, atol=1e-9)


def _zero_q_case(ls, select, explore, T=400, force=None):
    rng = np.random.default_rng(0)
    F = 60 * np.exp(np.cumsum(rng.normal(0, 0.03, T)))
    h = (((np.arange(T) % 52) >= 5) & ((np.arange(T) % 52) <= 17)).astype(int)
    par = [0.01, 0.1, 0.3, 0.01, 0.02, 0.7]
    nrel = list(sim.netback(0.06, 0.006, [100, 350, 600]))
    mk = sim.Market(nrel, 3, par, learner_share=ls, seed=9)
    py = {"price": [], "K": []}
    for t in range(T):
        f = tuple(force[:3]) if force and force[3] == t else None
        o = mk.run(F[t:t + 1], h[t:t + 1], explore=explore, step0=t, select=select,
                   h_next=h[t + 1] if t + 1 < T else h[t], force=f)
        py["price"].append(o["price"][0].tolist()); py["K"].append(o["K"][0].ravel().tolist())
    case = {"nrel": nrel, "n": 3, "par": par, "learner_share": ls, "seed": 9, "grid": mk.grid.tolist(),
            "F": F.tolist(), "h": h.tolist(), "explore": explore, "select": select, "force": force}
    return case, py


def test_js_forced_action(tmp_path):
    case, py = _zero_q_case(1.0, False, True, T=120, force=[1, 0, 0, 60])
    js = _run_js(tmp_path, case)
    assert np.allclose(np.array(js["price"]), np.array(py["price"]), rtol=1e-10, atol=1e-8)


def test_js_benchmarks_match():
    code = ("const E=require('./site/core.js');console.log(JSON.stringify([E.nashMargin(2,4,0.25),E.monopsonyMargin(2,4,0.25),"
            "E.marginGrid(0.01,0.1,3,0.04)]))")
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert np.isclose(out[0], market.nash_margin(2, 4, 0.25), atol=1e-12)
    assert np.isclose(out[1], market.monopsony_margin(2, 4, 0.25), atol=1e-12)
    assert np.allclose(out[2], sim.margin_grid(0.01, 0.1, 3, 0.04), atol=1e-12)


def test_js_human_player_with_greedy_margin_exits():
    code = """
const E=require('./site/core.js');
const mk=new E.Market({nrel:[0.9,0.9],n:3,par:[0.01,0.1,0.3,0.01,0.0,0.7],seed:3});
let w, kept=0, alive=0, exits=0, prevK=1;
for(let t=0;t<400;t++){ const h=(t%52)>=5&&(t%52)<=17?1:0;
  w=mk.step(60,h,h,{human:{r:0,i:0,m:mk.grid[14]}});
  if(prevK>0){ alive++; if(w.m[0]===mk.grid[14]) kept++; if(w.K[0]===0) exits++; }
  prevK=w.K[0]; }
console.log(JSON.stringify({kept, alive, exits}));
"""
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert out["kept"] == out["alive"]  # the hand-set margin applies in every week the slot starts alive
    assert out["exits"] >= 1  # a buyer that pays far below its rivals loses its suppliers and leaves


def test_js_clone_continues_the_same_path():
    code = """
const E=require('./site/core.js');
const a=new E.Market({nrel:[0.9,0.8],n:3,par:[0.02,0.2,0.3,0.01,0.02,0.6],seed:4,learnerShare:1/3});
for(let t=0;t<50;t++) a.step(60,t%3===0?1:0,0,{explore:true});
const b=a.clone(); let same=true;
for(let t=0;t<50;t++){ const x=a.step(61,0,0,{explore:true}), y=b.step(61,0,0,{explore:true});
  for(let r=0;r<2;r++) if(x.price[r]!==y.price[r]) same=false; }
b.K[0]=0.123; console.log(JSON.stringify({same, indep: a.K[0]!==0.123}));
"""
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert out["same"] and out["indep"]


def test_core_js_loads_as_a_browser_script():
    """In the page there is no `module`: the file must put its API on the global object as EGP."""
    code = ("const vm=require('vm'),fs=require('fs');const g={};vm.createContext(g);"
            "vm.runInContext(fs.readFileSync('site/core.js','utf8'),g);"
            "console.log(JSON.stringify({egp: typeof g.EGP, market: typeof (g.EGP||{}).Market}))")
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    assert out == {"egp": "object", "market": "function"}
