from datetime import date

import pandas as pd

from sreit import quality as q


def test_outlier_flags_big_move_but_not_unit_action_day():
    prices = pd.DataFrame({"ticker": "X", "date": ["2025-04-28", "2025-04-29", "2025-04-30", "2025-05-02"],
                           "close": [1.0, 1.02, 10.2, 5.0]})
    actions = pd.DataFrame({"ticker": ["X"], "effective_date": ["2025-04-30"], "nav_multiplier": [10]})
    issues = q.check_price_outliers(prices, actions)
    assert [i["date"] for i in issues] == ["2025-05-02"]


def test_outlier_lookback_skips_old_events():
    days = ["2020-03-18", "2020-03-19", "2026-12-09", "2026-12-10", "2026-12-11"]
    prices = pd.DataFrame({"ticker": "X", "date": days,
                           "close": [1.0, 0.7, 0.70, 0.71, 0.71]})
    assert q.check_price_outliers(prices) == []
    assert len(q.check_price_outliers(prices, lookback_days=None)) == 1


def test_stale_nav_and_missing_nav():
    nav = pd.DataFrame({"ticker": ["A", "B"], "period_end": ["2026-06-30", "2025-12-31"], "nav_per_unit": [1, 1]})
    issues = q.check_stale_nav(nav, date(2026, 12, 13), ["A", "B", "C"])
    flagged = {(i["ticker"], i["severity"]) for i in issues}
    assert flagged == {("B", "warning"), ("C", "error")}


def test_missing_days_against_market_calendar():
    rows = []
    for d in ["2026-12-07", "2026-12-08", "2026-12-09"]:
        rows += [("A", d, 1.0), ("B", d, 1.0)]
    rows.remove(("B", "2026-12-08", 1.0))
    prices = pd.DataFrame(rows, columns=["ticker", "date", "close"])
    issues = q.check_missing_days(prices)
    assert len(issues) == 1 and issues[0]["ticker"] == "B"


def test_sgs_checks():
    sgs = pd.DataFrame({"date": ["2026-11-01"], "yield_pct": [2.4], "source": ["mas_daily"]})
    assert q.check_sgs(sgs, date(2026, 11, 5)) == []
    assert q.check_sgs(sgs, date(2026, 12, 13))[0]["severity"] == "warning"
    assert q.check_sgs(sgs.iloc[0:0], date(2026, 12, 13))[0]["severity"] == "error"


def test_run_all_returns_frame_with_expected_columns():
    empty = pd.DataFrame(columns=["ticker", "date", "close"])
    out = q.run_all(empty, pd.DataFrame(columns=["ticker", "period_end", "nav_per_unit"]),
                    pd.DataFrame(columns=["date", "yield_pct", "source"]), pd.DataFrame(), None,
                    date(2026, 12, 13), ["A"])
    assert list(out.columns) == ["check_name", "ticker", "date", "severity", "message"]
    assert set(out["check_name"]) == {"stale_price", "stale_nav", "sgs_yield"}
