# Open Buildings 2.5D Temporal: built-area change in India, 2016–2023

This is the pipeline NFPRC used to measure building growth in Indian districts and cities with Google's Open Buildings 2.5D Temporal dataset (`GOOGLE/Research/open-buildings-temporal/v1`). The dataset gives a yearly estimate (2016–2023) of building presence, fractional building count and building height, at an effective resolution of about 4 m, for South and South-East Asia and Africa.

It was built for the Tier 2 and Tier 3 cities growth work, where it supplied the building-level rows of the growth comparison against GHSL (GHS-BUILT-S R2023A).

## What it measures

For every region and year:

| Measure | Definition |
|---|---|
| Built area | Area of cells where `building_presence` ≥ 0.5 |
| Buildings | Sum of `building_fractional_count`, rescaled from native pixels |
| Built volume | Built area × `building_height`; volume ÷ built area gives mean height |
| Tall built area | Built cells with height ≥ 9 m (about three floors) |
| Covered area | Area with data, to flag gaps from cloud or missing imagery |
| New / lost built area | Cells built in 2023 and not in 2016, and the reverse |

## Regions

`python/build_regions.py` writes one shapefile holding:

- all 641 Census 2011 districts, tagged with their district group;
- 30 km boxes round eight metros and ten study cities (Coimbatore, Indore, Jaipur, Lucknow, Patna, Nashik, Sikar, Haldwani, Thanjavur, Tirupati);
- 10 km boxes round the 120 national sample points (stratified by district group);
- a core circle and a city-plus-fringe circle for each of the 65 cities.

Boxes are squares in the local UTM zone, snapped to a 5 m grid.

## Steps

1. **Build the regions file.**
   ```
   pip install -r requirements.txt
   python python/build_regions.py --districts census2011_districts_with_groups.geojson \
       --sample national_sample_points_120.csv --zones city_scaled_zones_2000_2020.csv
   ```
   The three input files are not in this repository. Their required columns are listed at the top of the script.
2. **Upload it to Earth Engine.** In the Code Editor, go to Assets → New → Shape files, upload `nfprc_regions.zip`, and copy the asset path.
3. **Run `gee/india_regions_export.js`.** Paste it in, set `ASSET`, press Run and check the Console: every year should have tiles, the image properties should include `inference_time_epoch_s`, and 641 districts should be listed.
4. **Start the exports.** There are 11 tasks: one per year for the districts (at 10 m), one district change task, and the small areas at 4 m and 10 m. Run the small-area tasks first and note their EECU-hours; the Community tier allows 150. The CSVs go to the Drive folder `NFPRC_OpenBuildings`.
5. **Summarise.**
   ```
   python python/summarise_exports.py --small ob_small_areas_4m.csv --out summary_small.csv
   python python/summarise_exports.py --districts-dir ./csvs --out summary_districts.csv
   ```
   Each run writes a per-region file and a `_by_group` file with built area, annual growth, buildings, mean height, tall share, new and lost area, and coverage.

### One city at full detail

`gee/city_export_geotiff.js` exports a 30 km box round one city as a 5 m GeoTIFF with presence, height and count for 2016 and 2023. `python/city_geotiff_summary.py` reads it and reports built area, growth, buildings, height and the share of new building beyond set distances from the centre. For cities east of 78° E, change the export CRS to `EPSG:32644`.

## Method notes

- Presence is the model's confidence, not a certainty. The 0.5 cut-off is applied the same way in every year.
- Districts are measured on a 10 m grid to keep the all-India run manageable. The small areas are measured at both 4 m and 10 m so the effect of the coarser grid can be estimated and adjusted.
- Years are selected by each image's `inference_time_epoch_s`.
- Early years can be thin where imagery was cloudy, so check coverage before comparing regions.
- In the published chart, the India sample was 117 of the 120 boxes (three had no data), weighted by each group's share of 2020 built-up land, with a 95% bootstrap interval.

## Sources

- Google Research, Open Buildings 2.5D Temporal Dataset (CC BY 4.0): https://sites.research.google/gr/open-buildings/temporal
- European Commission, Joint Research Centre, GHS-BUILT-S R2023A (for the comparison series)
- Census of India 2011, district boundaries and population

NFPRC computation.

## Licence

The code is released under the MIT licence (see `LICENSE`). The Open Buildings data is Google's, under CC BY 4.0, and needs attribution wherever it is used.
