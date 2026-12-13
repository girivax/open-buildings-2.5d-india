// Context layers for the same areas: where new buildings go, night-time lights, population
//   A. Buildings in the first and last year, split by settlement type
//      (GHSL degree of urbanisation, 2020: urban centre, urban cluster, peri-urban, rural)
//   B. Night-time lights, VIIRS annual composites (radiance x km2), by year
//   C. Population, GHSL, 2015 / 2020 / 2025 (2025 is a projection)
// All three are global datasets, so this works for any country covered by Open Buildings.
// Cost is small: a few EECU-hours for several hundred areas.

// ---------------- settings ----------------
var ASSET       = 'projects/YOUR-PROJECT-ID/assets/my_regions';
var ID_FIELDS   = ['id', 'group'];
var FOLDER      = 'OpenBuildings_exports';
var BLD_YEARS   = [2016, 2023];
var LIGHT_YEARS = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025];
var POP_YEARS   = [2015, 2020, 2025];
// -------------------------------------------

var regions = ee.FeatureCollection(ASSET);
var area = ee.Image.pixelArea();

// ---------- A. Buildings by settlement type ----------
var ob  = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');
var nat = ob.first().select('building_fractional_count').projection().nominalScale();
function yearImage(y) {
  var t0 = ee.Date.fromYMD(y, 1, 1).millis().divide(1000);
  var t1 = ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000);
  return ob.filter(ee.Filter.and(ee.Filter.gte('inference_time_epoch_s', t0),
                                 ee.Filter.lt('inference_time_epoch_s', t1))).mosaic();
}
var smod = ee.ImageCollection('JRC/GHSL/P2023A/GHS_SMOD_V2-0')
             .filterDate('2020-01-01', '2021-01-01').first().select('smod_code');
// 30 urban centre | 23, 22 urban cluster | 21 suburban or peri-urban | 13, 12, 11 rural
var classes = {
  centre:    smod.eq(30),
  cluster:   smod.eq(23).or(smod.eq(22)),
  periurban: smod.eq(21),
  rural:     smod.eq(13).or(smod.eq(12)).or(smod.eq(11))
};
function bySettlement(y) {
  var cnt = yearImage(y).select('building_fractional_count').multiply(area).divide(nat.pow(2));
  return ee.Image.cat(Object.keys(classes).map(function (k) {
    return cnt.multiply(classes[k]).rename('bld_' + k + '_' + y);
  }));
}
var settle = ee.Image.cat(BLD_YEARS.map(bySettlement));

// ---------- B. Night-time lights ----------
// ANNUAL_V21 covers the earlier years and ANNUAL_V22 the later ones, so the two are merged.
var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/ANNUAL_V21').merge(ee.ImageCollection('NOAA/VIIRS/DNB/ANNUAL_V22'));
print('VIIRS years available:', viirs.aggregate_array('system:index'));
var lights = ee.Image.cat(LIGHT_YEARS.map(function (y) {
  var im = viirs.filterDate(y + '-01-01', (y + 1) + '-01-01').first().select('average_masked');
  return im.unmask(0).multiply(area).divide(1e6).rename('lights_' + y);
}));

// ---------- C. Population ----------
var popCol = ee.ImageCollection('JRC/GHSL/P2023A/GHS_POP');
print('Population epochs available:', popCol.aggregate_array('system:index'));
var pop = ee.Image.cat(POP_YEARS.map(function (y) {
  return popCol.filterDate(y + '-01-01', (y + 1) + '-01-01').first()
               .select('population_count').rename('pop_' + y);
}));

function exportTable(img, scale, desc, crs) {
  var args = {collection: regions, reducer: ee.Reducer.sum(), scale: scale, tileScale: 16};
  if (crs) { args.crs = crs; }
  Export.table.toDrive({
    collection: img.reduceRegions(args), description: desc, folder: FOLDER,
    fileNamePrefix: desc, fileFormat: 'CSV', selectors: ID_FIELDS.concat(img.bandNames().getInfo())
  });
}

exportTable(settle, 100, 'ctx_buildings_by_settlement');
exportTable(lights, 500, 'ctx_night_lights');
exportTable(pop, 100, 'ctx_population', popCol.first().projection());

Map.centerObject(regions, 8);
Map.addLayer(smod, {min: 10, max: 30, palette: ['#202020', '#3b6e8f', '#f2c14e', '#d1495b']}, 'Settlement type 2020');
