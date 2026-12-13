// Google Open Buildings 2.5D Temporal: building growth for your own areas, 2016 to 2023
//
// Two exports to Google Drive:
//   A. Counts:  building count and data coverage for every area, every year (100 m grid).
//               Counts do not depend on the grid, so this is cheap even for thousands of areas.
//   B. Detail:  built area, building count, built volume (for mean height), tall built area,
//               coverage, and new and lost built area 2016-2023 (10 m grid).
//               Built area does depend on the grid, and this is the expensive part, so point
//               DETAIL_ASSET at a smaller set of areas if you have a large region.
//
// Your areas: a FeatureCollection asset with an id column and, if you want group totals, a group
// column. python/make_regions.py builds one from a CSV of points or from your own polygons.
//
// Paste into https://code.earthengine.google.com, edit the settings, press Run, check the Console,
// then press RUN on each task in the Tasks tab.

// ---------------- settings ----------------
var ASSET        = 'projects/YOUR-PROJECT-ID/assets/my_regions';   // all areas
var DETAIL_ASSET = ASSET;           // areas for the 10 m detail export (can be a smaller asset)
var ID_FIELDS    = ['id', 'group']; // columns copied from your areas into the CSVs
var FOLDER       = 'OpenBuildings_exports';
var YEARS        = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023];
var SCALE_DETAIL = 10;    // metres; 4 to 5 m is closest to the data, 10 m is about 5% lower on built area
var SCALE_COUNT  = 100;   // metres; building counts match 10 m to within about 0.5%
var PRES         = 0.5;   // a cell counts as built when building presence is at least this
var TALL_M       = 9;     // "tall" = built cell with height of at least this many metres
// -------------------------------------------

var regions = ee.FeatureCollection(ASSET);
var detailRegions = ee.FeatureCollection(DETAIL_ASSET);
var col = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');

// Native pixel size, used to turn fractional counts into building numbers
var nat = col.first().select('building_fractional_count').projection().nominalScale();
print('Native pixel size (m):', nat);
print('Image properties (check inference_time_epoch_s is listed):', col.first().propertyNames());
print('Number of areas:', regions.size(), 'detail areas:', detailRegions.size());
print('First area:', regions.first());

function yearFilter(y) {
  return ee.Filter.and(
    ee.Filter.gte('inference_time_epoch_s', ee.Date.fromYMD(y, 1, 1).millis().divide(1000)),
    ee.Filter.lt('inference_time_epoch_s', ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000)));
}
function yearImage(y) { return col.filter(yearFilter(y)).mosaic(); }
YEARS.forEach(function (y) {
  print('Tiles for ' + y + ' over your areas:', col.filter(yearFilter(y)).filterBounds(regions.geometry()).size());
});

var area = ee.Image.pixelArea();

function countBands(y) {
  var im = yearImage(y);
  return ee.Image.cat([
    im.select('building_fractional_count').multiply(area).divide(nat.pow(2)).rename('buildings_' + y),
    area.updateMask(im.select('building_presence').mask()).rename('covered_m2_' + y)
  ]);
}

function detailBands(y) {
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

var Y0 = YEARS[0], Y1 = YEARS[YEARS.length - 1];
var p0 = yearImage(Y0).select('building_presence');
var p1 = yearImage(Y1).select('building_presence');
var change = ee.Image.cat([
  p1.gte(PRES).and(p0.lt(PRES)).multiply(area).rename('new_m2_' + Y0 + '_' + Y1),
  p0.gte(PRES).and(p1.lt(PRES)).multiply(area).rename('lost_m2_' + Y0 + '_' + Y1)
]);

function exportTable(fc, img, scale, desc) {
  var out = img.reduceRegions({collection: fc, reducer: ee.Reducer.sum(), scale: scale, tileScale: 16});
  Export.table.toDrive({
    collection: out, description: desc, folder: FOLDER, fileNamePrefix: desc,
    fileFormat: 'CSV', selectors: ID_FIELDS.concat(img.bandNames().getInfo())
  });
}

// A. Building counts for every area, every year
exportTable(regions, ee.Image.cat(YEARS.map(countBands)), SCALE_COUNT, 'ob_counts_' + SCALE_COUNT + 'm');
// B. Full measures for the detail areas
exportTable(detailRegions, ee.Image.cat(YEARS.map(detailBands)).addBands(change), SCALE_DETAIL,
            'ob_detail_' + SCALE_DETAIL + 'm');

// Quick look
Map.centerObject(detailRegions, 9);
Map.addLayer(p1.gte(PRES).selfMask(), {palette: ['red']}, 'Built ' + Y1);
Map.addLayer(p0.gte(PRES).selfMask(), {palette: ['yellow']}, 'Built ' + Y0);
Map.addLayer(regions.style({color: 'white', fillColor: '00000000', width: 1}), {}, 'Areas');
