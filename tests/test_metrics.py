import numpy as np
import pandas as pd
import pytest

from sreit.transform import metrics as m


def _prices(dates, closes, ticker="AAA"):
    return pd.DataFrame({"ticker": ticker, "date": dates, "close": closes})


def test_ttm_distributions_window_is_365_days_inclusive_of_today():
    prices = _prices(["2024-06-30", "2024-12-31", "2025-06-30", "2025-07-01"], [1.0] * 4)
    dists = pd.DataFrame({"ticker": "AAA", "ex_date": ["2024-07-01", "2025-01-15", "2025-06-30"],
                          "amount": [0.03, 0.04, 0.05]})
    got = m.ttm_distributions(prices, dists).round(6).tolist()
    # 30 Jun 2025 window is (30 Jun 2024, 30 Jun 2025]: all three
    # 1 Jul 2025 window is (1 Jul 2024, 1 Jul 2025]: the 1 Jul 2024 ex-date drops out
    assert got == [0.0, 0.03, 0.12, 0.09]


def test_ttm_distributions_keeps_tickers_separate():
    prices = pd.concat([_prices(["2025-01-10"], [1.0], "AAA"), _prices(["2025-01-10"], [2.0], "BBB")],
                       ignore_index=True)
    dists = pd.DataFrame({"ticker": ["AAA", "BBB"], "ex_date": ["2025-01-02", "2025-01-03"], "amount": [0.1, 0.2]})
    assert m.ttm_distributions(prices, dists).tolist() == [0.1, 0.2]


def test_ttm_yield_and_spread():
    y = m.ttm_yield_pct(pd.Series([0.12, 0.0]), pd.Series([2.0, 0.0]))
    assert y.iloc[0] == pytest.approx(6.0)
    assert np.isnan(y.iloc[1])  # zero price gives no yield, not infinity
    assert m.spread_bps(pd.Series([6.0]), pd.Series([2.75])).iloc[0] == pytest.approx(325.0)


def test_attach_nav_uses_only_published_nav():
    prices = _prices(["2025-07-15", "2025-08-01", "2025-08-05"], [2.0, 2.0, 2.0])
    nav = pd.DataFrame({"ticker": "AAA", "period_end": ["2024-12-31", "2025-06-30"],
                        "nav_per_unit": [1.60, 2.00], "available_from": ["2025-01-28", "2025-08-01"]})
    out = m.attach_nav(prices, nav)
    # Before 1 Aug the June NAV isn't public yet, so the December NAV applies.
    assert out["nav_per_unit"].tolist() == [1.60, 2.00, 2.00]
    assert out["nav_period_end"].tolist() == ["2024-12-31", "2025-06-30", "2025-06-30"]
    assert out["nav_age_days"].tolist() == [196, 32, 36]


def test_p_nav():
    assert m.p_nav(pd.Series([1.8]), pd.Series([2.0])).iloc[0] == pytest.approx(0.9)
    assert np.isnan(m.p_nav(pd.Series([1.8]), pd.Series([np.nan])).iloc[0])


def test_build_metrics_end_to_end():
    prices = _prices(["2025-03-03", "2025-03-04"], [1.00, 1.25])
    dists = pd.DataFrame({"ticker": "AAA", "ex_date": ["2024-08-01", "2025-02-01"], "amount": [0.03, 0.03]})
    sgs = pd.DataFrame({"date": ["2025-02-01", "2025-03-04"], "yield_pct": [2.5, 3.0]})
    nav = pd.DataFrame({"ticker": "AAA", "period_end": ["2024-12-31"], "nav_per_unit": [1.25],
                        "available_from": ["2025-02-10"]})
    out = m.build_metrics(prices, dists, sgs, nav)
    assert out["ttm_yield_pct"].round(4).tolist() == [6.0, 4.8]
    assert out["sgs10y_pct"].tolist() == [2.5, 3.0]          # as-of join picks the latest yield
    assert out["spread_bps"].round(4).tolist() == [350.0, 180.0]
    assert out["p_nav"].round(4).tolist() == [0.8, 1.0]


def test_build_metrics_respects_start():
    prices = _prices(["2020-12-31", "2021-01-04"], [1.0, 1.0])
    out = m.build_metrics(prices, pd.DataFrame(columns=["ticker", "ex_date", "amount"]),
                          pd.DataFrame(columns=["date", "yield_pct"]),
                          pd.DataFrame(columns=["ticker", "period_end", "nav_per_unit", "available_from"]),
                          start="2021-01-01")
    assert out["date"].tolist() == ["2021-01-04"]
