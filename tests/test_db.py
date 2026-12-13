import numpy as np
import pandas as pd

from sreit import db


def test_upsert_stores_numpy_ints_as_integers():
    conn = db.connect(":memory:")
    db.init_db(conn)
    conn.execute("insert into reits (ticker, yahoo_symbol, name, sector) values ('X', 'X.SI', 'Test', 'Retail')")
    df = pd.DataFrame({"ticker": ["X"], "date": ["2026-12-11"], "close": [1.0],
                       "nav_age_days": pd.array([164], dtype="Int64"), "p_nav": [np.float64(0.9)]})
    db.upsert(conn, "metrics_daily", df)
    age, kind = conn.execute("select nav_age_days, typeof(nav_age_days) from metrics_daily").fetchone()
    assert (age, kind) == (164, "integer")
