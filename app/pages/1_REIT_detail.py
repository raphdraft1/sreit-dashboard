"""Single-REIT history."""
import plotly.graph_objects as go
import streamlit as st

from data import freshness_caption, metrics, nav_reports, reits

st.set_page_config(page_title="REIT detail", page_icon=":office:", layout="wide")
st.title("REIT detail")

options = reits()
labels = {r.ticker: f"{r.name} ({r.ticker})" for r in options.itertuples()}
ticker = st.selectbox("REIT", list(labels), format_func=labels.get)
info = options.set_index("ticker").loc[ticker]
st.caption(f"Sector: {info['sector']}" + (f". {info['notes']}" if info["notes"] else ""))
freshness_caption()

df = metrics()
df = df[df["ticker"] == ticker].sort_values("date")
last = df.iloc[-1]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Close", f"S${last['close']:.3f}")
c2.metric("TTM yield", f"{last['ttm_yield_pct']:.2f}%")
c3.metric("Spread over SGS", f"{last['spread_bps']:.0f} bps")
c4.metric("P/NAV", f"{last['p_nav']:.2f}x", help=f"NAV S${last['nav_per_unit']:.3f} as at {last['nav_period_end']}")


def line(y, name, colour, fmt):
    return go.Scatter(x=df["date"], y=df[y], name=name, mode="lines", line={"width": 2, "color": colour},
                      hovertemplate=f"%{{x|%d %b %Y}}<br>{name}: %{{y:{fmt}}}<extra></extra>")


def show(fig, title, yaxis):
    fig.update_layout(title=title, height=330, hovermode="x unified", yaxis_title=yaxis,
                      margin={"l": 10, "r": 10, "t": 40, "b": 10}, legend={"orientation": "h", "y": 1.12})
    fig.update_layout(xaxis_automargin=True, yaxis_automargin=True)
    st.plotly_chart(fig, width="stretch")


left, right = st.columns(2)
with left:
    show(go.Figure([line("close", "Close", "#257de0", ".3f")]), "Closing price", "S$")
    fig = go.Figure([line("p_nav", "P/NAV", "#257de0", ".2f")])
    fig.add_hline(y=1, line_dash="dot", line_color="#888", annotation_text="NAV")
    fig.add_hline(y=df["p_nav"].mean(), line_dash="dash", line_color="#f47230",
                  annotation_text=f"Average {df['p_nav'].mean():.2f}x")
    show(fig, "Price to NAV", "x")
with right:
    show(go.Figure([line("ttm_yield_pct", "TTM yield", "#257de0", ".2f"),
                    line("sgs10y_pct", "10-year SGS", "#f47230", ".2f")]),
         "Trailing 12-month yield vs 10-year SGS", "%")
    show(go.Figure([line("spread_bps", "Spread", "#257de0", ".0f")]), "Yield spread over the 10-year SGS", "bps")

st.subheader("NAV reports used")
st.dataframe(nav_reports(ticker), hide_index=True, width="stretch",
             column_config={"period_end": "Period end", "nav_reported": "NAV as reported (S$)",
                            "nav_per_unit": "NAV on today's unit basis (S$)", "announced_date": "Published",
                            "source_url": st.column_config.LinkColumn("Source"), "notes": "Notes"})
