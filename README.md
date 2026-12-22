# S-REIT Dashboard

A public, self-refreshing dashboard of 18 Singapore-listed REITs. It answers two questions for retail investors:

1. **Which S-REITs pay the most yield for the risk?** It compares each REIT's trailing 12-month yield with the 10-year Singapore Government Securities (SGS) yield.
2. **Are some REITs consistently priced above NAV because investors see them as safe?** It tracks price-to-NAV daily since 2021.

**Live app:** [https://sreit-dashboard-hxb3pbxxpedszukuuxz7od.streamlit.app/](https://sreit-dashboard-hxb3pbxxpedszukuuxz7od.streamlit.app/) (on the free tier it sleeps when nobody visits for a while, so the first load can take about a minute)
**Analysis:** [ANALYSIS.md](ANALYSIS.md), about yield spreads and the P/NAV "safety premium"
**Design decisions:** [DECISIONS.md](DECISIONS.md)

> Not investment advice. Data comes from free public sources and may contain errors.

## Screenshots

Charts exported from the app's own figures with data to 18 December 2026.

**Sector comparison:** each REIT's spread over the 10-year SGS yield, coloured by sector.

![Spread by REIT](docs/img/sector_spreads.png)

**Median spread by sector over time**

![Median spread by sector](docs/img/sector_spread_history.png)

**Yield vs P/NAV, today and on average since 2021:** top-left REITs pay less and trade above NAV.

![Yield vs P/NAV](docs/img/yield_vs_pnav.png)

![Safety premium](docs/img/safety_premium.png)

**REIT detail:** Keppel DC REIT's price-to-NAV history against its average.

![Keppel DC REIT P/NAV](docs/img/detail_pnav.png)

## What's in it

- **18 REITs** in seven sectors, all trading in SGD. The list is in [`config/reits.csv`](config/reits.csv).
- **Daily metrics from January 2021:** closing price, trailing 12-month yield, spread over the 10-year SGS yield, and price-to-NAV (current and history).
- **Four pages:**
  - **Sector comparison:** median yield, spread and P/NAV by sector, plus every REIT's current spread.
  - **REIT detail:** price, P/NAV, yield vs SGS, and spread history for one REIT, with its NAV reports and source links.
  - **Yield vs P/NAV:** a scatter for any date, and a "safety premium" view showing average P/NAV, average yield and the share of days spent above NAV.
  - **Data quality:** the last refresh, each source's status, and any checks that fired.
- **Automatic refresh:** runs every weekday at 18:30 Singapore time through GitHub Actions.
- **Data-quality checks and tests** for every metric calculation.

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Free data sources"]
        Y["Yahoo Finance<br/>prices + distributions"]
        M["MAS<br/>10-year SGS yield"]
        N["REIT results reports<br/>NAV per unit (CSV in repo)"]
    end
    subgraph GHA["GitHub Actions, weekdays 18:30 SGT"]
        I["ingest/<br/>fetch + upsert raw tables"]
        T["transform/<br/>build metrics_daily"]
        Q["quality.py<br/>data-quality checks"]
    end
    DB[("sreit.db<br/>SQLite on the data branch")]
    App["Streamlit app<br/>Streamlit Community Cloud"]
    Y --> I
    M --> I
    N --> I
    I --> T --> Q --> DB
    DB -->|downloaded hourly| App
```

The code is split into three parts that don't import each other's internals:

| Folder | Job |
|---|---|
| `src/sreit/ingest/` | Fetch prices, distributions, SGS yields and NAV. Network code lives only here. |
| `src/sreit/transform/` | Pure functions that turn raw tables into metrics. No I/O, fully unit-tested. |
| `app/` | The Streamlit app. It only reads the database. |

`src/sreit/pipeline.py` runs the steps in order and records what happened. If a source fails, the run logs the failure, keeps the last good data and carries on.

## Data dictionary

### `metrics_daily` (one row per REIT per trading day; rebuilt every run)

| Column | Type | Meaning |
|---|---|---|
| `ticker` | text | SGX stock code, such as `A17U` |
| `date` | text | Trading day (YYYY-MM-DD, Singapore) |
| `close` | real | Closing price in SGD, adjusted for unit consolidations but not for distributions |
| `ttm_distribution` | real | Sum of distributions per unit with an ex-date in the 365 days up to `date` |
| `ttm_yield_pct` | real | `ttm_distribution / close × 100` |
| `sgs10y_pct` | real | 10-year SGS benchmark yield on `date`, or the latest before it |
| `spread_bps` | real | `(ttm_yield_pct − sgs10y_pct) × 100`, in basis points |
| `nav_per_unit` | real | Latest NAV per unit published by `date`, restated for unit consolidations |
| `nav_period_end` | text | Period end of that NAV |
| `nav_age_days` | integer | Days from `nav_period_end` to `date` |
| `p_nav` | real | `close / nav_per_unit` |

### Raw tables

| Table | Key | Contents |
|---|---|---|
| `reits` | `ticker` | Name, Yahoo symbol, sector and financial-year end month |
| `prices_daily` | `ticker, date` | Closing price and volume from Yahoo Finance |
| `distributions` | `ticker, ex_date` | Distribution per unit in SGD, by ex-date |
| `sgs_yield_daily` | `date` | 10-year SGS yield (%) from MAS |
| `nav_reports` | `ticker, period_end` | NAV per unit as reported and restated, announcement date, the date it becomes usable (`available_from`), and source link |

### Run logs

| Table | Contents |
|---|---|
| `pipeline_runs` | One row per refresh: start and finish times, status (`ok`, `partial` or `failed`), and a JSON summary |
| `source_status` | Whether each source succeeded on each run, with row counts and error messages |
| `dq_issues` | Data-quality findings: check name, REIT, date, severity and message |

## Run it locally

Needs Python 3.12.

```bash
git clone https://github.com/raphdraft1/sreit-dashboard.git
cd sreit-dashboard
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
```

**Use the published data** (quickest): just start the app. It downloads the latest database from the `data` branch.

```bash
streamlit run app/streamlit_app.py
```

**Build the database yourself:** this fetches about seven years of data, so it takes a few minutes.

```bash
PYTHONPATH=src python -m sreit.pipeline
streamlit run app/streamlit_app.py
```

The app uses `data/sreit.db` when that file exists.

**Run the tests and linter:**

```bash
pytest -q
ruff check .
```

## Updating NAV figures

NAV per unit comes from each REIT's results announcement and is kept in [`data/reference/nav_per_unit.csv`](data/reference/nav_per_unit.csv). When a REIT reports, add a row with:
- the period end
- the NAV per unit in SGD
- the announcement date
- the source link

The next refresh picks it up. The stale-NAV check flags any REIT whose latest NAV is more than about seven months old.

## Repo layout

```
app/                 Streamlit app (home page + pages/)
config/              REIT list and reserves
data/reference/      NAV per unit and unit actions (hand-maintained CSVs)
src/sreit/           ingest/, transform/, quality.py, pipeline.py, db.py
tests/               Unit tests, including a saved MAS response
scripts/             Run summary for GitHub Actions
.github/workflows/   Daily refresh and tests
```
