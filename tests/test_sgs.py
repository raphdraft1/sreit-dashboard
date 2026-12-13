from datetime import date
from pathlib import Path

from sreit.ingest.sgs import _FORM, mas_form, parse_mas_table

FIXTURE = Path(__file__).parent / "fixtures" / "mas_10y_sample.html"


def test_parse_real_mas_table_carries_year_and_month_forward():
    df = parse_mas_table(FIXTURE.read_text())
    assert df.iloc[0].tolist() == ["2026-10-01", 2.49]
    assert df.iloc[1].tolist() == ["2026-10-02", 2.45]
    assert df["date"].is_monotonic_increasing and df["date"].is_unique
    assert df["yield_pct"].between(0, 10).all()


def test_mas_form_asks_for_daily_ten_year_yield():
    form = mas_form(date(2021, 1, 1), date(2026, 12, 13), {"__VIEWSTATE": "x"})
    assert form["__VIEWSTATE"] == "x"
    assert form[_FORM + "FrequencyDropDownList"] == "D"
    assert form[_FORM + "TenYearBondYieldCheckBox"] == "on"
    assert (form[_FORM + "StartYearDropDownList"], form[_FORM + "EndMonthDropDownList"]) == ("2021", "12")
