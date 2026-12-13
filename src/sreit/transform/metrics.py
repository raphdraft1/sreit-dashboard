"""Pure metric calculations. No I/O here, so every function is unit-tested."""
from __future__ import annotations

import numpy as np
import pandas as pd

TTM_WINDOW_DAYS = 365


def ttm_distributions(prices: pd.DataFrame, dists: pd.DataFrame, window_days: int = TTM_WINDOW_DAYS) -> pd.Series:
    """Sum of distributions with ex-date in (date - window, date] for each price row.

    prices: columns ticker, date. dists: columns ticker, ex_date, amount.
    Returns a Series aligned to prices.index.
    """
    out = pd.Series(0.0, index=prices.index)
    if dists.empty:
        return out
    for ticker, p in prices.groupby("ticker"):
        d = dists[dists["ticker"] == ticker]
        if d.empty:
            continue
        ex = pd.to_datetime(d["ex_date"]).to_numpy()
        amt = d["amount"].to_numpy(dtype=float)
        order = np.argsort(ex)
        ex, cum = ex[order], np.concatenate([[0.0], np.cumsum(amt[order])])
        dates = pd.to_datetime(p["date"]).to_numpy()
        hi = np.searchsorted(ex, dates, side="right")
        lo = np.searchsorted(ex, dates - np.timedelta64(window_days, "D"), side="right")
        out.loc[p.index] = cum[hi] - cum[lo]
    return out


def ttm_yield_pct(ttm_distribution: pd.Series, close: pd.Series) -> pd.Series:
    """Trailing 12-month distribution yield in percent."""
    with np.errstate(divide="ignore", invalid="ignore"):
        y = ttm_distribution / close * 100.0
    return y.where(close > 0)


def spread_bps(yield_pct: pd.Series, sgs_pct: pd.Series) -> pd.Series:
    """Yield spread over the 10-year SGS, in basis points."""
    return (yield_pct - sgs_pct) * 100.0


def attach_asof(prices: pd.DataFrame, series: pd.DataFrame, date_col: str, value_cols: list[str],
                by: str | None = None) -> pd.DataFrame:
    """Backward as-of join: each price row gets the latest series row dated on or before it."""
    left = prices.assign(_d=pd.to_datetime(prices["date"])).sort_values("_d")
    right = series.assign(_d=pd.to_datetime(series[date_col])).sort_values("_d")
    keep = ["_d", *value_cols] + ([by] if by else [])
    merged = pd.merge_asof(left, right[keep], on="_d", by=by, direction="backward")
    return merged.drop(columns="_d").reset_index(drop=True)


def attach_nav(prices: pd.DataFrame, nav: pd.DataFrame) -> pd.DataFrame:
    """Join the NAV the market could see on each date (no look-ahead).

    nav: columns ticker, period_end, nav_per_unit, available_from.
    """
    nav = nav.rename(columns={"period_end": "nav_period_end"})
    # If two reports become public the same day, keep the later period.
    nav = nav.sort_values(["ticker", "available_from", "nav_period_end"]).drop_duplicates(
        ["ticker", "available_from"], keep="last")
    out = attach_asof(prices, nav, "available_from", ["nav_per_unit", "nav_period_end"], by="ticker")
    age = pd.to_datetime(out["date"]) - pd.to_datetime(out["nav_period_end"])
    out["nav_age_days"] = age.dt.days
    return out


def p_nav(close: pd.Series, nav: pd.Series) -> pd.Series:
    with np.errstate(divide="ignore", invalid="ignore"):
        return (close / nav).where(nav > 0)


def build_metrics(prices: pd.DataFrame, dists: pd.DataFrame, sgs: pd.DataFrame, nav: pd.DataFrame,
                  start: str | None = None) -> pd.DataFrame:
    """Combine raw tables into one row per REIT per trading day."""
    p = prices[["ticker", "date", "close"]].reset_index(drop=True)
    p["ttm_distribution"] = ttm_distributions(p, dists)
    p["ttm_yield_pct"] = ttm_yield_pct(p["ttm_distribution"], p["close"])

    if not sgs.empty:
        p = attach_asof(p, sgs.rename(columns={"yield_pct": "sgs10y_pct"}), "date", ["sgs10y_pct"])
    else:
        p["sgs10y_pct"] = np.nan
    p["spread_bps"] = spread_bps(p["ttm_yield_pct"], p["sgs10y_pct"])

    if not nav.empty:
        p = attach_nav(p, nav[["ticker", "period_end", "nav_per_unit", "available_from"]])
    else:
        p[["nav_per_unit", "nav_period_end", "nav_age_days"]] = np.nan
    p["p_nav"] = p_nav(p["close"], p["nav_per_unit"])

    if start:
        p = p[pd.to_datetime(p["date"]) >= pd.Timestamp(start)]
    cols = ["ticker", "date", "close", "ttm_distribution", "ttm_yield_pct", "sgs10y_pct", "spread_bps",
            "nav_per_unit", "nav_period_end", "nav_age_days", "p_nav"]
    out = p[cols].copy()
    for c in ["ttm_distribution", "ttm_yield_pct", "sgs10y_pct", "spread_bps", "p_nav"]:
        out[c] = out[c].astype(float).round(6)
    out["nav_age_days"] = out["nav_age_days"].astype("Int64")
    return out.sort_values(["ticker", "date"]).reset_index(drop=True)
