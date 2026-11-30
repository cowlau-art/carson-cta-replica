"""Measure Carson's "Global CTA Trend Model" chart (Ryan Detrick, X, 2026-11-26) from its pixels.

The chart image is Carson Investment Research's and is NOT included in this repo. Save the screenshot yourself and pass
its path. The pixel constants below are for that screenshot (3752 x 1927 px); a different crop needs them re-measured.

What it does
  1. Fits the date axis to the centres of the nine "Jan-23 ... Jan-27" tick labels (linear in calendar days).
  2. Maps the value axes from the y-label centres; the exposure axis is re-anchored on the drawn 0% line.
  3. Finds the vertical signal lines and the black/red dots and converts them to dates and values.
  4. Traces the red exposure line and the blue ACWI line column by column (ignoring the dashed -4% line),
     then resamples both to business days.
  5. Tests the chart's own claims (bottom 10% <= -4%, latest -13% = 4th percentile) and works out which
     zone entries got a dot and which did not, which is how the re-arm rule was found.

usage: python3 digitize_carson_chart.py CHART.png OUT_DIR
"""
import sys, os, json, datetime as dt
import numpy as np, pandas as pd
from PIL import Image
from scipy import ndimage

IMG, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
im = np.array(Image.open(IMG).convert('RGB')).astype(int)
R, G, B = im[..., 0], im[..., 1], im[..., 2]
D0 = dt.date(2023, 1, 1)

# ---- 1. date axis: centres of the x tick labels (px), measured by grouping dark pixels in rows 1520-1566
LABEL_X = [368.0, 629.5, 896.0, 1159.5, 1426.0, 1688.0, 1954.0, 2215.5, 2482.0]
LABEL_D = [dt.date(y, m, 1) for y in (2023, 2024, 2025, 2026) for m in (1, 7)] + [dt.date(2027, 1, 1)]
days = np.array([(d - D0).days for d in LABEL_D])
A, B0 = np.polyfit(days, LABEL_X, 1)
resid = np.array(LABEL_X) - (A * days + B0)
def x2d(x): return D0 + dt.timedelta(days=(x - B0) / A)
def d2x(d): return B0 + A * (d - D0).days

# ---- 2. value axes
TOP_Y, TOP_V = [362.5, 467.0, 570.5, 675.5, 779.0, 883.5], [180, 160, 140, 120, 100, 80]   # ACWI panel labels
ta, tb = np.polyfit(TOP_Y, TOP_V, 1)
def y2p(y): return ta * y + tb
BOT_Y, BOT_V = [1039.5, 1163.0, 1286.5, 1410.5], [100, 50, 0, -50]                         # exposure labels
SLOPE = -np.polyfit(BOT_Y, BOT_V, 1)[0]
ZERO_Y = 1287.7   # centre of the drawn 0% line (2-3 px thick), ~1 px below the "0%" label centre
def y2e(y): return (ZERO_Y - y) * SLOPE

# ---- 3. vertical lines and dots
pinkgray = (abs(R - G) < 60) & (R > 150) & (R < 235) & (B < R)
col = pinkgray[400:900, :3200].sum(0); idx = np.where(col > 200)[0]
vlines = []; s = p = idx[0]
for v in idx[1:]:
    if v - p > 3: vlines.append((s + p) / 2); s = v
    p = v
vlines.append((s + p) / 2)
dark = im.sum(2) < 200
reg = np.zeros_like(dark); reg[330:950, 300:2500] = dark[330:950, 300:2500]
reg = ndimage.binary_opening(reg, structure=np.ones((7, 7)))
lab, n = ndimage.label(reg)
price_dots = sorted(ndimage.center_of_mass(reg, lab, range(1, n + 1)), key=lambda t: t[1])

# ---- 4. trace the lines
def runs_of(colmask, y0, y1):
    ys = np.where(colmask[y0:y1])[0] + y0
    if len(ys) == 0: return []
    out = []; s = p = ys[0]
    for v in ys[1:]:
        if v - p > 3: out.append((s, p)); s = v
        p = v
    out.append((s, p)); return out
