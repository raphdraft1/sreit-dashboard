"""S-REIT dashboard: sector comparison (home page)."""
import plotly.express as px
import streamlit as st

from data import SECTOR_COLOURS, freshness_caption, latest_metrics, metrics

st.set_page_config(page_title="S-REIT Dashboard", page_icon=":office:", layout="wide")
st.title("Singapore REITs: yield, spread and P/NAV")
st.write("18 SGX-listed REITs across seven sectors, refreshed every weekday after the market closes. "
         "Which REITs pay the most for the risk, and do some always trade at a premium to their NAV?")
freshness_caption()

latest = latest_metrics()
as_of = latest["date"].max()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Prices as of", as_of.strftime("%d %b %Y"))
c2.metric("10-year SGS yield", f"{latest['sgs10y_pct'].median():.2f}%")
c3.metric("Median TTM yield", f"{latest['ttm_yield_pct'].median():.2f}%")
c4.metric("Median P/NAV", f"{latest['p_nav'].median():.2f}x")

st.subheader("By sector")
sector = (latest.groupby("sector")
          .agg(REITs=("ticker", "count"), yield_pct=("ttm_yield_pct", "median"),
               spread_bps=("spread_bps", "median"), p_nav=("p_nav", "median"))
          .reindex(list(SECTOR_COLOURS)).dropna(how="all").reset_index())
st.dataframe(
    sector, hide_index=True, width="stretch",
    column_config={"sector": "Sector", "yield_pct": st.column_config.NumberColumn("Median TTM yield", format="%.2f%%"),
                   "spread_bps": st.column_config.NumberColumn("Median spread over SGS", format="%.0f bps"),
                   "p_nav": st.column_config.NumberColumn("Median P/NAV", format="%.2fx")})

st.subheader("Yield spread over the 10-year SGS")
bars = latest.sort_values("spread_bps", ascending=True)
fig = px.bar(bars, x="spread_bps", y="ticker", color="sector", orientation="h",
             color_discrete_map=SECTOR_COLOURS, category_orders={"sector": list(SECTOR_COLOURS)},
             hover_data={"name": True, "ttm_yield_pct": ":.2f", "p_nav": ":.2f", "spread_bps": ":.0f"},
             labels={"spread_bps": "Spread (bps)", "ticker": "", "sector": "Sector",
                     "ttm_yield_pct": "TTM yield %", "p_nav": "P/NAV"})
fig.update_layout(height=560, bargap=0.25, legend_title_text="", margin={"l": 10, "r": 10, "t": 10, "b": 10})
fig.update_traces(marker_line_width=0)
fig.update_layout(xaxis_automargin=True, yaxis_automargin=True)
st.plotly_chart(fig, width="stretch")

st.subheader("Sector spread over time")
hist = metrics()
weekly = (hist.set_index("date").groupby("sector")["spread_bps"].resample("W-FRI").median()
          .reset_index().dropna())
fig2 = px.line(weekly, x="date", y="spread_bps", color="sector", color_discrete_map=SECTOR_COLOURS,
               category_orders={"sector": list(SECTOR_COLOURS)},
               labels={"spread_bps": "Median spread (bps)", "date": "", "sector": ""})
fig2.update_traces(line_width=2)
fig2.update_layout(height=420, hovermode="x unified", margin={"l": 10, "r": 10, "t": 10, "b": 10})
fig2.update_layout(xaxis_automargin=True, yaxis_automargin=True)
st.plotly_chart(fig2, width="stretch")

st.subheader("All REITs")
table = latest[["ticker", "name", "sector", "close", "ttm_yield_pct", "spread_bps", "p_nav", "nav_period_end"]]
st.dataframe(
    table.sort_values(["sector", "ticker"]), hide_index=True, width="stretch",
    column_config={"ticker": "Code", "name": "REIT", "sector": "Sector",
                   "close": st.column_config.NumberColumn("Close (S$)", format="%.3f"),
                   "ttm_yield_pct": st.column_config.NumberColumn("TTM yield", format="%.2f%%"),
                   "spread_bps": st.column_config.NumberColumn("Spread", format="%.0f bps"),
                   "p_nav": st.column_config.NumberColumn("P/NAV", format="%.2fx"),
                   "nav_period_end": "NAV as at"})
