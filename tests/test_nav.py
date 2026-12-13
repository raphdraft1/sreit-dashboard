import pandas as pd
import pytest

from sreit.ingest.nav import load_nav_csv, restate_nav


def test_consolidation_restates_only_earlier_periods():
    nav = pd.DataFrame({"ticker": ["X", "X", "Y"], "period_end": ["2025-03-31", "2025-06-30", "2025-03-31"],
                        "nav_per_unit": [0.27, 2.66, 1.0], "announced_date": ["2025-04-25", None, None],
                        "source_url": "", "notes": ""})
    actions = pd.DataFrame({"ticker": ["X"], "effective_date": ["2025-04-30"], "nav_multiplier": [10]})
    out = restate_nav(nav, actions)
    assert out["nav_per_unit"].tolist() == pytest.approx([2.7, 2.66, 1.0])
    assert out["nav_reported"].tolist() == pytest.approx([0.27, 2.66, 1.0])
    # Unknown announcement date falls back to period end + 60 days
    assert out["available_from"].tolist() == ["2025-04-25", "2025-08-29", "2025-05-30"]


def test_reference_nav_file_is_well_formed():
    df = load_nav_csv()
    assert not df.duplicated(["ticker", "period_end"]).any()
    assert (df["nav_per_unit"] > 0).all()
    assert pd.to_datetime(df["period_end"]).notna().all()
    assert (df["currency"] == "SGD").all()
    universe = pd.read_csv("config/reits.csv", dtype=str)["ticker"]
    assert set(universe) <= set(df["ticker"]), "every REIT in the universe needs NAV history"
