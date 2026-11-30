"""Fit a simple trend-following proxy to Carson's digitised exposure line.

Uses only the digitised ACWI price line as a one-market stand-in for Carson's six-market composite, so treat the
result as a shape test, not a calibration. 250-day horizons can't be tested: the chart starts in Jan 2023.

usage: python3 fit_trend_proxy.py carson_digitised_daily.csv   (output of digitize_carson_chart.py)
"""
import sys, itertools
import numpy as np, pandas as pd

ts = pd.read_csv(sys.argv[1], index_col=0, parse_dates=True)
p, e = ts.acwi, ts.expo
lr = np.log(p).diff()
START = '2023-07-03'   # after a 120-day warm-up
CARSON_DOTS = pd.to_datetime(['2023-08-17', '2023-09-27', '2024-08-05', '2025-01-10', '2025-03-11', '2026-03-13', '2026-11-04'])

def model(H, sat, vol_len=60):
    dv = lr.rolling(vol_len, min_periods=20).std()
    sig = [((p / p.shift(L) - 1) / (dv * np.sqrt(L))).clip(-sat, sat) / sat for L in H]
    return 100 * pd.concat(sig, axis=1).mean(axis=1)

def dots(m, rearm_margin=15, gap=20):
    a = m[START:].dropna(); thr = np.percentile(a, 10); armed, last, out = True, None, []
    for i, (d, v) in enumerate(a.items()):
        if armed and v <= thr and (last is None or i - last >= gap): out.append(d); armed, last = False, i
        elif not armed and v > thr + rearm_margin: armed = True
    return thr, out

rows = []
for H, sat in itertools.product([(20, 60, 120), (20, 40, 60, 120), (10, 20, 60, 120), (20, 60)], [1.5, 2.0, 3.0, 4.0, 5.0]):
    m = model(H, sat); a = m[START:].dropna(); b = e[a.index]
    thr, out = dots(m)
    hits = sum(any(abs((o - d).days) <= 5 for o in out) for d in CARSON_DOTS)
    k = np.polyfit(a, b, 1)
    rows.append({'horizons': H, 'sat': sat, 'corr': round(np.corrcoef(a, b)[0, 1], 3), 'carson_vs_model': f'{k[0]:.2f}x{k[1]:+.1f}',
                 'own_p10': round(thr, 1), 'dots_hit_of_7': hits, 'dots_total': len(out)})
print(pd.DataFrame(rows).sort_values('corr', ascending=False).to_string(index=False))
