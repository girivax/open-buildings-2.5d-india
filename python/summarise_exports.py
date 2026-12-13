#!/usr/bin/env python3
"""Summarise the CSVs that gee/india_regions_export.js writes to Google Drive.

For each region, and for each group (summed), it reports:
  built area 2016 and 2023 (km2), annual growth of built area (%),
  buildings 2016 and 2023, mean height of built land (m, volume / built area),
  share of built land 9 m or taller (%), new and lost built area 2016-2023 (km2),
  and data coverage in 2016 and 2023 (share of the region with data).

Usage:
  python summarise_exports.py --small ob_small_areas_4m.csv --out summary_small.csv
  python summarise_exports.py --districts-dir path/to/csvs --out summary_districts.csv

The districts mode merges ob_districts_2016.csv ... ob_districts_2023.csv and
ob_districts_change_2016_2023.csv on rid.
"""
import argparse, glob, os

import numpy as np
import pandas as pd

ID = ['rid', 'kind', 'name', 'state', 'grp', 'tier']
Y0, Y1 = 2016, 2023


def load_districts(folder):
    frames = []
    for f in sorted(glob.glob(os.path.join(folder, 'ob_districts_*.csv'))):
        d = pd.read_csv(f)
        frames.append(d.set_index('rid'))
    if not frames:
        raise SystemExit(f'no ob_districts_*.csv in {folder}')
    base = frames[0][[c for c in ID if c != 'rid']]
    vals = [f.drop(columns=[c for c in ID if c in f.columns and c != 'rid'], errors='ignore') for f in frames]
    return pd.concat([base] + vals, axis=1).reset_index()


def metrics(d):
    out = pd.DataFrame(index=d.index)
    years = Y1 - Y0
    b0, b1 = d[f'built_m2_{Y0}'], d[f'built_m2_{Y1}']
    out['built_km2_2016'] = b0 / 1e6
    out['built_km2_2023'] = b1 / 1e6
    out['growth_pct_pa'] = ((b1 / b0.replace(0, np.nan)) ** (1 / years) - 1) * 100
    out['buildings_2016'] = d[f'buildings_{Y0}']
    out['buildings_2023'] = d[f'buildings_{Y1}']
    for y in (Y0, Y1):
        b = d[f'built_m2_{y}'].replace(0, np.nan)
        out[f'mean_height_m_{y}'] = d[f'volume_m3_{y}'] / b
        out[f'tall_share_pct_{y}'] = d[f'tall_m2_{y}'] / b * 100
    if 'new_m2_2016_2023' in d:
        out['new_km2_2016_2023'] = d['new_m2_2016_2023'] / 1e6
        out['lost_km2_2016_2023'] = d['lost_m2_2016_2023'] / 1e6
    return out


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--small', help='ob_small_areas_4m.csv or ob_small_areas_10m.csv')
    src.add_argument('--districts-dir', help='folder holding the ob_districts_*.csv files')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    d = pd.read_csv(a.small) if a.small else load_districts(a.districts_dir)
    sums = [c for c in d.columns if c not in ID]

    # coverage needs the region's own area; approximate it by the largest covered area across years
    cov = [c for c in d.columns if c.startswith('covered_m2_')]
    full = d[cov].max(axis=1).replace(0, np.nan)

    reg = pd.concat([d[ID], metrics(d)], axis=1)
    for y in (Y0, Y1):
        reg[f'coverage_{y}'] = d[f'covered_m2_{y}'] / full
    grp = d.groupby(['kind', 'grp'])[sums].sum()
    grp = pd.concat([grp[[]], metrics(grp)], axis=1).reset_index()

    reg.to_csv(a.out, index=False, float_format='%.4f')
    gout = a.out.replace('.csv', '_by_group.csv')
    grp.to_csv(gout, index=False, float_format='%.4f')
    print('wrote', a.out, 'and', gout)
    print(grp[['kind', 'grp', 'built_km2_2016', 'built_km2_2023', 'growth_pct_pa']].to_string(index=False))


if __name__ == '__main__':
    main()