def trace(mask, x0, x1, y0, y1, skip_band=None):
    out = {}; prev = None
    for x in range(x0, x1 + 1):
        runs = runs_of(mask[:, x], y0, y1)
        if skip_band:   # the dashed -4% line is the same red: ignore runs that sit only inside its band
            keep = [r for r in runs if not (r[0] >= skip_band[0] and r[1] <= skip_band[1])]
            if keep: runs = keep
            elif prev is not None and not (skip_band[0] - 8 <= prev <= skip_band[1] + 8): continue
        if not runs: continue
        r = max(runs, key=lambda t: t[1] - t[0]) if prev is None else min(runs, key=lambda t: abs((t[0] + t[1]) / 2 - prev))
        out[x] = r; prev = (r[0] + r[1]) / 2
    return out
red = trace((R > 170) & (G < 110) & (B < 110), 366, 2432, 1000, 1480, skip_band=(1294, 1304))
blue = trace((B > 170) & (R < 140) & (G > 90) & (G < 210), 372, 2440, 330, 950)
half = np.percentile([r[1] - r[0] for r in red.values()], 10) / 2
xs = sorted(red)
cols = pd.DataFrame({'x': xs, 'mid': [y2e((red[x][0] + red[x][1]) / 2) for x in xs], 'low': [y2e(red[x][1] - half) for x in xs]})
xb = sorted(blue)
bcols = pd.DataFrame({'x': xb, 'p': [y2p((blue[x][0] + blue[x][1]) / 2) for x in xb]})
bd = pd.bdate_range('2023-01-03', '2026-11-25')
xd = np.array([d2x(d.date()) for d in bd])
ts = pd.DataFrame({'expo': np.interp(xd, cols.x, cols['mid']), 'expo_low': np.interp(xd, cols.x, cols['low']),
                   'acwi': np.interp(xd, bcols.x, bcols.p)}, index=bd)

# ---- 5. checks
dots = [str(x2d(x)) for x in vlines]
thr = -4.2   # the chart's 10th percentile, as digitised
z = ts.expo_low <= thr
entries = [d.date() for d, prv, cur in zip(ts.index, z.shift(1, fill_value=False), z) if cur and not prv]
entry_rows = []; last = None
for e in entries:
    marked = any(abs((dt.date.fromisoformat(v) - e).days) <= 4 for v in dots)
    rec = None if last is None else round(float(ts.expo[str(last):str(e)].max()), 1)
    entry_rows.append({'entry': str(e), 'has_dot': marked, 'days_since_prior_entry': None if last is None else (e - last).days, 'max_exposure_since_prior_entry': rec})
    last = e
report = {
    'axis_fit': {'px_per_day': round(A, 4), 'label_residuals_px': np.round(resid, 2).tolist()},
    'signal_lines': [{'x': round(x, 1), 'date': str(x2d(x))} for x in vlines],
    'price_dots': [{'date': str(x2d(x)), 'acwi_at_dot_centre': round(float(y2p(y)), 1)} for y, x in price_dots],
    'share_of_days_at_or_below_-4': round(float((ts.expo <= -4).mean()), 3),
    'p10': round(float(np.percentile(ts.expo, 10)), 1), 'p04': round(float(np.percentile(ts.expo, 4)), 1),
    'zone_entries': entry_rows,
}
ts.round(2).to_csv(os.path.join(OUT, 'carson_digitised_daily.csv'))
json.dump(report, open(os.path.join(OUT, 'digitise_report.json'), 'w'), indent=1)
print(json.dumps({k: report[k] for k in ('axis_fit', 'share_of_days_at_or_below_-4', 'p10', 'p04')}, indent=1))
print('signal lines:', [d['date'] for d in report['signal_lines']])
for r in entry_rows: print(r)
