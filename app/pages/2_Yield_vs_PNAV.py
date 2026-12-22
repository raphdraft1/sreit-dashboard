"""Yield vs P/NAV scatter and the 'safety premium' view."""
import plotly.express as px
import streamlit as st

from data import SECTOR_COLOURS, SECTOR_SYMBOLS, freshness_caption, metrics

st.set_page_config(page_title="Yield vs P/NAV", page_icon=":office:", layout="wide")
st.title("Yield vs P/NAV")
st.write("Top-left REITs pay less and trade richer to NAV: investors are paying up for them. "
         "Bottom-right REITs pay more and trade cheaper.")
freshness_caption()

df = metrics()
dates = sorted(df["date"].dt.date.unique())
when = st.select_slider("Date", options=dates, value=dates[-1], format_func=lambda d: d.strftime("%d %b %Y"))
snap = df[df["date"].dt.date == when].dropna(subset=["p_nav", "ttm_yield_pct"])

common = {"color": "sector", "symbol": "sector", "color_discrete_map": SECTOR_COLOURS, "symbol_map": SECTOR_SYMBOLS,
              "category_orders": {"sector": list(SECTOR_COLOURS)}, "text": "ticker"}
fig = px.scatter(snap, x="p_nav", y="ttm_yield_pct", hover_name="name",
                 hover_data={"spread_bps": ":.0f", "p_nav": ":.2f", "ttm_yield_pct": ":.2f", "ticker": False},
                 labels={"p_nav": "P/NAV (x)", "ttm_yield_pct": "TTM yield (%)", "spread_bps": "Spread (bps)",
                         "sector": ""}, **common)
fig.update_traces(marker={"size": 12, "line": {"width": 2, "color": "white"}}, textposition="top center")
fig.add_vline(x=1, line_dash="dot", line_color="#888")
fig.update_layout(height=560, margin={"l": 10, "r": 10, "t": 10, "b": 10})
fig.update_layout(xaxis_automargin=True, yaxis_automargin=True)
st.plotly_chart(fig, width="stretch")

st.subheader("Is the premium persistent?")
st.write("Each REIT's average P/NAV and average yield over the whole history since 2021. "
         "A REIT that sits above 1.0x here has traded at a premium on average, not just today.")
avg = (df.dropna(subset=["p_nav"]).groupby(["ticker", "name", "sector"])
       .agg(avg_p_nav=("p_nav", "mean"), avg_yield=("ttm_yield_pct", "mean"),
            share_above_nav=("p_nav", lambda s: (s > 1).mean() * 100)).reset_index())
fig2 = px.scatter(avg, x="avg_p_nav", y="avg_yield", hover_name="name",
                  hover_data={"share_above_nav": ":.0f", "ticker": False},
                  labels={"avg_p_nav": "Average P/NAV since 2021 (x)", "avg_yield": "Average TTM yield (%)",
                          "share_above_nav": "% of days above NAV", "sector": ""}, **common)
fig2.update_traces(marker={"size": 12, "line": {"width": 2, "color": "white"}}, textposition="top center")
fig2.add_vline(x=1, line_dash="dot", line_color="#888")
fig2.update_layout(height=520, margin={"l": 10, "r": 10, "t": 10, "b": 10})
fig2.update_layout(xaxis_automargin=True, yaxis_automargin=True)
st.plotly_chart(fig2, width="stretch")
st.dataframe(avg.sort_values("avg_p_nav", ascending=False), hide_index=True, width="stretch",
             column_config={"avg_p_nav": st.column_config.NumberColumn("Avg P/NAV", format="%.2fx"),
                            "avg_yield": st.column_config.NumberColumn("Avg yield", format="%.2f%%"),
                            "share_above_nav": st.column_config.NumberColumn("Days above NAV", format="%.0f%%")})
