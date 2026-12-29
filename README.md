# Carson Global CTA Trend Model: replica

A reverse-engineered replica of Carson Investment Research's **Global CTA Trend Model**, which estimates how long or short trend-following funds (CTAs) are in global equities. Carson publishes the chart, not the formula. This project measures the chart's pixels to check its claims and infer the signal rule, then builds a trend model that behaves like it.

> Not affiliated with Carson Investment Research. Their chart is not included in this repo; the code measures a copy you save yourself.

## What's here

| Path | What it is |
|---|---|
| `tradingview/global_cta_trend_replica.pine` | TradingView (Pine v6) indicator. Six markets (S&P 500, S&P 400, Nasdaq-100, Russell 2000, EFA, EEM), multi-horizon trend signals normalised by volatility, a percentile-based "extreme short" zone, and the signal dots. Load it on `AMEX:ACWI`, daily. This script itself has not been checked against real index data. |
| `analysis/digitize_carson_chart.py` | Turns the published chart into data: fits the axes, finds the signal lines and price dots, traces both lines, and tests the chart's claims. |
| `analysis/fit_trend_proxy.py` | Fits simple trend models to the digitised line to test the model's shape. |

A Python version runs on real index data in my [breadth-thrust-dashboard](../../../breadth-thrust-dashboard) pipeline (`scripts/common.py`, used by `update.py` and `cta_rebuild.py`). The two versions share the model and weights but differ in settings:

| | TradingView script | Python version |
|---|---|---|
| Horizons (days) | 20/60/120/250 | 10/20/60/120/250 |
| Dot level | 10th percentile of its own readings since 2023 | −4% (Carson's published level) |
| Re-arm level | 15 points above the dot level | +10% |

## How it works

**Model.** For each market, the trend signal on a given horizon is that horizon's return divided by (daily volatility × √horizon), capped at ±3 volatility units and scaled to ±1. Each market's signal averages its horizons. Exposure is the weighted average × 100, with fixed weights that approximate market cap, so it runs from −100% to +100%.

**Signal ("dot").** A dot prints when exposure crosses down to the dot level. It only prints once the model has re-armed: exposure must have climbed back above the re-arm level since the last dot, and at least 20 sessions must have passed.

## Validation

**1. The chart checks out against itself.** Measured from the pixels:

| Check | Result |
|---|---|
| Date-axis fit | Error under 0.4 px on all nine tick labels (1 px ≈ 0.7 calendar day) |
| Share of days at or below −4% | 9.9% (Carson: "bottom 10% … ≤ −4%") |
| 4th percentile | −12.7% (Carson: latest −13% = 4th percentile) |

**2. The dot dates, measured rather than eyeballed** (±1 trading day): Jan 3 2023 (the first day of the data), Feb 22–23 2023, May 2–3 2023, Aug 16–17 2023, Sep 26–27 2023, Aug 5 2024, Jan 10 2025, Mar 10–11 2025, Mar 13 2026, Nov 3–4 2026.

**3. Where the re-arm rule comes from.** Not every drop into the zone gets a dot:

| | How long after the previous drop | How far exposure recovered in between |
|---|---|---|
| Drops with a dot | 42+ calendar days (29+ sessions) | +21% or more |
| Drops with no dot | 10–21 days (Mar 31 2025, Mar 23 2026, Nov 16 2026) | +6% or less |

The rule above sits between the two groups. Two borderline touches with no dot (Oct 12 2023, Apr 15 2025) are left out: exposure had only recovered to about −1% to −4%, which is within digitising error.

**4. The Python version on real index data, 2023–2026:**
- 9 of Carson's 10 dots land within 10 calendar days of a model dot. May 3, 2023 is the miss. His Jan 3, 2023 dot, on the first day of his chart, is matched by a model dot on Jan 5.
- No extra dots.
- None of Carson's three undotted drops gets a dot.
- As a code check, the rebuild script reproduces the pipeline's own stored exposure to within 0.05 points on average. This is not a comparison with Carson's line.

**5. What the S&P 500 did a year after each dot**, from the Python version, 2000 to 2026 (price change over 252 sessions):

| | Dots | Average | Share that rose |
|---|---|---|---|
| All dots | 76 | +8.2% | 74% |
| S&P above its 200-day average at the dot | 44 | +10.7% | 81% |
| S&P below it | 32 | +4.8% | 66% |
| Every session since 2000, for comparison | | +7.9% | 76% |

So a dot on its own says almost nothing about the next year. Dots too recent to have a full year behind them are counted but not averaged.

**6. Single-market shape test** (`fit_trend_proxy.py`, momentum on the digitised ACWI line):
- Best correlation with Carson's line is 0.89, at saturation 3.0.
- Carson ≈ 0.66 × model + 12, so his line is less extreme and sits higher. That fits a slow long-horizon leg.
- On its own it times only 4 of 7 testable dots within 5 days, so a single market isn't enough to time the signals.

## Limitations

- Carson's exact formula is unknown. This is a proxy whose behaviour matches, not a copy of his code.
- The Nasdaq-100 sits almost entirely inside the S&P 500, so cap-weighting both (as Carson describes) counts mega-cap tech twice. I kept it to match.
- Weights are fixed; real market-cap weights drift.
- The full-sample percentile uses hindsight, as Carson's chart does. A live reading equals the expanding percentile on its own day.
- Digitising is accurate to about ±1.5 exposure points. Readings right next to a drawn dot are less reliable (the dot hides the line).

See [CHANGELOG.md](CHANGELOG.md) for what changed between versions and why.
