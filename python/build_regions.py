#!/usr/bin/env python3
"""Build the regions shapefile (nfprc_regions.zip) that gee/india_regions_export.js reads.

Region kinds:
  district  every Census 2011 district, with its district group
  box30     30 km UTM squares round the 8 metros and the 10 study cities
  box10     10 km UTM squares round the national sample points
  core      circle of radius R_km round each city centre
  zone      city-plus-fringe circle of radius zone_radius_km

Inputs (paths given on the command line):
  --districts  GeoJSON of Census 2011 districts with columns censuscode, district, state, district_group
  --sample     CSV of sample points with columns id, lon, lat, state, group
  --zones      CSV of city zones with columns city, tier, lat, lon, R_km, zone_radius_km

Usage:
  python build_regions.py --districts census2011_districts_with_groups.geojson \
      --sample national_sample_points_120.csv --zones city_scaled_zones_2000_2020.csv --out nfprc_regions

Needs geopandas, pyproj and shapely.
"""
import argparse, glob, os, zipfile

import geopandas as gpd
import pandas as pd
import pyproj
from shapely.geometry import Point, box
from shapely.ops import transform

METROS = {'Delhi': (77.219, 28.632), 'Mumbai': (72.848, 19.018), 'Kolkata': (88.363, 22.567),
          'Chennai': (80.237, 13.067), 'Bengaluru': (77.594, 12.972), 'Hyderabad': (78.487, 17.385),
          'Ahmedabad': (72.587, 23.026), 'Pune': (73.856, 18.520)}
# name: (lon, lat, tier)
CITIES = {'Coimbatore': (76.956, 11.017, 2), 'Indore': (75.857, 22.719, 2), 'Jaipur': (75.787, 26.912, 2),
          'Lucknow': (80.946, 26.847, 2), 'Patna': (85.137, 25.594, 2), 'Nashik': (73.790, 19.998, 2),
          'Sikar': (75.140, 27.610, 3), 'Haldwani': (79.513, 29.219, 3), 'Thanjavur': (79.138, 10.787, 3),
          'Tirupati': (79.419, 13.628, 3)}


def utm_square(lon, lat, half_m):
    """Square of half-width half_m metres in the local UTM zone, snapped to the 5 m grid."""
    zone = int((lon + 180) // 6) + 1
    crs = f'EPSG:{32600 + zone}'
    fwd = pyproj.Transformer.from_crs(4326, crs, always_xy=True)
    back = pyproj.Transformer.from_crs(crs, 4326, always_xy=True)
    x, y = fwd.transform(lon, lat)
    x, y = round(x / 5) * 5, round(y / 5) * 5
    return transform(back.transform, box(x - half_m, y - half_m, x + half_m, y + half_m))


def circle(lon, lat, r_km):
    aeqd = pyproj.CRS(proj='aeqd', lat_0=lat, lon_0=lon, datum='WGS84')
    back = pyproj.Transformer.from_crs(aeqd, 4326, always_xy=True)
    return transform(back.transform, Point(0, 0).buffer(r_km * 1000, resolution=32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--districts', required=True)
    ap.add_argument('--sample', required=True)
    ap.add_argument('--zones', required=True)
    ap.add_argument('--out', default='nfprc_regions')
    a = ap.parse_args()

    rows = []
    g = gpd.read_file(a.districts)
    g['geometry'] = g.geometry.simplify(0.002, preserve_topology=True).make_valid()
    for r in g.itertuples():
        rows.append(dict(rid=f'D{r.censuscode}', kind='district', name=str(r.district)[:60],
                         state=str(r.state)[:40], grp=r.district_group, tier=0, geometry=r.geometry))
    for k, (lo, la) in METROS.items():
        rows.append(dict(rid='M_' + k, kind='box30', name=k, state='', grp='Metro', tier=1,
                         geometry=utm_square(lo, la, 15000)))
    for k, (lo, la, t) in CITIES.items():
        rows.append(dict(rid='C_' + k, kind='box30', name=k, state='', grp=f'Tier {t} city', tier=t,
                         geometry=utm_square(lo, la, 15000)))
    for r in pd.read_csv(a.sample).itertuples():
        rows.append(dict(rid=r.id, kind='box10', name=r.id, state=str(r.state), grp=r.group, tier=0,
                         geometry=utm_square(r.lon, r.lat, 5000)))
    for r in pd.read_csv(a.zones).itertuples():
        key = r.city.replace(' ', '_')
        rows.append(dict(rid='K_' + key, kind='core', name=r.city, state='', grp=f'Tier {r.tier}',
                         tier=r.tier, geometry=circle(r.lon, r.lat, r.R_km)))
        rows.append(dict(rid='Z_' + key, kind='zone', name=r.city, state='', grp=f'Tier {r.tier}',
                         tier=r.tier, geometry=circle(r.lon, r.lat, r.zone_radius_km)))

    R = gpd.GeoDataFrame(rows, crs=4326)
    print(R.kind.value_counts().to_dict(), 'all valid:', bool(R.geometry.is_valid.all()))
    R.to_file(a.out + '.shp')
    with zipfile.ZipFile(a.out + '.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in glob.glob(a.out + '.*'):
            if not f.endswith('.zip'):
                z.write(f, os.path.basename(f))
    print(f'{a.out}.zip', round(os.path.getsize(a.out + '.zip') / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
