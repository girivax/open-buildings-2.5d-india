#!/usr/bin/env python3
"""Summarise the CSVs written by gee/01_buildings_export.js and gee/02_settlement_lights_population.js.

Put the exported CSVs in one folder and run:
  python summarise_exports.py --data path/to/csvs --out results

Optional:
  --id-field / --group-field   column names (default id and group, as in make_regions.py)
  --y0 / --y1                  first and last year to compare (default 2016 and 2023)

Files read, by name prefix (any that are missing are skipped):
  ob_counts_*.csv                 building counts per area and year
  ob_detail_*.csv                 built area, buildings, volume, tall area per area and year
  ctx_buildings_by_settlement.csv buildings by settlement type
  ctx_night_lights.csv            night-time lights per year
  ctx_population.csv              population, 2015 / 2020 / 2025

Files written to --out:
  counts_by_area.csv, counts_by_group.csv, counts_by_group_yearly.csv
  detail_by_area.csv, detail_by_group.csv
  settlement_by_group.csv
  population_lights_buildings_by_group.csv
"""
import argparse, glob, os

import numpy as np
import pandas as pd

CLASSES = ['centre', 'cluster', 'periurban', 'rural']


def cagr(a, b, years):
    a = pd.Series(a) if np.isscalar(a) else a
    return ((b / a.replace(0, np.nan)) ** (1 / years) - 1) * 100


def first(folder, pattern):
    hits = sorted(glob.glob(os.path.join(folder, pattern)))
    return pd.read_csv(hits[0]) if hits else None


def group_sum(df, gf, cols):
    g = df.groupby(gf)[cols].sum()
    g.loc['All areas'] = g.sum()
    return g


def counts(B, a, out):
    y0, y1, n = a.y0, a.y1, a.y1 - a.y0
    years = sorted(int(c.split('_')[1]) for c in B.columns if c.startswith('buildings_'))
    r = B[[a.id_field, a.group_field]].copy()
    r[f'buildings_{y0}'] = B[f'buildings_{y0}']
    r[f'buildings_{y1}'] = B[f'buildings_{y1}']
    r['growth_pct_pa'] = cagr(B[f'buildings_{y0}'], B[f'buildings_{y1}'], n)
    full = B[[c for c in B if c.startswith('covered_m2_')]].max(axis=1).replace(0, np.nan)
    r['min_coverage'] = B[[c for c in B if c.startswith('covered_m2_')]].min(axis=1) / full
    r.round(4).to_csv(os.path.join(out, 'counts_by_area.csv'), index=False)

    g = group_sum(B, a.group_field, [f'buildings_{y}' for y in years])
    added = g[f'buildings_{y1}'] - g[f'buildings_{y0}']
    t = pd.DataFrame({
        f'buildings_{y0}': g[f'buildings_{y0}'], f'buildings_{y1}': g[f'buildings_{y1}'],
        'added': added, 'growth_pct_pa': cagr(g[f'buildings_{y0}'], g[f'buildings_{y1}'], n),
        'share_of_added_pct': added / added['All areas'] * 100,
    })
    t.round(3).to_csv(os.path.join(out, 'counts_by_group.csv'))
    yr = g.copy(); yr.columns = years
    yr.round(0).to_csv(os.path.join(out, 'counts_by_group_yearly.csv'))
    print('Buildings by group\n', t.round(2).to_string(), '\n')
    low = r[r.min_coverage < 0.9]
    if len(low):
        print(f'{len(low)} areas have under 90% data coverage in at least one year (see counts_by_area.csv)\n')


def detail_metrics(d, y0, y1):
    m = pd.DataFrame(index=d.index)
    for y in (y0, y1):
        b = d[f'built_m2_{y}'].replace(0, np.nan)
        m[f'built_km2_{y}'] = d[f'built_m2_{y}'] / 1e6
        m[f'buildings_{y}'] = d[f'buildings_{y}']
        m[f'mean_height_m_{y}'] = d[f'volume_m3_{y}'] / b
        m[f'tall_share_pct_{y}'] = d[f'tall_m2_{y}'] / b * 100
    m['built_growth_pct_pa'] = cagr(d[f'built_m2_{y0}'], d[f'built_m2_{y1}'], y1 - y0)
    m['building_growth_pct_pa'] = cagr(d[f'buildings_{y0}'], d[f'buildings_{y1}'], y1 - y0)
    nc = [c for c in d if c.startswith('new_m2_')]
    if nc:
        m['new_km2'] = d[nc[0]] / 1e6
        m['lost_km2'] = d[nc[0].replace('new_', 'lost_')] / 1e6
    return m


