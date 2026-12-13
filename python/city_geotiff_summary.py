#!/usr/bin/env python3
"""Built area, buildings and height for one city from gee/city_export_geotiff.js output.

The GeoTIFF has six bands at 5 m: presence_2016, height_2016, count_2016,
presence_2023, height_2023, count_2023 (presence stored 0-100, count scaled by 1e6).
A cell counts as built where presence is at least 50 (that is, 0.5).

Usage:
  python city_geotiff_summary.py OpenBuildings_Coimbatore_2016_2023.tif [--rings 5 10 15]

Rings report the share of new built area (2016 to 2023) beyond each distance
from the box centre. Needs rasterio and numpy.
"""
import argparse

import numpy as np
import rasterio

PRES = 50


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tif')
    ap.add_argument('--rings', type=float, nargs='*', default=[5, 10])
    a = ap.parse_args()

    with rasterio.open(a.tif) as src:
        names = list(src.descriptions)
        bands = {n: src.read(i + 1) for i, n in enumerate(names)}
        px = abs(src.transform.a) * abs(src.transform.e)
        h, w = src.height, src.width
        res = abs(src.transform.a)

    out = {}
    built = {}
    for y in (2016, 2023):
        b = bands[f'presence_{y}'] >= PRES
        built[y] = b
        out[f'built_km2_{y}'] = b.sum() * px / 1e6
        out[f'buildings_{y}'] = bands[f'count_{y}'].astype(np.float64).sum() / 1e6
        hts = bands[f'height_{y}'][b]
        out[f'mean_height_m_{y}'] = float(hts.mean()) if hts.size else float('nan')
        out[f'tall_share_pct_{y}'] = float((hts >= 9).mean() * 100) if hts.size else float('nan')
    out['growth_pct_pa'] = ((out['built_km2_2023'] / out['built_km2_2016']) ** (1 / 7) - 1) * 100
    new = built[2023] & ~built[2016]
    out['new_km2'] = new.sum() * px / 1e6
    yy, xx = np.mgrid[0:h, 0:w]
    dist_km = np.hypot((xx - w / 2) * res, (yy - h / 2) * res) / 1000
    for r in a.rings:
        out[f'new_share_beyond_{r:g}km_pct'] = new[dist_km > r].sum() / max(new.sum(), 1) * 100

    for k, v in out.items():
        print(f'{k:28s} {v:,.2f}')


if __name__ == '__main__':
    main()
