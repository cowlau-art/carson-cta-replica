"""Measure Carson's "Global CTA Trend Model" chart (Ryan Detrick, X, 2026-11-26) from its pixels.

The chart image is Carson Investment Research's and is not included in this repo. Save the screenshot yourself and pass
its path. The pixel constants below are for that screenshot (3752 x 1927 px); a different crop needs them re-measured.

What it does
  1. Fits the date axis to the centres of the nine "Jan-23 ... Jan-27" tick labels (linear in calendar days).
  2. Maps the value axes from the y-label centres; the exposure axis is re-anchored on the drawn 0% line.
  3. Finds the vertical signal lines and the black price dots and converts them to dates and values.
  4. Traces the red exposure line and the blue ACWI line column by column (ignoring the dashed -4% line),
     then resamples both to business days.
  5. Measures the chart's own claims (bottom 10% <= -4%, latest -13% = 4th percentile) and works out which
     zone entries got a dot and which did not, which is how the re-arm rule was found.

usage: python3 digitize_carson_chart.py CHART.png OUT_DIR
"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage

# date axis: centres of the x tick labels (px), measured by grouping dark pixels in rows 1520-1566
DAY_ZERO = dt.date(2023, 1, 1)
LABEL_X = [368.0, 629.5, 896.0, 1159.5, 1426.0, 1688.0, 1954.0, 2215.5, 2482.0]
LABEL_DATES = [dt.date(y, m, 1) for y in (2023, 2024, 2025, 2026) for m in (1, 7)] + [dt.date(2027, 1, 1)]

# value axes: label centres (px) and their values
ACWI_Y, ACWI_VALUES = [362.5, 467.0, 570.5, 675.5, 779.0, 883.5], [180, 160, 140, 120, 100, 80]
EXPOSURE_Y, EXPOSURE_VALUES = [1039.5, 1163.0, 1286.5, 1410.5], [100, 50, 0, -50]
ZERO_Y = 1287.7              # centre of the drawn 0% line (2-3 px thick), ~1 px below the "0%" label centre
DASHED_BAND = (1294, 1304)   # rows of the dashed -4% line, which is the same red as the exposure line

FIRST_DAY, LAST_DAY = '2023-01-03', '2026-11-25'
ZONE_LEVEL = -4.2            # zone test on the lower edge of the traced line, slightly below the chart's -4%


class Axes:
    """Pixel-to-value conversions for both panels."""

    def __init__(self):
        days = np.array([(d - DAY_ZERO).days for d in LABEL_DATES])
        self.px_per_day, self.x_zero = np.polyfit(days, LABEL_X, 1)
        self.residuals = np.array(LABEL_X) - (self.px_per_day * days + self.x_zero)
        self.acwi_slope, self.acwi_offset = np.polyfit(ACWI_Y, ACWI_VALUES, 1)
        self.points_per_px = -np.polyfit(EXPOSURE_Y, EXPOSURE_VALUES, 1)[0]

    def date(self, x):
        return DAY_ZERO + dt.timedelta(days=(x - self.x_zero) / self.px_per_day)

    def x(self, date):
        return self.x_zero + self.px_per_day * (date - DAY_ZERO).days

    def acwi(self, y):
        return self.acwi_slope * y + self.acwi_offset

    def exposure(self, y):
        return (ZERO_Y - y) * self.points_per_px


def group_runs(positions):
    """Group sorted pixel positions into (first, last) runs, bridging gaps of up to 3 px."""
    if len(positions) == 0:
        return []
    runs = []
    start = previous = positions[0]
    for position in positions[1:]:
        if position - previous > 3:
            runs.append((start, previous))
            start = position
        previous = position
    runs.append((start, previous))
    return runs


def find_signal_lines(red, green, blue):
    """x centres of the pink-grey vertical lines in the price panel."""
    line_colour = (abs(red - green) < 60) & (red > 150) & (red < 235) & (blue < red)
    pixels_per_column = line_colour[400:900, :3200].sum(0)
    return [(first + last) / 2 for first, last in group_runs(np.where(pixels_per_column > 200)[0])]


def find_price_dots(image):
    """(y, x) centres of the black dots in the price panel, left to right."""
    dark = image.sum(2) < 200
    panel = np.zeros_like(dark)
    panel[330:950, 300:2500] = dark[330:950, 300:2500]
    blobs = ndimage.binary_opening(panel, structure=np.ones((7, 7)))   # drops text and thin lines
    labels, count = ndimage.label(blobs)
    return sorted(ndimage.center_of_mass(blobs, labels, range(1, count + 1)), key=lambda centre: centre[1])


def trace(mask, x_range, y_range, skip_band=None):
    """Follow a line across the columns of a colour mask. Returns {x: (top, bottom)}."""
    traced = {}
    previous = None
    for x in range(x_range[0], x_range[1] + 1):
        runs = group_runs(np.where(mask[y_range[0]:y_range[1], x])[0] + y_range[0])
        if skip_band:
            top, bottom = skip_band
            outside = [r for r in runs if not (r[0] >= top and r[1] <= bottom)]
            if outside:
                runs = outside
            elif previous is not None and not top - 8 <= previous <= bottom + 8:
                continue   # only the dashed line is here, and the traced line was not near it
        if not runs:
            continue
        if previous is None:
            run = max(runs, key=lambda r: r[1] - r[0])
        else:
            run = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - previous))
        traced[x] = run
        previous = (run[0] + run[1]) / 2
    return traced


def daily_series(exposure_line, acwi_line, axes):
    """Resample both traced lines to business days. expo_low follows the lower edge of the exposure line."""
    half_width = np.percentile([bottom - top for top, bottom in exposure_line.values()], 10) / 2
    exposure_x, acwi_x = sorted(exposure_line), sorted(acwi_line)
    middle = [axes.exposure(sum(exposure_line[x]) / 2) for x in exposure_x]
    low = [axes.exposure(exposure_line[x][1] - half_width) for x in exposure_x]
    price = [axes.acwi(sum(acwi_line[x]) / 2) for x in acwi_x]
    days = pd.bdate_range(FIRST_DAY, LAST_DAY)
    day_x = np.array([axes.x(d.date()) for d in days])
    return pd.DataFrame({'expo': np.interp(day_x, exposure_x, middle), 'expo_low': np.interp(day_x, exposure_x, low),
                         'acwi': np.interp(day_x, acwi_x, price)}, index=days)


def zone_entries(daily, signal_dates):
    """Each drop into the extreme-short zone: did it get a dot, and how far had exposure recovered before it?"""
    in_zone = daily.expo_low <= ZONE_LEVEL
    entered = in_zone & ~in_zone.shift(1, fill_value=False)
    entries = []
    previous = None
    for entry in (d.date() for d in daily.index[entered]):
        recovery = None if previous is None else round(float(daily.expo[str(previous):str(entry)].max()), 1)
        entries.append({'entry': str(entry), 'has_dot': any(abs((d - entry).days) <= 4 for d in signal_dates),
                        'days_since_prior_entry': None if previous is None else (entry - previous).days,
                        'max_exposure_since_prior_entry': recovery})
        previous = entry
    return entries


def main():
    image_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    image = np.array(Image.open(image_path).convert('RGB')).astype(int)
    red, green, blue = image[..., 0], image[..., 1], image[..., 2]
    axes = Axes()

    signal_lines = find_signal_lines(red, green, blue)
    price_dots = find_price_dots(image)
    exposure_line = trace((red > 170) & (green < 110) & (blue < 110), (366, 2432), (1000, 1480), DASHED_BAND)
    acwi_line = trace((blue > 170) & (red < 140) & (green > 90) & (green < 210), (372, 2440), (330, 950))
    daily = daily_series(exposure_line, acwi_line, axes)

    report = {
        'axis_fit': {'px_per_day': round(axes.px_per_day, 4),
                     'label_residuals_px': np.round(axes.residuals, 2).tolist()},
        'signal_lines': [{'x': round(x, 1), 'date': str(axes.date(x))} for x in signal_lines],
        'price_dots': [{'date': str(axes.date(x)), 'acwi_at_dot_centre': round(float(axes.acwi(y)), 1)}
                       for y, x in price_dots],
        'share_of_days_at_or_below_-4': round(float((daily.expo <= -4).mean()), 3),
        'p10': round(float(np.percentile(daily.expo, 10)), 1),
        'p04': round(float(np.percentile(daily.expo, 4)), 1),
        'zone_entries': zone_entries(daily, [axes.date(x) for x in signal_lines]),
    }
    daily.round(2).to_csv(os.path.join(out_dir, 'carson_digitised_daily.csv'))
    with open(os.path.join(out_dir, 'digitise_report.json'), 'w') as f:
        json.dump(report, f, indent=1)

    headline = ('axis_fit', 'share_of_days_at_or_below_-4', 'p10', 'p04')
    print(json.dumps({k: report[k] for k in headline}, indent=1))
    print('signal lines:', [line['date'] for line in report['signal_lines']])
    for entry in report['zone_entries']:
        print(entry)


if __name__ == '__main__':
    main()
