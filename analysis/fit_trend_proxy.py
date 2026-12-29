"""Fit a simple trend-following proxy to Carson's digitised exposure line.

Uses only the digitised ACWI price line as a one-market stand-in for Carson's six-market composite, so treat the
result as a shape test, not a calibration. 250-day horizons can't be tested: the chart starts in Jan 2023.

usage: python3 fit_trend_proxy.py carson_digitised_daily.csv   (output of digitize_carson_chart.py)
"""
import itertools
import sys

import numpy as np
import pandas as pd

START = '2023-07-03'   # after a 120-day warm-up
CARSON_DOTS = pd.to_datetime(['2023-08-17', '2023-09-27', '2024-08-05', '2025-01-10', '2025-03-11', '2026-03-13',
                              '2026-11-04'])
HORIZON_SETS = [(20, 60, 120), (20, 40, 60, 120), (10, 20, 60, 120), (20, 60)]
SATURATIONS = [1.5, 2.0, 3.0, 4.0, 5.0]


def trend_model(price, horizons, saturation, vol_sessions=60):
    """Average volatility-scaled return over the horizons, from -100 to +100."""
    daily_vol = np.log(price).diff().rolling(vol_sessions, min_periods=20).std()
    signals = [((price / price.shift(h) - 1) / (daily_vol * np.sqrt(h))).clip(-saturation, saturation) / saturation
               for h in horizons]
    return 100 * pd.concat(signals, axis=1).mean(axis=1)


def find_dots(exposure, rearm_margin=15, min_gap=20):
    """The 10th-percentile threshold and the dates it is reached while armed (no fresh-cross test, unlike v2)."""
    threshold = np.percentile(exposure, 10)
    armed, last, dates = True, None, []
    for i, (date, value) in enumerate(exposure.items()):
        if armed and value <= threshold and (last is None or i - last >= min_gap):
            dates.append(date)
            armed, last = False, i
        elif not armed and value > threshold + rearm_margin:
            armed = True
    return threshold, dates


def main():
    daily = pd.read_csv(sys.argv[1], index_col=0, parse_dates=True)
    results = []
    for horizons, saturation in itertools.product(HORIZON_SETS, SATURATIONS):
        model = trend_model(daily.acwi, horizons, saturation)[START:].dropna()
        carson = daily.expo[model.index]
        threshold, dots = find_dots(model)
        hits = sum(any(abs((dot - target).days) <= 5 for dot in dots) for target in CARSON_DOTS)
        slope, intercept = np.polyfit(model, carson, 1)
        results.append({'horizons': horizons, 'sat': saturation,
                        'corr': round(np.corrcoef(model, carson)[0, 1], 3),
                        'carson_vs_model': f'{slope:.2f}x{intercept:+.1f}', 'own_p10': round(threshold, 1),
                        'dots_hit_of_7': hits, 'dots_total': len(dots)})
    print(pd.DataFrame(results).sort_values('corr', ascending=False).to_string(index=False))


if __name__ == '__main__':
    main()
