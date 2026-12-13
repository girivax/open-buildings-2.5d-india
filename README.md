# Open Buildings 2.5D Temporal: building growth in India, 2016–2023

This is the pipeline NFPRC used to measure building growth across Indian districts and cities with Google's Open Buildings 2.5D Temporal dataset (`GOOGLE/Research/open-buildings-temporal/v1`). The dataset gives a yearly estimate (2016–2023) of building presence, fractional building count and building height at an effective resolution of about 4 m.

It was built for NFPRC's work on Tier 2 and Tier 3 cities, and the scripts here are the versions that were run in December 2026 on the Earth Engine Community tier.

## Repository

| Path | What it does |
|---|---|
| `data/nfprc_regions.geojson.zip` | The 909 regions used: 641 Census 2011 districts with their district group, 18 city boxes, 120 sample boxes, and a core and a city-plus-fringe zone for each of 65 cities |
| `gee/01_buildings_export.js` | Built area, buildings, height and tall area for the small areas at 10 m; building counts for every district at 100 m |
| `gee/02_settlement_lights_population.js` | Buildings by settlement type, night-time lights and population, for districts and city zones |
| `gee/00_single_city_geotiff.js` | One city, 2016 and 2023, as a 5 m GeoTIFF |
| `python/summarise_exports.py` | Turns the exported CSVs into the group tables used in the report |
| `python/city_geotiff_summary.py` | Summarises the single-city GeoTIFF |
| `python/regions_to_shapefile.py` | Converts the regions file to a zipped shapefile for upload to Earth Engine |
| `python/build_regions.py` | How the regions file was first built (its source files are not included; use `data/` instead) |

## Regions and groups

Districts are Census 2011 districts in six groups: Tier 1 (metro districts), Next to metros, Tier 2, Tier 3, Other urbanised and Mostly rural. The small areas are:

- `box30`: 30 km UTM squares round eight metros and ten study cities;
- `box10`: 10 km squares round 120 sample points, stratified by district group;
- `core` and `zone`: circles round each of 65 cities, the zone covering the city and its fringe.

## Running it

1. `pip install -r requirements.txt`
2. `python python/regions_to_shapefile.py data/nfprc_regions.geojson.zip` writes `nfprc_regions.zip`.
3. In the Earth Engine Code Editor, go to Assets → New → Shape files, upload `nfprc_regions.zip` and copy the asset path.
4. Paste `gee/01_buildings_export.js`, set `ASSET`, press Run and check the Console (every year has tiles, the image properties include `inference_time_epoch_s`, and 641 districts are listed). Start the three tasks in the Tasks tab.
5. Do the same with `gee/02_settlement_lights_population.js` (four tasks).
6. Download the CSVs from the Drive folder `NFPRC_OpenBuildings` into one folder and run
   `python python/summarise_exports.py --data path/to/csvs --out results`.

## Measures

| Measure | Definition |
|---|---|
| Built area | Area of cells where `building_presence` ≥ 0.5 |
| Buildings | Sum of `building_fractional_count`, rescaled from native pixels |
| Mean height | Built volume (height × built area) ÷ built area |
| Tall built area | Built cells with height ≥ 9 m (about three floors) |
| New / lost built area | Cells built in 2023 and not in 2016, and the reverse |
| Settlement type | GHSL degree of urbanisation, 2020: urban centre, urban cluster, peri-urban, rural |
| Night-time lights | VIIRS annual average radiance × area (V21 and V22 merged), 2016–2025 |
| Population | GHSL population grid, 2015, 2020 and 2025 (2025 is a projection) |

## Method notes

- Building counts for every district are a full count. Built area for every district at 10 m would cost about 120 EECU-hours a year, beyond the 150-hour Community tier, so built area comes from the small areas only.
- A 4 m run of the small areas was started and cancelled to save quota. On the small areas, 10 m gives built area about 5% below a 5 m grid, with the same growth rates. A 30 m grid was tried and dropped because it shifts built-area growth.
- Building counts do not depend on the grid: 100 m matched 10 m to within 0.5% on the small areas.
- Presence is the model's confidence. The 0.5 cut-off is applied the same way in every year.
- Year-to-year growth jumps in 2017 and 2022 by similar amounts in every group, which points to changes in Google's imagery or model. Use 2016–2023 totals rather than single years.
- Night-time lights rise 19% to 29% between 2016 and 2017 in most groups, which looks like a processing change; growth from 2017 is the safer figure.
- GHSL population is partly modelled from built-up area, so use it for direction rather than precise per-person figures.
- 17 districts, mostly in the north-east, have under 90% data coverage in some years.

## Sources

- Google Research, Open Buildings 2.5D Temporal Dataset (CC BY 4.0): https://sites.research.google/gr/open-buildings/temporal
- European Commission, Joint Research Centre, GHSL P2023A: settlement model (SMOD) and population (POP)
- Earth Observation Group, Payne Institute, VIIRS Day/Night Band annual composites
- Census of India 2011, district boundaries

NFPRC computation.

## Licence

The code is released under the MIT licence (see `LICENSE`). The data in `data/` is derived from Census 2011 boundaries and NFPRC's district grouping. The Open Buildings data is Google's, under CC BY 4.0, and needs attribution wherever it is used.
