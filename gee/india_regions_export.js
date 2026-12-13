// NFPRC: Google Open Buildings 2.5D Temporal, India, 2016 to 2023
// Built area, building count, built volume, tall built area and change, for
// every Census 2011 district plus the metro, city, sample and city-zone areas.
// Paste into https://code.earthengine.google.com, edit ASSET below, press Run,
// then press RUN on each task in the Tasks tab. CSVs go to Google Drive.
//
// Before starting exports, check the Console:
//   - "Tiles for 2016" ... "Tiles for 2023" are each above zero
//   - the image properties list includes inference_time_epoch_s
//   - "Regions by kind" shows 641 districts
// Run the two small-area tasks first and note their EECU-hours before the district tasks.

// ---------- edit this line only ----------
var ASSET = 'projects/YOUR-PROJECT-ID/assets/nfprc_regions';
// -----------------------------------------

var FOLDER   = 'NFPRC_OpenBuildings';
var YEARS    = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023];
var SCALE_D  = 10;   // metres, districts (all India)
var SCALE_S  = 4;    // metres, small areas (the dataset's effective resolution)
var PRES     = 0.5;  // a cell counts as built when building presence is at least 0.5
var TALL_M   = 9;    // "tall" = built cell with height of at least 9 m (about three floors)

var regions = ee.FeatureCollection(ASSET);
var col = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');

// Native pixel size, used to turn fractional counts into building numbers
var nat = col.first().select('building_fractional_count').projection().nominalScale();
print('Native pixel size (m):', nat);
print('Image properties (check inference_time_epoch_s is listed):', col.first().propertyNames());
print('Regions by kind:', regions.aggregate_histogram('kind'));

function yearImage(y) {
  var t0 = ee.Date.fromYMD(y, 1, 1).millis().divide(1000);
  var t1 = ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000);
  var c = col.filter(ee.Filter.and(
    ee.Filter.gte('inference_time_epoch_s', t0),
    ee.Filter.lt('inference_time_epoch_s', t1)));
  return c.mosaic();
}

YEARS.forEach(function (y) {
  print('Tiles for ' + y + ':', col.filter(ee.Filter.and(
    ee.Filter.gte('inference_time_epoch_s', ee.Date.fromYMD(y, 1, 1).millis().divide(1000)),
    ee.Filter.lt('inference_time_epoch_s', ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000)))).size());
});

var area = ee.Image.pixelArea();

// Five bands per year, all in m2, m3 or building numbers (summed over each region)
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

var ID = ['rid', 'kind', 'name', 'state', 'grp', 'tier'];

function exportTable(fc, img, scale, desc) {
  var out = img.reduceRegions({
    collection: fc, reducer: ee.Reducer.sum(), scale: scale, tileScale: 16
  });
  Export.table.toDrive({
    collection: out, description: desc, folder: FOLDER, fileNamePrefix: desc,
    fileFormat: 'CSV', selectors: ID.concat(img.bandNames().getInfo())
  });
}

var districts = regions.filter(ee.Filter.eq('kind', 'district'));
var small = regions.filter(ee.Filter.neq('kind', 'district'));

// A. Districts: one task per year (if one fails, the others still finish), plus change
YEARS.forEach(function (y) {
  exportTable(districts, yearBands(y), SCALE_D, 'ob_districts_' + y);
});
exportTable(districts, change, SCALE_D, 'ob_districts_change_2016_2023');

// B. Metros, ten cities, 120 sample boxes, 65 city cores and zones: all years in one task
var allYears = ee.Image.cat(YEARS.map(yearBands)).addBands(change);
exportTable(small, allYears, SCALE_S, 'ob_small_areas_4m');
// C. Same small areas at the district scale, to measure the effect of 10 m against 4 m
exportTable(small, allYears, SCALE_D, 'ob_small_areas_10m');

// Quick visual check
Map.setCenter(77.21, 28.63, 12);
Map.addLayer(p23.gte(PRES).selfMask(), {palette: ['red']}, 'Built 2023');
Map.addLayer(p16.gte(PRES).selfMask(), {palette: ['yellow']}, 'Built 2016');
Map.addLayer(regions.style({color: 'white', fillColor: '00000000', width: 1}), {}, 'Regions');
