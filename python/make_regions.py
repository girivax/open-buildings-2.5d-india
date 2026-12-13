#!/usr/bin/env python3
"""Build the areas file (a zipped shapefile) for upload to Earth Engine.

Two sources, which can be combined:

1. Points from a CSV, each turned into a circle or a square:
     id,group,lon,lat,shape,size_km
     Indore_core,city core,75.857,22.719,circle,5     # circle of radius 5 km
     Jaipur_box,30 km box,75.787,26.912,box,30        # square 30 km on a side
   Squares are drawn in the local UTM zone; circles are true circles on the ground.

2. Your own polygons (districts, wards, any boundaries) from any file geopandas reads:
     --polygons districts.geojson --id-field district_code --group-field my_group

Usage:
  python make_regions.py --points examples/cities.csv --out my_regions
  python make_regions.py --polygons districts.shp --id-field code --group-field region --out my_regions
Then upload my_regions.zip in the Code Editor: Assets > New > Shape files.

Output columns: id, group, geometry. Needs geopandas, pyproj and shapely.
"""
import argparse, glob, os, zipfile

import geopandas as gpd
import pandas as pd
import pyproj
from shapely.geometry import Point, box
from shapely.ops import transform


def utm_square(lon, lat, side_km):
    zone = int((lon + 180) // 6) + 1
    crs = f'EPSG:{(32600 if lat >= 0 else 32700) + zone}'
    fwd = pyproj.Transformer.from_crs(4326, crs, always_xy=True)
    back = pyproj.Transformer.from_crs(crs, 4326, always_xy=True)
    x, y = fwd.transform(lon, lat)
    h = side_km * 500
    return transform(back.transform, box(x - h, y - h, x + h, y + h))


def circle(lon, lat, r_km):
    aeqd = pyproj.CRS(proj='aeqd', lat_0=lat, lon_0=lon, datum='WGS84')
    back = pyproj.Transformer.from_crs(aeqd, 4326, always_xy=True)
    return transform(back.transform, Point(0, 0).buffer(r_km * 1000, resolution=64))


def from_points(path):
    rows = []
    for r in pd.read_csv(path).itertuples():
        shape = str(getattr(r, 'shape', 'circle')).lower()
        geom = utm_square(r.lon, r.lat, r.size_km) if shape == 'box' else circle(r.lon, r.lat, r.size_km)
        rows.append(dict(id=str(r.id), group=str(getattr(r, 'group', '')), geometry=geom))
    return gpd.GeoDataFrame(rows, crs=4326)


def from_polygons(path, id_field, group_field, simplify):
    g = gpd.read_file(path).to_crs(4326)
    out = gpd.GeoDataFrame({
        'id': g[id_field].astype(str),
        'group': g[group_field].astype(str) if group_field else '',
        'geometry': g.geometry,
    }, crs=4326)
    if simplify:
        out['geometry'] = out.geometry.simplify(simplify, preserve_topology=True)
    out['geometry'] = out.geometry.make_valid()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--points', help='CSV with id, group, lon, lat, shape (circle or box), size_km')
    ap.add_argument('--polygons', help='any polygon file readable by geopandas')
    ap.add_argument('--id-field', default='id')
    ap.add_argument('--group-field', default=None)
    ap.add_argument('--simplify', type=float, default=0.002,
                    help='polygon simplification in degrees (0.002 is about 200 m); 0 to keep as is')
    ap.add_argument('--out', default='my_regions')
    a = ap.parse_args()
    parts = []
    if a.points:
        parts.append(from_points(a.points))
    if a.polygons:
        parts.append(from_polygons(a.polygons, a.id_field, a.group_field, a.simplify))
    if not parts:
        ap.error('give --points, --polygons or both')
    R = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
    if R['id'].duplicated().any():
        raise SystemExit('ids must be unique: ' + ', '.join(R.loc[R['id'].duplicated(), 'id'][:5]))
    print(len(R), 'areas;', R.groupby('group').size().to_dict())
    R.to_file(a.out + '.shp')
    with zipfile.ZipFile(a.out + '.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in glob.glob(a.out + '.*'):
            if not f.endswith('.zip'):
                z.write(f, os.path.basename(f))
    print('wrote', a.out + '.zip')


if __name__ == '__main__':
    main()
