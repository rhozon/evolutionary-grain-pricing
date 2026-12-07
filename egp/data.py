"""Data layer: CBOT futures to R$ per bag, distance of each local market to the port, and the weekly panel.

Price paid to farmers: SEAB/DERAL SIMA weekly means by regional market (built in the grain-basis
case and read here). CBOT nearby futures (Yahoo Finance continuous contracts ZS=F, ZC=F) are averaged
over the same Monday-based week, so the two series share the averaging (Working 1960).
Distances: great-circle km from the municipality seat to Paranaguá times a road factor of 1.25;
coordinates from OpenStreetMap (Nominatim), (c) OpenStreetMap contributors, ODbL.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BU_PER_BAG = {"soy": 60 / 27.2155, "corn": 60 / 25.4012}  # 60 kg bag; soy bushel 60 lb, corn 56 lb
TICKER = {"soy": "ZS=F", "corn": "ZC=F"}
PORT = "Paranaguá"
ROAD_FACTOR = 1.25


def to_brl_bag(cents_per_bu: float, ptax: float, product: str) -> float:
    return cents_per_bu / 100.0 * BU_PER_BAG[product] * ptax


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def road_km(a, b) -> float:
    return ROAD_FACTOR * haversine(a, b)


def weekly_mean(s: pd.Series) -> pd.Series:
    """Mean over Monday-based weeks, indexed by the Monday."""
    s = s.dropna()
    wk = s.index.to_period("W-SUN").start_time
    return s.groupby(wk).mean()


def km_to_port(coords: dict[str, list[float]]) -> dict[str, float]:
    port = tuple(coords[PORT])
    return {k: road_km(tuple(v), port) for k, v in coords.items() if k != PORT}


def fetch_cbot(raw: Path, start: str = "2000-01-01", end: str = "2026-01-01") -> None:
    import yfinance as yf

    raw.mkdir(parents=True, exist_ok=True)
    for prod, t in TICKER.items():
        d = yf.download(t, start=start, end=end, progress=False, auto_adjust=False)
        d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]
        d.to_parquet(raw / f"{t[:2]}.parquet")


def build(data_dir: Path, sima_panel: Path) -> pd.DataFrame:
    """Weekly panel: week, region, product, price, ptax, F (CBOT in R$/bag), km, basis = price - F."""
    data_dir = Path(data_dir)
    panel = pd.read_parquet(sima_panel)[["week", "region", "product", "price", "ptax"]]
    panel["week"] = pd.to_datetime(panel["week"]).astype("datetime64[ns]")
    coords = json.loads((ROOT / "data" / "coords.json").read_text(encoding="utf-8"))
    km = km_to_port(coords)
    parts = []
    for prod, t in TICKER.items():
        fut = pd.read_parquet(data_dir / "raw" / f"{t[:2]}.parquet")["Close"]
        fut.index = pd.to_datetime(fut.index)
        w = weekly_mean(fut).rename("cbot").reset_index().rename(columns={"index": "week"})
        w.columns = ["week", "cbot"]
        w["week"] = w["week"].astype("datetime64[ns]")
        p = panel[panel["product"] == prod].merge(w, on="week", how="inner")
        p["F"] = p["cbot"] / 100.0 * BU_PER_BAG[prod] * p["ptax"]
        parts.append(p)
    out = pd.concat(parts, ignore_index=True)
    out["km"] = out["region"].map(km)
    out["basis"] = out["price"] - out["F"]
    out = out.dropna(subset=["price", "F", "km"]).sort_values(["product", "region", "week"]).reset_index(drop=True)
    (data_dir / "work").mkdir(parents=True, exist_ok=True)
    out.to_parquet(data_dir / "work" / "weekly.parquet")
    return out
