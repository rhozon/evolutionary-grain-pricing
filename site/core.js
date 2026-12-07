/* The weekly procurement market of egp/sim.py, line for line, for the browser.
   Same random stream (mulberry32), same order of draws, same updates, so a run here with the
   same seed, inputs and grid reproduces the Python run. Arrays are flat: buyer (r, i) is r*n + i. */
(function (glob) {
  "use strict";
  var NA = 15, D0 = 0, RHO_Z = 0.9, G_SIZE = 0.02, ASP_W = 0.1, EMA_W = 0.25, SEL_W = 1 / 13;
  var K_EXIT = 0.2, K_ENTRY = 0.5, VACANCY = 4, ALPHA = 0.15, GAMMA = 0.95, NS = 2 * NA * NA;

  function Rng(seed) { this.s = seed >>> 0; }
  Rng.prototype.uniform = function () {
    var a = (this.s + 0x6D2B79F5) | 0;
    this.s = a >>> 0;
    var t = Math.imul(a ^ (a >>> 15), a | 1);
    t = (t + Math.imul(t ^ (t >>> 7), t | 61)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  Rng.prototype.normal = function () {
    var u1 = this.uniform(), u2 = this.uniform();
    return Math.sqrt(-2 * Math.log(1 - u1)) * Math.cos(2 * Math.PI * u2);
  };

  /* logit benchmarks (market.py): symmetric share, Nash and joint-monopsony margins */
  function symShare(n, A, mu, m) { var x = Math.exp(A - m / mu); return x / (1 + n * x); }
  function root(f, lo, hi) {
    var flo = f(lo);
    for (var k = 0; k < 200; k++) {
      var mid = 0.5 * (lo + hi), fm = f(mid);
      if ((fm < 0) === (flo < 0)) { lo = mid; flo = fm; } else { hi = mid; }
      if (hi - lo < 1e-15) break;
    }
    return 0.5 * (lo + hi);
  }
  function hiBound(A, mu) { return 50 * mu + 10 * Math.abs(A) * mu + 1; }
  function nashMargin(n, A, mu) {
    return root(function (m) { return m - mu / (1 - symShare(n, A, mu, m)); }, 1e-12, hiBound(A, mu));
  }
  function monopsonyMargin(n, A, mu) {
    return root(function (m) { return m - mu / (1 - n * symShare(n, A, mu, m)); }, 1e-12, hiBound(A, mu));
  }
  function profitSym(n, A, mu, m) { return symShare(n, A, mu, m) * m; }
  function marginGrid(mu, dh, n, d0) {
    var mN = nashMargin(n, d0 / mu, mu), mM = monopsonyMargin(n, (d0 + dh) / mu, mu), span = mM - mN, g = [];
    for (var k = 0; k < NA; k++) g.push(mN - 0.1 * span + 1.2 * span * k / (NA - 1));
    return g;
  }
  function nearest(grid, x) {
    var best = 0, bd = Math.abs(grid[0] - x);
    for (var k = 1; k < grid.length; k++) { var d = Math.abs(grid[k] - x); if (d < bd) { bd = d; best = k; } }
    return best;
  }

  /* cfg: {nrel: [R], n, par: [mu, dh, rho, sig, sigz, rho_z?, d0?], learnerShare, seed, grid?, Q?} */
  function Market(cfg) {
    var R = cfg.nrel.length, n = cfg.n, par = cfg.par.slice();
    if (par.length < 6) par.push(RHO_Z);
    if (par.length < 7) par.push(D0);
    this.R = R; this.n = n; this.par = par; this.nrel = cfg.nrel.slice();
    this.d0 = par[6];
    this.grid = cfg.grid ? cfg.grid.slice() : marginGrid(par[0], par[1], n, this.d0);
    this.rng = new Rng(cfg.seed === undefined ? 1 : cfg.seed);
    var nl = Math.round((cfg.learnerShare || 0) * n), N = R * n, mN = nashMargin(n, this.d0 / par[0], par[0]);
    var f = function () { return new Float64Array(N); };
    this.typ = new Int32Array(N); this.mstar = f(); this.kappa = f(); this.beta = f(); this.lam = f();
    for (var r = 0; r < R; r++) for (var i = 0; i < n; i++) {
      var b = r * n + i;
      this.typ[b] = i < nl ? 1 : 0;
      this.mstar[b] = mN * (1 + 0.2 * this.rng.normal());
      this.beta[b] = 0.6 + 0.4 * this.rng.uniform();
      this.lam[b] = 0.05 + 0.25 * this.rng.uniform();
    }
    this.z = new Float64Array(R); this.bid = f();
    this.asp = f(); this.ema = f(); this.sel = f(); this.K = f(); this.vac = new Int32Array(N);
    this.kprev = new Int32Array(N); this.mlast = f();
    for (var b2 = 0; b2 < N; b2++) {
      this.asp[b2] = this.ema[b2] = this.sel[b2] = mN / (n + 1);
      this.K[b2] = 1; this.kprev[b2] = NA >> 1; this.mlast[b2] = this.grid[NA >> 1];
    }
    this.Q = cfg.Q ? Float64Array.from(cfg.Q) : new Float64Array(N * NS * NA);
    this.Flast = null; this.t = 0;
  }

  /* One week. Ft: CBOT price; h, hn: harvest flags of this and next week.
     opts: {explore, epsBeta, step0, learn, select, force: {r, i, a}, human: {r, i, m}}. force fixes a
     learner's action (the punishment experiment); human sets buyer (r, i)'s margin by hand (the app's
     player: it neither searches nor learns, but selection treats it like anyone else). Returns this
     week's prices, margins, shares, sizes, types, searches and what each routine did (ev: 0 kept its
     routine, 1 imitated, 2 mutated). Neither option changes the random stream of the other buyers. */
  Market.prototype.step = function (Ft, h, hn, opts) {
    opts = opts || {};
    var explore = !!opts.explore, epsBeta = opts.epsBeta === undefined ? 4e-6 : opts.epsBeta;
    var learn = opts.learn === undefined ? true : opts.learn, select = opts.select === undefined ? true : opts.select;
    var step0 = opts.step0 || 0, force = opts.force || null, human = opts.human || null;
    var R = this.R, n = this.n, p = this.par, mu = p[0], dh = p[1], rho = p[2], sig = p[3], sigz = p[4], rz = p[5];
    var zs = Math.sqrt(1 - rz * rz) * sigz, grid = this.grid, rng = this.rng;
    if (this.Flast === null) {
      for (var r0 = 0; r0 < R; r0++) for (var i0 = 0; i0 < n; i0++) this.bid[r0 * n + i0] = (this.nrel[r0] - this.mstar[r0 * n + i0]) * Ft;
      this.Flast = Ft;
    }
    var Fp = this.Flast, A = (this.d0 + dh * h) / mu, tt = this.t;
    var res = { price: new Float64Array(R), m: new Float64Array(R * n), s: new Float64Array(R * n), K: new Float64Array(R * n),
      typ: new Int32Array(R * n), search: new Int32Array(R), act: new Int32Array(R * n), state: new Int32Array(R * n),
      ev: new Int32Array(R * n), e: new Float64Array(R * n), N: new Float64Array(R) };
    var m = new Float64Array(n), s = new Float64Array(n), e = new Float64Array(n), act = new Int32Array(n);
    for (var r = 0; r < R; r++) {
      var o = r * n, zp = this.z[r];
      if (sigz > 0) this.z[r] = rz * this.z[r] + zs * rng.normal();
      var Nt = (this.nrel[r] + this.z[r]) * Ft, Np = (this.nrel[r] + zp) * Fp, i, j, k, b;
      // 1. margins
      for (i = 0; i < n; i++) {
        b = o + i;
        if (this.K[b] <= 0) { m[i] = 0; continue; }
        if (human && human.r === r && human.i === i) { m[i] = human.m; this.bid[b] = Nt - human.m * Ft; continue; }
        if (this.typ[b] === 0) {
          var b1 = this.bid[b] + this.beta[b] * (Nt - Np);
          var bb = b1 + this.lam[b] * (Nt - (this.mstar[b] + this.kappa[b] * h) * Ft - b1);
          this.bid[b] = bb; m[i] = (Nt - bb) / Ft;
        } else {
          var rv = 0, cnt = 0;
          for (j = 0; j < n; j++) if (j !== i && this.K[o + j] > 0) { rv += this.mlast[o + j]; cnt++; }
          var ridx = cnt > 0 ? nearest(grid, rv / cnt) : NA >> 1;
          var sidx = h * NA * NA + this.kprev[b] * NA + ridx, a, qb = (b * NS + sidx) * NA;
          res.state[b] = sidx;
          if (explore && rng.uniform() < Math.exp(-epsBeta * (step0 + tt))) {
            a = Math.floor(rng.uniform() * NA); if (a >= NA) a = NA - 1;
          } else {
            a = 0;
            for (k = 1; k < NA; k++) if (this.Q[qb + k] > this.Q[qb + a]) a = k;
          }
          if (force && force.r === r && force.i === i) a = force.a;
          act[i] = a; m[i] = grid[a]; this.bid[b] = Nt - grid[a] * Ft;
        }
      }
      // 2. shares
      var top = 0;
      for (i = 0; i < n; i++) if (this.K[o + i] > 0) { var u = Math.log(this.K[o + i]) + A - m[i] / mu; if (u > top) top = u; }
      var den = Math.exp(-top);
      for (i = 0; i < n; i++) {
        if (this.K[o + i] > 0) { s[i] = Math.exp(Math.log(this.K[o + i]) + A - m[i] / mu - top); den += s[i]; } else s[i] = 0;
      }
      var num = 0, sw = 0;
      for (i = 0; i < n; i++) {
        s[i] /= den; e[i] = s[i] * m[i]; num += s[i] * (Nt - m[i] * Ft); sw += s[i];
        res.m[o + i] = m[i]; res.s[o + i] = s[i]; res.act[o + i] = act[i]; res.e[o + i] = e[i];
      }
      res.N[r] = Nt;
      res.price[r] = sw > 0 ? num / sw : NaN;
      // 3-5. learning
      for (i = 0; i < n; i++) {
        b = o + i;
        if (this.K[b] <= 0) continue;
        if (human && human.r === r && human.i === i) {
          this.ema[b] = (1 - EMA_W) * this.ema[b] + EMA_W * e[i];
          this.sel[b] = (1 - SEL_W) * this.sel[b] + SEL_W * e[i];
          continue;
        }
        this.ema[b] = (1 - EMA_W) * this.ema[b] + EMA_W * e[i];
        this.sel[b] = (1 - SEL_W) * this.sel[b] + SEL_W * e[i];
        if (this.typ[b] === 0) {
          if (e[i] < this.asp[b] && rng.uniform() < rho) {
            res.search[r] += 1;
            res.ev[b] = 2;
            if (rng.uniform() < 0.5) {
              res.ev[b] = 1;
              var best = -1, bv = -1e300;
              for (j = 0; j < n; j++) if (j !== i && this.K[o + j] > 0 && this.ema[o + j] > bv) { bv = this.ema[o + j]; best = j; }
              if (best >= 0) {
                var bj = o + best;
                if (this.typ[bj] === 0) {
                  this.mstar[b] = this.mstar[bj]; this.kappa[b] = this.kappa[bj]; this.beta[b] = this.beta[bj]; this.lam[b] = this.lam[bj];
                } else {
                  this.mstar[b] = m[best] - this.kappa[b] * h;
                }
                this.mstar[b] += 0.25 * sig * rng.normal();
              }
            } else {
              this.mstar[b] += sig * rng.normal();
              this.beta[b] += 5 * sig * rng.normal();
              this.lam[b] += 3 * sig * rng.normal();
              this.kappa[b] += sig * rng.normal();
            }
            this.mstar[b] = Math.min(Math.max(this.mstar[b], -0.05), 0.4);
            this.kappa[b] = Math.min(Math.max(this.kappa[b], -0.05), 0.2);
            this.beta[b] = Math.min(Math.max(this.beta[b], 0), 1.2);
            this.lam[b] = Math.min(Math.max(this.lam[b], 0.02), 1);
          }
          this.asp[b] = (1 - ASP_W) * this.asp[b] + ASP_W * e[i];
        } else if (learn) {
          var rv0 = 0, c0 = 0;
          for (j = 0; j < n; j++) if (j !== i && this.K[o + j] > 0) { rv0 += this.mlast[o + j]; c0++; }
          var ridx0 = c0 > 0 ? nearest(grid, rv0 / c0) : NA >> 1, s0 = h * NA * NA + this.kprev[b] * NA + ridx0;
          var rv1 = 0, c1 = 0;
          for (j = 0; j < n; j++) if (j !== i && this.K[o + j] > 0) { rv1 += m[j]; c1++; }
          var ridx1 = c1 > 0 ? nearest(grid, rv1 / c1) : NA >> 1, s1 = hn * NA * NA + act[i] * NA + ridx1;
          var q1 = (b * NS + s1) * NA, bestq = this.Q[q1];
          for (k = 1; k < NA; k++) if (this.Q[q1 + k] > bestq) bestq = this.Q[q1 + k];
          var q0 = (b * NS + s0) * NA + act[i];
          this.Q[q0] += ALPHA * (e[i] + GAMMA * bestq - this.Q[q0]);
        }
        if (this.typ[b] === 1) this.kprev[b] = act[i];
      }
      // 6. selection
      if (select) {
        var tot = 0, wbar = 0, alive = 0;
        for (i = 0; i < n; i++) if (this.K[o + i] > 0) { tot += this.K[o + i]; wbar += this.K[o + i] * this.sel[o + i]; alive++; }
        if (alive > 0) {
          wbar /= tot;
          for (i = 0; i < n; i++) {
            b = o + i;
            if (this.K[b] > 0) {
              this.K[b] *= 1 + G_SIZE * (this.sel[b] - wbar) / Math.max(Math.abs(wbar), 1e-9);
              if (this.K[b] < K_EXIT) { this.K[b] = 0; this.vac[b] = VACANCY; }
            }
          }
        }
        for (i = 0; i < n; i++) {
          b = o + i;
          if (this.K[b] <= 0) { this.vac[b] -= 1; if (this.vac[b] <= 0) this.enter(r, i, Nt, Ft); }
        }
        tot = 0; alive = 0;
        for (i = 0; i < n; i++) if (this.K[o + i] > 0) { tot += this.K[o + i]; alive++; }
        for (i = 0; i < n; i++) if (this.K[o + i] > 0) this.K[o + i] *= alive / tot;
      }
      for (i = 0; i < n; i++) {
        b = o + i; this.mlast[b] = m[i]; res.K[b] = this.K[b]; res.typ[b] = this.K[b] > 0 ? this.typ[b] : -1;
      }
    }
    this.Flast = Ft; this.t += 1;
    return res;
  };

  Market.prototype.enter = function (r, i, Nt, Ft) {
    var n = this.n, o = r * n, b = o + i, best = -1, bv = -1e300, j;
    for (j = 0; j < n; j++) if (j !== i && this.K[o + j] > 0 && this.sel[o + j] > bv) { bv = this.sel[o + j]; best = j; }
    if (best < 0) {
      this.typ[b] = 0; this.mstar[b] = this.grid[NA >> 1]; this.kappa[b] = 0; this.beta[b] = 1; this.lam[b] = 0.2;
      this.asp[b] = 0; this.ema[b] = 0; this.sel[b] = 0;
    } else {
      var bj = o + best;
      this.typ[b] = this.typ[bj]; this.mstar[b] = this.mstar[bj]; this.kappa[b] = this.kappa[bj]; this.beta[b] = this.beta[bj];
      this.lam[b] = this.lam[bj]; this.asp[b] = this.asp[bj]; this.ema[b] = this.ema[bj]; this.sel[b] = this.sel[bj];
      this.kprev[b] = this.kprev[bj];
      this.Q.copyWithin(b * NS * NA, bj * NS * NA, (bj + 1) * NS * NA);
    }
    this.bid[b] = Nt - this.mstar[b] * Ft;
    this.K[b] = K_ENTRY;
  };

  /* A deep copy: same state and same random stream from here on. */
  Market.prototype.clone = function () {
    var c = Object.create(Market.prototype);
    for (var k in this) {
      if (!Object.prototype.hasOwnProperty.call(this, k)) continue;
      var v = this[k];
      c[k] = ArrayBuffer.isView(v) ? v.slice() : Array.isArray(v) ? v.slice() : v;
    }
    c.rng = new Rng(this.rng.s);
    return c;
  };

  /* Mean profit per alive buyer of one market-week, with the symmetric Nash and joint-monopsony profits
     at the same outside option (experiments.profit_parts); null with fewer than two buyers. */
  function profitParts(s, m, K, A, mu) {
    var pi = 0, n = 0;
    for (var i = 0; i < s.length; i++) if (K[i] > 0) { pi += s[i] * m[i]; n++; }
    if (n < 2) return null;
    return [pi / n, profitSym(n, A, mu, nashMargin(n, A, mu)), profitSym(n, A, mu, monopsonyMargin(n, A, mu))];
  }
  /* Collusion index of one market-week (qlearn.delta_week). */
  function deltaWeek(s, m, K, A, mu) {
    var p = profitParts(s, m, K, A, mu);
    return p ? (p[0] - p[1]) / (p[2] - p[1]) : NaN;
  }

  var api = { NA: NA, NS: NS, D0: D0, Rng: Rng, Market: Market, nashMargin: nashMargin, monopsonyMargin: monopsonyMargin,
    marginGrid: marginGrid, deltaWeek: deltaWeek, profitParts: profitParts, profitSym: profitSym, symShare: symShare };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else glob.EGP = api;
})(this);
