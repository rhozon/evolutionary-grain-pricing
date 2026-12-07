# Who sets the price paid to grain farmers?

Routine buyers (Nelson and Winter) and Q-learning buyers compete every week for the soybeans and corn of
farmers in the 19 regional markets of Paraná, Brazil. The world price arrives from the real CBOT futures
path, 2001-2025; each buyer sets the price it pays; farmers sell to the best offer or store the grain; and
selection grows the buyers who earn more and replaces those who fall behind. The model is calibrated by
simulated minimum distance on the observed farm-gate basis of 2001-2018 and checked on 2019-2025.

Case study page: <https://rhozon.github.io/portfolio/evolutionary-grain-pricing.html>

## What is in it

| Path | What |
|---|---|
| `egp/data.py` | CBOT futures to R$ per 60 kg bag, distance of each market to Paranaguá, the weekly panel |
| `egp/market.py` | Logit oligopsony: shares, profits, symmetric Nash and joint-monopsony margins |
| `egp/sim.py` | The weekly market: routine buyers, Q-learning buyers, satisficing search, selection, entry and exit (Numba) |
| `egp/moments.py` | Target moments of the relative basis and their moving-block bootstrap |
| `egp/calibrate.py` | Simulated minimum distance over (c0, phi, mu, dh, rho_z, sigz), N on {2, 3, 4, 6} |
| `egp/qlearn.py` | The Calvano et al. (2020) check and the pretraining of learners in the calibrated market |
| `egp/experiments.py` | E1 share of learners, E2 punishment, E3 selection, E4 real episodes, E5 storage and freight |
| `egp/export.py` | `site/data.json` for the browser app |
| `site/core.js` | The same market in JavaScript, draw for draw (mulberry32), checked against Python in the tests |
| `site/sim.js`, `site/sim.css` | The app on the case page |

## Run it

Python 3.11 or later and Node 18 or later.

```bash
pip install -e ".[dev,fetch]"
# 1. the SIMA weekly panel, from public data, with github.com/rhozon/grain-basis-forecasting:
#    python -I tools/fetch_data.py ~/data/grain-basis && python -m gbx.cli data --data ~/data/grain-basis
# 2. CBOT futures (Yahoo Finance) and the weekly panel of this project, in ~/data/evo-grain (or $EGP_DATA)
python -m egp.cli data ~/data/grain-basis/work/panel.parquet
# 3. observed moments, calibration for each N, the Calvano check, the experiments, the app data
python -m egp.cli observed soy && python -m egp.cli observed corn
for n in 2 3 4 6; do python -m egp.cli fit soy $n; python -m egp.cli fit corn $n; done
python -m egp.cli calvano
python -m egp.cli experiments soy && python -m egp.cli experiments corn
python -m egp.export
pytest -v
```

Calibration takes about 25 minutes per grain and N on one core; the experiments about an hour per grain.

## Data

SEAB/DERAL, Sistema de Informação de Mercado Agrícola (SIMA), weekly means of daily quotes by regional market
(Fonte: SEAB/DERAL); Banco Central do Brasil, SGS, PTAX (ODbL); CBOT soybean and corn nearby futures from
Yahoo Finance, used to build weekly series in R$ per bag, of which only the derived weekly series is published
here; coordinates of the market seats from OpenStreetMap (Nominatim), © OpenStreetMap contributors, ODbL.

## License

MIT for the code. The data keep the terms of their sources.
