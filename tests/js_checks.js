// node tests/js_checks.js case.json out.json: runs site/core.js on a case written by test_js_port.py
const fs = require("fs");
const EGP = require("../site/core.js");
const c = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const mk = new EGP.Market({ nrel: c.nrel, n: c.n, par: c.par, learnerShare: c.learner_share, seed: c.seed, grid: c.grid });
const out = { price: [], m: [], K: [] };
const T = c.F.length;
for (let t = 0; t < T; t++) {
  const hn = t + 1 < T ? c.h[t + 1] : c.h[t];
  const force = c.force && c.force[3] === t ? { r: c.force[0], i: c.force[1], a: c.force[2] } : null;
  const w = mk.step(c.F[t], c.h[t], hn, { explore: c.explore, step0: 0, select: c.select, force });
  out.price.push(Array.from(w.price)); out.m.push(Array.from(w.m)); out.K.push(Array.from(w.K));
}
out.grid = mk.grid;
fs.writeFileSync(process.argv[3], JSON.stringify(out));