def detail(S, a, out):
    m = pd.concat([S[[a.id_field, a.group_field]], detail_metrics(S, a.y0, a.y1)], axis=1)
    m.round(4).to_csv(os.path.join(out, 'detail_by_area.csv'), index=False)
    sums = [c for c in S.columns if c not in (a.id_field, a.group_field) and S[c].dtype.kind in 'fi']
    g = group_sum(S, a.group_field, sums)
    gm = detail_metrics(g, a.y0, a.y1)
    gm.round(3).to_csv(os.path.join(out, 'detail_by_group.csv'))
    print('Built area and height by group\n',
          gm[[f'built_km2_{a.y0}', f'built_km2_{a.y1}', 'built_growth_pct_pa', 'building_growth_pct_pa',
              f'mean_height_m_{a.y0}', f'mean_height_m_{a.y1}']].round(2).to_string(), '\n')


def settlement(St, a, out):
    y0, y1 = a.y0, a.y1
    cols = [f'bld_{c}_{y}' for c in CLASSES for y in (y0, y1)]
    if not all(c in St for c in cols):
        return
    g = group_sum(St, a.group_field, cols)
    add = pd.DataFrame({c: g[f'bld_{c}_{y1}'] - g[f'bld_{c}_{y0}'] for c in CLASSES})
    sh = add.div(add.sum(axis=1), axis=0) * 100
    sh.columns = [f'share_of_added_pct_{c}' for c in CLASSES]
    for c in CLASSES:
        sh[f'growth_pct_pa_{c}'] = cagr(g[f'bld_{c}_{y0}'], g[f'bld_{c}_{y1}'], y1 - y0)
    sh.round(3).to_csv(os.path.join(out, 'settlement_by_group.csv'))
    print('Share of new buildings by settlement type, %\n', sh.iloc[:, :4].round(1).to_string(), '\n')


def context(L, P, B, a, out):
    y0, y1 = a.y0, a.y1
    t = pd.DataFrame()
    if B is not None:
        bg = group_sum(B, a.group_field, [f'buildings_{y0}', f'buildings_{y1}'])
        t['building_growth_pct_pa'] = cagr(bg[f'buildings_{y0}'], bg[f'buildings_{y1}'], y1 - y0)
    if P is not None:
        pg = group_sum(P, a.group_field, ['pop_2015', 'pop_2020', 'pop_2025'])
        t['pop_2025'] = pg.pop_2025
        t['pop_growth_pct_pa_2015_25'] = cagr(pg.pop_2015, pg.pop_2025, 10)
        if B is not None:
            # population interpolated geometrically to the two building years
            def pop_at(y):
                if y <= 2020:
                    return pg.pop_2015 * (pg.pop_2020 / pg.pop_2015) ** ((y - 2015) / 5)
                return pg.pop_2020 * (pg.pop_2025 / pg.pop_2020) ** ((y - 2020) / 5)
            t['new_buildings_per_new_resident'] = (bg[f'buildings_{y1}'] - bg[f'buildings_{y0}']) / (pop_at(y1) - pop_at(y0))
            t['new_buildings_per_1000_people_2020'] = (bg[f'buildings_{y1}'] - bg[f'buildings_{y0}']) / pg.pop_2020 * 1000
    if L is not None:
        lc = [c for c in L if c.startswith('lights_')]
        lg = group_sum(L, a.group_field, lc)
        if f'lights_{y0}' in lg and f'lights_{y1}' in lg:
            t['lights_growth_pct_pa'] = cagr(lg[f'lights_{y0}'], lg[f'lights_{y1}'], y1 - y0)
        if P is not None and 'lights_2020' in lg:
            pp = lg.lights_2020 / pg.pop_2020
            t['lights_per_person_2020_all_areas_1'] = pp / pp['All areas']
    if len(t.columns):
        t.round(3).to_csv(os.path.join(out, 'population_lights_buildings_by_group.csv'))
        print('Population, buildings and lights\n', t.round(2).to_string(), '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', default='results')
    ap.add_argument('--id-field', default='id')
    ap.add_argument('--group-field', default='group')
    ap.add_argument('--y0', type=int, default=2016)
    ap.add_argument('--y1', type=int, default=2023)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    B = first(a.data, 'ob_counts_*.csv')
    S = first(a.data, 'ob_detail_*.csv')
    St = first(a.data, 'ctx_buildings_by_settlement*.csv')
    L = first(a.data, 'ctx_night_lights*.csv')
    P = first(a.data, 'ctx_population*.csv')
    for df in (B, S, St, L, P):
        if df is not None and a.group_field not in df:
            df[a.group_field] = 'all'
    if B is not None:
        counts(B, a, a.out)
    if S is not None:
        detail(S, a, a.out)
    if St is not None:
        settlement(St, a, a.out)
    context(L, P, B, a, a.out)
    print('results written to', a.out)


if __name__ == '__main__':
    main()
