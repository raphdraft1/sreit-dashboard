# Do investors pay a "safety premium" for some S-REITs?

*Data: 18 SGD-denominated S-REITs, daily, January 2021 to 11 December 2026. Yields are trailing 12-month distributions actually paid. P/NAV uses only NAVs that had been published on each day. Not investment advice. Explore the numbers in the [live dashboard](https://sreit-dashboard-hxb3pbxxpedszukuuxz7od.streamlit.app/).*

## The question

A REIT's yield should compensate investors for risk. The simplest benchmark is the 10-year Singapore Government Securities (SGS) yield, which is close to risk-free for a Singapore investor. The gap between the two, the **yield spread**, is what investors earn for taking on property, leverage and management risk.

If the market priced every REIT purely on income, REITs with similar spreads would trade at similar multiples of their net asset value (NAV). They don't. This piece asks two things:

1. Which S-REITs pay the most yield for the risk?
2. Are some REITs consistently priced above NAV because investors see them as "safe"?

## 1. Spreads have widened since 2021

| Year | Avg 10-year SGS | Median REIT yield | Median spread | Median P/NAV |
|---|---|---|---|---|
| 2021 | 1.48% | 4.68% | 315 bps | 1.04 |
| 2022 | 2.72% | 5.34% | 267 bps | 0.98 |
| 2023 | 3.05% | 5.97% | 292 bps | 0.91 |
| 2024 | 2.98% | 6.40% | 347 bps | 0.86 |
| 2025 | 2.31% | 6.40% | 407 bps | 0.86 |
| 2026 | 2.20% | 6.23% | 405 bps | 0.86 |

When SGS yields jumped in 2022, REIT prices fell and the median REIT went from a small premium to NAV to a discount. The interesting part is what happened next. SGS yields came back down to about 2.2% in 2025–26, but REIT prices did not recover. The median REIT still trades at 0.86 times NAV. So the spread has widened by about 90 basis points since 2021.

Investors are now asking for a bigger cushion over government bonds than they did in 2021. That's consistent with higher borrowing costs feeding into distributions with a lag, and with doubts about office and retail valuations. It also means that, on income alone, the sector looks cheaper against bonds than it has in five years.

## 2. Who pays most for the risk

At 11 December 2026, with the 10-year SGS at 2.18%:

- **Widest spreads:** First REIT (about 1,100 bps), ESR REIT (950), Starhill Global (600) and CDL Hospitality (580).
- **Narrowest spreads:** Parkway Life (198), Lendlease Global Commercial (198), Keppel REIT (224) and CapitaLand Integrated Commercial Trust (261).

A wide spread is not free money. First REIT's NAV per unit has halved since 2020, and its price fell from S$0.275 to S$0.148 during 2026. ESR REIT's NAV per unit fell from S$4.05 to S$2.50 on a consolidated basis, and its price fell about 30% this year. When price falls faster than the payout, the trailing yield goes up. The widest spreads often mean the market expects distributions to be cut. The dashboard's scatter page is designed for this question: it plots spread against P/NAV, so a high yield that comes with a deep discount is easy to spot.

One caution on the narrow end: Keppel REIT's trailing yield is understated. It paid an "advanced distribution" in October 2025 that now falls just outside the 12-month window. On a full year of payouts its yield is closer to 6.5%.

## 3. The safety premium is real and persistent

Average P/NAV and the share of trading days each REIT spent above NAV, 2021–2026:

| REIT | Sector | Avg P/NAV | Days above NAV | Avg yield |
|---|---|---|---|---|
| Parkway Life | Healthcare | 1.76 | 99% | 3.5% |
| Keppel DC | Data centre | 1.54 | 99% | 4.6% |
| Mapletree Industrial | Data centre | 1.31 | 98% | 5.8% |
| CapitaLand Ascendas | Industrial | 1.20 | 95% | 5.6% |
| Mapletree Logistics | Industrial | 1.12 | 63% | 5.6% |
| ... | | | | |
| Keppel REIT | Office | 0.74 | 0% | 5.9% |
| Starhill Global | Retail | 0.72 | 0% | 6.8% |
| Suntec | Office | 0.66 | 0% | 5.6% |
| OUE REIT | Diversified | 0.59 | 0% | 6.8% |

Four REITs traded above NAV on more than 95% of days for six years, through a rate shock that pushed the median REIT into a discount. Five never traded above NAV once.

![Average P/NAV vs average yield since 2021](docs/img/safety_premium.png)

The premium REITs have three things in common:

- **Long, fixed leases:** Parkway Life's Singapore hospital leases run for decades, with rent reviews built in.
- **Tenants in growing sectors:** data centres and logistics.
- **Large sponsors:** CapitaLand, Mapletree and Keppel can feed them new assets.

Investors treat them almost like bonds with growth attached, and accept a lower yield for it. Across the 18 REITs, average P/NAV and average yield have a correlation of −0.51 (−0.62 excluding First REIT, whose rights issue distorts its history).

The discount REITs are concentrated in office, retail and hospitality. For these, investors doubt the valuations behind the NAV itself, or worry about refinancing.

## Is the premium worth paying?

A premium to NAV isn't automatically overpricing. A REIT trading above NAV can issue new units at a premium and buy assets that add to distributions per unit, which is one reason the premium tends to persist. But the cost is concrete: Parkway Life holders have accepted about 2.5 percentage points less yield a year than OUE REIT holders in exchange for stability.

For a retail investor, the practical reading is this:

- **Narrow spread with a premium to NAV:** you're paying for stability, so expect lower income and fewer surprises.
- **Wide spread with a deep discount:** the market expects bad news. That yield only pays off if the bad news doesn't come.
- **The middle of the table** (Frasers Centrepoint, CapitaLand Integrated Commercial Trust, Frasers Logistics & Commercial) trades close to NAV with spreads of 260–370 bps. That's where the trade-off between yield and safety looks most balanced.

## Limits

- **Distributions:** trailing yields use distributions already paid and can be distorted by advanced distributions and one-off payouts.
- **NAV:** NAV is the manager's own valuation, updated twice a year for most REITs. A P/NAV below 1 may partly mean the market believes the NAV is too high.
- **Sample:** there are only 18 REITs and six years, so these are patterns, not proven causes.
