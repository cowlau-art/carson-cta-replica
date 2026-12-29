# Changelog

## 2026-12-28: code and docs cleanup
- Split the Python scripts into named functions and gave the indicator's variables clearer names. Calculations are unchanged.
- **Match count corrected:** 8 of Carson's 10 dots match a model dot on real data, not 9. Jan 3 2023 is the first day of his chart and had been paired by hand.
- The README now says that the TradingView script itself has not been checked on real index data, and lists how its settings differ from the Python version.

## v2.0 — 2026-11-29: audit and fixes

I re-checked v1 from the chart's pixels instead of eyeballing it, then tested the dot rule against real data.

**Corrected readings of Carson's chart**
- **Dot dates:** Mar 12 2026 → Mar 13 2026; Nov 3 2026 → Nov 3–4 2026. The other eight were confirmed to ±1 trading day.
- **ACWI levels at each dot:** v1 read them off the black dots, but Carson draws those about 3 points below the price line. Levels now come from the line itself (Aug 5 2024: ~104 → ~107).
- **What a dot means:** v1 said every drop to −4% gets a dot. Three drops got no dot, which is how the re-arm rule was found.
- **Timing of lows:** v1 said "the low came within ~6 weeks of a dot." After 2 of 9 dots (Aug 2023, Jan 2025) the market fell another ~8% and ~13% over 10–12 weeks. The typical further drop is about 6%.

**Indicator fixes**
- **Extreme-short line:** v1 defaulted to a fixed −4%, which is on Carson's scale, not this model's. It now uses the 10th percentile of the model's own readings, computed over the full sample like Carson's chart, with an expanding (no-hindsight) option.
- **Re-arm rule:** v1 re-armed at 0% with a 10-bar gap and could print a dot mid-episode. v2 requires a fresh cross, re-arms 15 points above the threshold, and needs 20 bars between dots.
- **Saturation:** 1.5 → 3.0, which fits Carson's line better (correlation 0.89).
- **Display:** the zone shading now sits below the threshold, as on Carson's chart. Fixed the "1th/2th/3th" ordinal bug and the mislabelled weights.

## v1.0 — 2026-11-26

First replica built from Carson's published chart: TradingView indicator plus eyeballed dot dates.
