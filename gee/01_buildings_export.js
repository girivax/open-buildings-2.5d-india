// NFPRC: Google Open Buildings 2.5D Temporal, India, 2016 to 2023 (part 1)
// This is the script as it was run in December 2026. Two exports:
//   A. Small areas (8 metro boxes, 10 city boxes, 120 sample boxes, 65 city cores and zones):
//      built area, buildings, built volume, tall built area, coverage, every year, at 10 m.
//   B. All 641 Census 2011 districts: building counts every year, at 100 m.
// Paste into https://code.earthengine.google.com, set ASSET, press Run, then RUN each task.
//
// Notes from the run
//   - Built area for every district at 10 m costs about 120 EECU-hours per year, beyond the
//     150-hour Community tier, so district built area was not exported. Built area for
//     India comes from the 120-box sample instead.
//   - A 4 m run of the small areas was started and cancelled to save quota. 10 m gives built
//     area about 5% below a 5 m grid, with the same growth rates.
//   - A 30 m grid was tried and dropped: it shifts built-area growth too much.
//   - Building counts do not depend on the grid: 100 m matched 10 m to within 0.5% on the
//     small areas, so districts use 100 m.
//
// Console checks before exporting: every year has tiles above zero, the image properties
// include inference_time_epoch_s, and 'Regions by kind' shows 641 districts.

// ---------- edit this line only ----------
var ASSET = 'projects/YOUR-PROJECT-ID/assets/nfprc_regions';
// -----------------------------------------

var FOLDER  = 'NFPRC_OpenBuildings';
var YEARS   = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023];
var SCALE_S = 10;    // metres, small areas
var SCALE_C = 100;   // metres, district building counts
var PRES    = 0.5;   // a cell counts as built when building presence is at least 0.5
var TALL_M  = 9;     // "tall" = built cell with height of at least 9 m (about three floors)

var regions = ee.FeatureCollection(ASSET);
var col = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');

// Native pixel size, used to turn fractional counts into building numbers
var nat = col.first().select('building_fractional_count').projection().nominalScale();
print('Native pixel size (m):', nat);
print('Image properties (check inference_time_epoch_s is listed):', col.first().propertyNames());
print('Regions by kind:', regions.aggregate_histogram('kind'));

function yearFilter(y) {
  return ee.Filter.and(
    ee.Filter.gte('inference_time_epoch_s', ee.Date.fromYMD(y, 1, 1).millis().divide(1000)),
    ee.Filter.lt('inference_time_epoch_s', ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000)));
}
function yearImage(y) { return col.filter(yearFilter(y)).mosaic(); }
YEARS.forEach(function (y) { print('Tiles for ' + y + ':', col.filter(yearFilter(y)).size()); });

var area = ee.Image.pixelArea();

// Five bands per year, in m2, m3 or building numbers (summed over each region)
function yearBands(y) {
  var im = yearImage(y);
  var p = im.select('building_presence');
  var h = im.select('building_height');
  var fc = im.select('building_fractional_count');
  var built = p.gte(PRES);
  var s = '_' + y;
  return ee.Image.cat([
    built.multiply(area).rename('built_m2' + s),
    fc.multiply(area).divide(nat.pow(2)).rename('buildings' + s),
    h.multiply(built).multiply(area).rename('volume_m3' + s),
    built.and(h.gte(TALL_M)).multiply(area).rename('tall_m2' + s),
    area.updateMask(p.mask()).rename('covered_m2' + s)
  ]);
}

// Change between 2016 and 2023
var p16 = yearImage(2016).select('building_presence');
var p23 = yearImage(2023).select('building_presence');
var change = ee.Image.cat([
  p23.gte(PRES).and(p16.lt(PRES)).multiply(area).rename('new_m2_2016_2023'),
  p16.gte(PRES).and(p23.lt(PRES)).multiply(area).rename('lost_m2_2016_2023')
]);

// Building count and coverage only (grid-independent, so cheap at 100 m)
function countBands(y) {
  var im = yearImage(y);
  return ee.Image.cat([
    im.select('building_fractional_count').multiply(area).divide(nat.pow(2)).rename('buildings_' + y),
    area.updateMask(im.select('building_presence').mask()).rename('covered_m2_' + y)
  ]);
}

var ID = ['rid', 'kind', 'name', 'state', 'grp', 'tier'];
function exportTable(fc, img, scale, desc) {
  var out = img.reduceRegions({collection: fc, reducer: ee.Reducer.sum(), scale: scale, tileScale: 16});
  Export.table.toDrive({
    collection: out, description: desc, folder: FOLDER, fileNamePrefix: desc,
    fileFormat: 'CSV', selectors: ID.concat(img.bandNames().getInfo())
  });
}

var districts = regions.filter(ee.Filter.eq('kind', 'district'));
var small = regions.filter(ee.Filter.neq('kind', 'district'));

// A. Small areas, all measures, every year, at 10 m
exportTable(small, ee.Image.cat(YEARS.map(yearBands)).addBands(change), SCALE_S, 'ob_small_areas_10m');

// B. Districts, building counts every year, at 100 m; plus the same for the small areas as a check
var counts = ee.Image.cat(YEARS.map(countBands));
exportTable(districts, counts, SCALE_C, 'ob_districts_buildings_100m');
exportTable(small, counts, SCALE_C, 'ob_small_areas_buildings_100m');

// Quick visual check
Map.setCenter(77.21, 28.63, 12);
Map.addLayer(p23.gte(PRES).selfMask(), {palette: ['red']}, 'Built 2023');
Map.addLayer(p16.gte(PRES).selfMask(), {palette: ['yellow']}, 'Built 2016');
Map.addLayer(regions.style({color: 'white', fillColor: '00000000', width: 1}), {}, 'Regions');
