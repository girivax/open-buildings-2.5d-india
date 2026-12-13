# Building growth from Google Open Buildings 2.5D Temporal

A small, reusable pipeline for measuring how much has been built, where and how tall, year by year from 2016 to 2023, for any set of areas you define: districts, wards, city boxes, rings round a town, or sample squares.

It uses Google's Open Buildings 2.5D Temporal dataset (`GOOGLE/Research/open-buildings-temporal/v1`), which estimates building presence, building count and building height every year at an effective resolution of about 4 m. The dataset covers South and South-East Asia, Africa and Latin America; check the dataset page for current coverage before you start.

Everything runs on Google Earth Engine's free non-commercial tier, plus a few Python scripts on your own machine.

## What you can get

For each of your areas, and totalled for any grouping you choose:

| Measure | Definition |
|---|---|
| Buildings | Sum of `building_fractional_count`, rescaled to building numbers |
| Built area | Area of cells where `building_presence` ≥ 0.5 |
| Mean height | Built volume (height × built area) ÷ built area |
| Tall built area | Built cells at least 9 m high (about three floors) |
| New and lost built area | Cells built in the last year and not the first, and the reverse |
| Data coverage | Share of the area with data in each year |
| Settlement type | Buildings in urban centres, urban clusters, peri-urban and rural areas (GHSL degree of urbanisation, 2020) |
| Night-time lights | VIIRS annual radiance, 2016 onwards |
| Population | GHSL population grid, 2015, 2020 and 2025 (2025 is a projection) |

## Files

| Path | What it does |
|---|---|
| `python/make_regions.py` | Builds your areas file from a CSV of points (circles or squares) and/or your own polygons |
| `examples/cities.csv` | Example input: city cores, city-plus-fringe zones and 30 km boxes |
| `gee/01_buildings_export.js` | Building counts for all areas (100 m) and full measures for chosen areas (10 m), every year |
| `gee/02_settlement_lights_population.js` | Settlement type, night-time lights and population for the same areas |
| `gee/00_single_city_geotiff.js` | One area as a 5 m GeoTIFF for 2016 and 2023, for maps or pixel-level work |
| `python/summarise_exports.py` | Turns the exported CSVs into per-area and per-group tables |
| `python/city_geotiff_summary.py` | Summarises the single-area GeoTIFF, including new building by distance from the centre |

## Steps

1. **Set up Earth Engine.** Sign in at code.earthengine.google.com and register a Cloud project for non-commercial use (the Community tier is free and needs no billing).
2. **Install the Python packages:** `pip install -r requirements.txt`
3. **Define your areas.**
   - From points: copy `examples/cities.csv`, list your places with an `id`, a `group`, coordinates, `circle` or `box`, and a size in km (radius for circles, side for boxes), then run
     `python python/make_regions.py --points my_points.csv --out my_regions`
   - From your own boundaries:
     `python python/make_regions.py --polygons my_boundaries.geojson --id-field CODE --group-field GROUP --out my_regions`
   - Both can be combined in one run. Every `id` must be unique.
4. **Upload the areas.** In the Code Editor, go to Assets → New → Shape files, select `my_regions.zip`, and copy the asset path once it appears.
5. **Run the building export.** Paste `gee/01_buildings_export.js`, set `ASSET` (and `DETAIL_ASSET` if you want full measures for a smaller set), press Run, and check the Console: every year should show tiles over your areas and the image properties should include `inference_time_epoch_s`. Then press RUN on each task in the Tasks tab.
6. **Optionally run the context layers** with `gee/02_settlement_lights_population.js`, using the same asset.
7. **Summarise.** Download the CSVs from the Drive folder `OpenBuildings_exports` into one folder and run
   `python python/summarise_exports.py --data path/to/csvs --out results`

## Choosing the grid and staying within the free tier

- **Building counts do not depend on the grid.** At 100 m they matched 10 m to within about 0.5%, and they are cheap, so counts can be run for thousands of areas, such as every district in a country.
- **Built area does depend on the grid.** On a test of about 270 small areas in India, 10 m gave built area about 5% below a 5 m grid, with the same growth rates. A 30 m grid shifted growth rates noticeably and is not recommended.
- **Built area is the expensive part.** In that test, built area at 10 m for every district in India would have cost about 120 EECU-hours a year, against 150 hours a month on the Community tier. Keep the detail export to the areas you need, or to a sample of boxes.
- **Start small.** Run the cheapest tasks first, open each finished task to see the EECU-hours it used, and scale up from there.

## Caveats

- Presence is a model's confidence, not certainty. The 0.5 cut-off is applied the same way in every year; you can change it with `PRES`.
- Single-year changes can reflect updates to Google's imagery or model as well as construction. In India, growth jumped in 2017 and 2022 by similar amounts everywhere. Compare the first and last years rather than reading single years.
- Heights are modelled estimates. Use them for direction, such as whether areas are building up or out.
- VIIRS lights show a jump between 2016 and 2017 in many places that looks like a processing change. Growth from 2017 onwards is safer.
- GHSL population is partly modelled from built-up area, so it is not independent of the building data.
- Cloudy or remote areas can have gaps in some years. `summarise_exports.py` flags areas with under 90% coverage.

## Sources

- Google Research, Open Buildings 2.5D Temporal Dataset (CC BY 4.0): https://sites.research.google/gr/open-buildings/temporal
- European Commission, Joint Research Centre, GHSL P2023A: settlement model (SMOD) and population (POP)
- Earth Observation Group, Payne Institute, VIIRS Day/Night Band annual composites

## Licence

The code is released under the MIT licence (see `LICENSE`). The datasets belong to their publishers and carry their own terms; Open Buildings is CC BY 4.0 and must be credited to Google wherever it is used.
