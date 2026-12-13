#!/usr/bin/env python3
"""Summarise the CSVs written by gee/01_buildings_export.js and gee/02_settlement_lights_population.js.

Put the exported CSVs in one folder and run:
  python summarise_exports.py --data path/to/csvs --out results

Files read (any that are missing are skipped):
  ob_districts_buildings_100m.csv            building counts per district, 2016-2023
  ob_small_areas_10m.csv                     built area, buildings, volume, tall area for small areas
  p2_districts_buildings_by_settlement.csv   buildings by GHSL settlement type, 2016 and 2023
  p2_districts_night_lights.csv              VIIRS lights, 2016-2025
  p2_districts_population.csv                GHSL population, 2015 / 2020 / 2025

Files written to --out:
  buildings_by_group.csv          full district count: buildings 2016 and 2023, growth, share of new
  buildings_by_group_yearly.csv   building count by group for each year
  small_areas_by_region.csv       per box, core and zone: built area, growth, height, tall share
  city_zones_by_tier.csv          65 cities: core and zone built area and building growth, height
  new_buildings_by_settlement.csv share of new buildings by settlement type, per group
  population_lights_buildings.csv population, buildings and lights per group
"""
import argparse, os

import numpy as np
import pandas as pd

GROUPS = ['Tier 1', 'Next to metros', 'Tier 2', 'Tier 3', 'Other urbanised', 'Mostly rural']
Y0, Y1 = 2016, 2023
CLASSES = ['centre', 'cluster', 'periurban', 'rural']


def cagr(a, b, years):
    return ((b / a.replace(0, np.nan)) ** (1 / years) - 1) * 100


def with_india(df):
    df = df.reindex([g for g in GROUPS if g in df.index])
    df.loc['India'] = df.sum()
    return df


def read(folder, name):
    p = os.path.join(folder, name)
    return pd.read_csv(p) if os.path.exists(p) else None


def district_counts(B, P, out):
    years = sorted(int(c.split('_')[1]) for c in B.columns if c.startswith('buildings_'))
    g = with_india(B.groupby('grp')[[f'buildings_{y}' for y in years]].sum())
    added = g[f'buildings_{Y1}'] - g[f'buildings_{Y0}']
    t = pd.DataFrame({
        'buildings_2016_m': g[f'buildings_{Y0}'] / 1e6,
        'buildings_2023_m': g[f'buildings_{Y1}'] / 1e6,
        'added_m': added / 1e6,
        'growth_pct_pa': cagr(g[f'buildings_{Y0}'], g[f'buildings_{Y1}'], Y1 - Y0),
        'share_of_new_pct': added / added['India'] * 100,
    })
    if P is not None:
        pg = with_india(P.groupby('grp')[['pop_2020']].sum())
        t['share_of_pop_2020_pct'] = pg.pop_2020 / pg.pop_2020['India'] * 100
        t['added_per_1000_people_2020'] = added / pg.pop_2020 * 1000
    t.round(3).to_csv(os.path.join(out, 'buildings_by_group.csv'))
    yr = g.copy(); yr.columns = years
    (yr / 1e6).round(3).to_csv(os.path.join(out, 'buildings_by_group_yearly.csv'))
    print('Buildings by district group (full count)\n', t.round(2).to_string(), '\n')
    return t


