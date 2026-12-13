#!/usr/bin/env python3
"""Turn data/nfprc_regions.geojson.zip into a zipped shapefile for upload to Earth Engine.

Earth Engine's Code Editor takes shapefiles (Assets > New > Shape files), not GeoJSON.

Usage:
  python regions_to_shapefile.py data/nfprc_regions.geojson.zip --out nfprc_regions
Writes nfprc_regions.zip (shp, shx, dbf, prj, cpg). Needs geopandas.
"""
import argparse, glob, os, zipfile

import geopandas as gpd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--out', default='nfprc_regions')
    a = ap.parse_args()
    src = f'zip://{a.src}!nfprc_regions.geojson' if a.src.endswith('.zip') else a.src
    g = gpd.read_file(src)
    print(g.kind.value_counts().to_dict())
    g[['rid', 'kind', 'name', 'state', 'grp', 'tier', 'geometry']].to_file(a.out + '.shp')
    with zipfile.ZipFile(a.out + '.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in glob.glob(a.out + '.*'):
            if not f.endswith('.zip'):
                z.write(f, os.path.basename(f))
    print('wrote', a.out + '.zip')


if __name__ == '__main__':
    main()
