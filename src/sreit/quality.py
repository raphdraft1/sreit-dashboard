"""Data quality checks. Each returns a list of issue dicts; none of them raise."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from . import config


def _issue(check: str, severity: str, message: str, ticker: str | None = None, day: str | None = None) -> dict:
    return {"check_name": check, "severity": severity, "message": message, "ticker": ticker, "date": day}


def market_days(prices: pd.DataFrame, min_share: float = 0.5) -> pd.Index:
    """Treat a date as a trading day if at least half the universe has a close on it."""
    if prices.empty:
        return pd.Index([])
    counts = prices.groupby("date")["ticker"].nunique()
    return counts[counts >= min_share * prices["ticker"].nunique()].index


def check_missing_days(prices: pd.DataFrame, lookback_days: int = 30) -> list[dict]:
    issues = []
    days = market_days(prices)
    if len(days) == 0:
        return issues
    cutoff = (pd.Timestamp(days.max()) - pd.Timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    recent = days[days >= cutoff]
    for ticker, g in prices.groupby("ticker"):
        missing = sorted(set(recent) - set(g["date"]))
        if missing:
            issues.append(_issue("missing_days", "warning",
                                 f"{len(missing)} trading day(s) with no close in the last {lookback_days} days",
                                 ticker, missing[-1]))
    return issues


def check_price_outliers(prices: pd.DataFrame, actions: pd.DataFrame | None = None,
                         threshold: float = config.OUTLIER_DAILY_MOVE, lookback_days: int | None = 30) -> list[dict]:
    """Flag one-day moves above the threshold. By default only recent days are reported, so known
    historical events (the March 2020 crash, First REIT's 2021 rights issue) don't repeat every run."""
    issues = []
    cutoff = ""
    if lookback_days is not None and not prices.empty:
        cutoff = (pd.Timestamp(prices["date"].max()) - pd.Timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    action_days = set()
    if actions is not None and not actions.empty:
        action_days = {(r.ticker, r.effective_date) for r in actions.itertuples(index=False)}
    for ticker, g in prices.sort_values("date").groupby("ticker"):
        ret = g["close"].pct_change()
        for day, r in zip(g["date"], ret, strict=True):
            if day >= cutoff and pd.notna(r) and abs(r) > threshold and (ticker, day) not in action_days:
                issues.append(_issue("price_outlier", "warning", f"close moved {r:+.0%} in one day", ticker, day))
    return issues


def check_stale_prices(prices: pd.DataFrame, today: date, tickers: list[str],
                       max_days: int = config.STALE_PRICE_DAYS) -> list[dict]:
    issues = []
    last = prices.groupby("ticker")["date"].max() if not prices.empty else pd.Series(dtype=str)
    for t in tickers:
        if t not in last.index:
            issues.append(_issue("stale_price", "error", "no prices at all", t))
            continue
        age = (pd.Timestamp(today) - pd.Timestamp(last[t])).days
        if age > max_days:
            issues.append(_issue("stale_price", "warning", f"last close is {age} days old", t, last[t]))
    return issues


def check_stale_nav(nav: pd.DataFrame, today: date, tickers: list[str],
                    max_days: int = config.STALE_NAV_DAYS) -> list[dict]:
    issues = []
    last = nav.groupby("ticker")["period_end"].max() if not nav.empty else pd.Series(dtype=str)
    for t in tickers:
        if t not in last.index:
            issues.append(_issue("stale_nav", "error", "no NAV reports", t))
            continue
        age = (pd.Timestamp(today) - pd.Timestamp(last[t])).days
        if age > max_days:
            issues.append(_issue("stale_nav", "warning",
                                 f"latest NAV is for period ending {last[t]} ({age} days ago); add the new report",
                                 t, last[t]))
    return issues


def check_nav_jumps(nav: pd.DataFrame, threshold: float = config.NAV_JUMP) -> list[dict]:
    """Large moves between consecutive restated NAVs usually mean a typo or a missed unit action."""
    issues = []
    for ticker, g in nav.sort_values("period_end").groupby("ticker"):
        chg = g["nav_per_unit"].pct_change()
        for day, c in zip(g["period_end"], chg, strict=True):
            if pd.notna(c) and abs(c) > threshold:
                issues.append(_issue("nav_jump", "warning", f"NAV per unit changed {c:+.0%} from the previous report",
                                     ticker, day))
    return issues


def check_sgs(sgs: pd.DataFrame, today: date, max_days: int = config.STALE_SGS_DAYS) -> list[dict]:
    if sgs.empty:
        return [_issue("sgs_yield", "error", "no 10-year SGS yields stored")]
    issues = []
    last = sgs.sort_values("date").iloc[-1]
    age = (pd.Timestamp(today) - pd.Timestamp(last["date"])).days
    if age > max_days:
        issues.append(_issue("sgs_yield", "warning", f"latest 10-year SGS yield is {age} days old ({last['source']})",
                             None, last["date"]))
    bad = sgs[(sgs["yield_pct"] <= 0) | (sgs["yield_pct"] > 15)]
    for r in bad.itertuples(index=False):
        issues.append(_issue("sgs_yield", "warning", f"implausible yield {r.yield_pct}%", None, r.date))
    return issues


def check_metric_ranges(metrics: pd.DataFrame) -> list[dict]:
    """Flag latest values that are outside what any S-REIT has plausibly shown."""
    if metrics.empty:
        return []
    latest = metrics.sort_values("date").groupby("ticker").tail(1)
    issues = []
    for r in latest.itertuples(index=False):
        if pd.notna(r.ttm_yield_pct) and not (0 < r.ttm_yield_pct < 25):
            issues.append(_issue("metric_range", "warning", f"TTM yield {r.ttm_yield_pct:.1f}% looks wrong",
                                 r.ticker, r.date))
        if pd.notna(r.p_nav) and not (0.1 < r.p_nav < 3):
            issues.append(_issue("metric_range", "warning", f"P/NAV {r.p_nav:.2f} looks wrong", r.ticker, r.date))
    return issues


def run_all(prices, nav, sgs, metrics, actions, today: date, tickers: list[str]) -> pd.DataFrame:
    issues = (check_missing_days(prices) + check_price_outliers(prices, actions)
              + check_stale_prices(prices, today, tickers) + check_stale_nav(nav, today, tickers)
              + check_nav_jumps(nav) + check_sgs(sgs, today) + check_metric_ranges(metrics))
    cols = ["check_name", "ticker", "date", "severity", "message"]
    return pd.DataFrame(issues, columns=cols).replace({np.nan: None})