def small_areas(S, out):
    r = S[['rid', 'kind', 'name', 'grp', 'tier']].copy()
    for y in (Y0, Y1):
        b = S[f'built_m2_{y}'].replace(0, np.nan)
        r[f'built_km2_{y}'] = S[f'built_m2_{y}'] / 1e6
        r[f'buildings_{y}'] = S[f'buildings_{y}']
        r[f'mean_height_m_{y}'] = S[f'volume_m3_{y}'] / b
        r[f'tall_share_pct_{y}'] = S[f'tall_m2_{y}'] / b * 100
        r[f'coverage_{y}'] = S[f'covered_m2_{y}'] / S[[c for c in S if c.startswith('covered_m2_')]].max(axis=1)
    r['built_growth_pct_pa'] = cagr(S[f'built_m2_{Y0}'], S[f'built_m2_{Y1}'], Y1 - Y0)
    r['building_growth_pct_pa'] = cagr(S[f'buildings_{Y0}'], S[f'buildings_{Y1}'], Y1 - Y0)
    r['new_km2'] = S['new_m2_2016_2023'] / 1e6
    r.round(4).to_csv(os.path.join(out, 'small_areas_by_region.csv'), index=False)

    # 65 cities: core (city) and zone (city plus fringe); fringe = zone minus core
    Z = S[S.kind.isin(['core', 'zone'])]
    if len(Z):
        cols = [f'built_m2_{Y0}', f'built_m2_{Y1}', f'buildings_{Y0}', f'buildings_{Y1}',
                f'volume_m3_{Y0}', f'volume_m3_{Y1}']
        k = Z[Z.kind == 'core'].groupby('grp')[cols].sum()
        z = Z[Z.kind == 'zone'].groupby('grp')[cols].sum()
        f = z - k
        t = pd.DataFrame({
            'zone_built_growth_pct_pa': cagr(z[cols[0]], z[cols[1]], 7),
            'zone_building_growth_pct_pa': cagr(z[cols[2]], z[cols[3]], 7),
            'core_built_growth_pct_pa': cagr(k[cols[0]], k[cols[1]], 7),
            'fringe_built_growth_pct_pa': cagr(f[cols[0]], f[cols[1]], 7),
            'fringe_share_of_new_built_pct': (f[cols[1]] - f[cols[0]]) / (z[cols[1]] - z[cols[0]]) * 100,
            'mean_height_m_2016': z[cols[4]] / z[cols[0]],
            'mean_height_m_2023': z[cols[5]] / z[cols[1]],
        })
        t.round(3).to_csv(os.path.join(out, 'city_zones_by_tier.csv'))
        print('65 cities, city core and fringe (10 m)\n', t.round(2).to_string(), '\n')


def part2(St, L, P, B, out):
    if St is not None:
        g = with_india(St.groupby('grp')[[f'bld_{c}_{y}' for c in CLASSES for y in (Y0, Y1)]].sum())
        add = pd.DataFrame({c: g[f'bld_{c}_{Y1}'] - g[f'bld_{c}_{Y0}'] for c in CLASSES})
        sh = add.div(add.sum(axis=1), axis=0) * 100
        sh['added_m'] = add.sum(axis=1) / 1e6
        for c in CLASSES:
            sh[f'growth_pct_pa_{c}'] = cagr(g[f'bld_{c}_{Y0}'], g[f'bld_{c}_{Y1}'], 7)
        sh.round(3).to_csv(os.path.join(out, 'new_buildings_by_settlement.csv'))
        print('Share of new buildings by settlement type, %\n', sh[CLASSES + ['added_m']].round(1).to_string(), '\n')
    if L is not None and P is not None and B is not None:
        lg = with_india(L.groupby('grp')[[c for c in L if c.startswith('lights_')]].sum())
        pg = with_india(P.groupby('grp')[['pop_2015', 'pop_2020', 'pop_2025']].sum())
        bg = with_india(B.groupby('grp')[[f'buildings_{Y0}', f'buildings_{Y1}']].sum())
        # population interpolated geometrically to 2016 and 2023
        p16 = pg.pop_2015 * (pg.pop_2020 / pg.pop_2015) ** 0.2
        p23 = pg.pop_2020 * (pg.pop_2025 / pg.pop_2020) ** 0.6
        M = pd.DataFrame({
            'pop_2025_m': pg.pop_2025 / 1e6,
            'pop_growth_pct_pa_2015_25': cagr(pg.pop_2015, pg.pop_2025, 10),
            'building_growth_pct_pa_2016_23': cagr(bg[f'buildings_{Y0}'], bg[f'buildings_{Y1}'], 7),
            'new_buildings_per_new_resident': (bg[f'buildings_{Y1}'] - bg[f'buildings_{Y0}']) / (p23 - p16),
            'lights_growth_pct_pa_2016_23': cagr(lg.lights_2016, lg.lights_2023, 7),
            'lights_growth_pct_pa_2017_23': cagr(lg.lights_2017, lg.lights_2023, 6),
            'lights_per_person_2023_india_1': (lg.lights_2023 / p23) / (lg.lights_2023['India'] / p23['India']),
        })
        M.round(3).to_csv(os.path.join(out, 'population_lights_buildings.csv'))
        print('Population, buildings and lights\n', M.round(2).to_string(), '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', default='results')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    B = read(a.data, 'ob_districts_buildings_100m.csv')
    S = read(a.data, 'ob_small_areas_10m.csv')
    St = read(a.data, 'p2_districts_buildings_by_settlement.csv')
    L = read(a.data, 'p2_districts_night_lights.csv')
    P = read(a.data, 'p2_districts_population.csv')
    if B is not None:
        district_counts(B, P, a.out)
    if S is not None:
        small_areas(S, a.out)
    part2(St, L, P, B, a.out)
    print('results written to', a.out)


if __name__ == '__main__':
    main()
