// NFPRC: Open Buildings part 2, as run in December 2026
//   A. Buildings in 2016 and 2023 by settlement type (GHSL degree of urbanisation, 2020)
//   B. Night-time lights, VIIRS annual, 2016 to 2025
//   C. Population, GHSL, 2015 / 2020 / 2025 (2025 is a projection)
// For all 641 districts and the 65 city cores and zones. CSVs go to Drive folder NFPRC_OpenBuildings.
// Cost on the run: about 2 to 3 EECU-hours for all four tasks.

// ---------- edit this line only ----------
var ASSET  = 'projects/YOUR-PROJECT-ID/assets/nfprc_regions';
// -----------------------------------------
var FOLDER = 'NFPRC_OpenBuildings';
var regions   = ee.FeatureCollection(ASSET);
var districts = regions.filter(ee.Filter.eq('kind', 'district'));
var cityAreas = regions.filter(ee.Filter.inList('kind', ['core', 'zone']));
var ID = ['rid', 'kind', 'name', 'state', 'grp', 'tier'];
var area = ee.Image.pixelArea();

// ---------- A. Buildings 2016 and 2023 by settlement type ----------
var ob  = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');
var nat = ob.first().select('building_fractional_count').projection().nominalScale();
function yearImage(y) {
  var t0 = ee.Date.fromYMD(y, 1, 1).millis().divide(1000);
  var t1 = ee.Date.fromYMD(y + 1, 1, 1).millis().divide(1000);
  return ob.filter(ee.Filter.and(ee.Filter.gte('inference_time_epoch_s', t0),
                                 ee.Filter.lt('inference_time_epoch_s', t1))).mosaic();
}
var smodCol = ee.ImageCollection('JRC/GHSL/P2023A/GHS_SMOD_V2-0');
var smod = smodCol.filterDate('2020-01-01', '2021-01-01').first().select('smod_code');
print('SMOD 2020 image:', smod);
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
var settle = bySettlement(2016).addBands(bySettlement(2023));

// ---------- B. Night-time lights, VIIRS annual, 2016 to 2025 ----------
// V21 covers the earlier years and V22 the later ones, so the two are merged.
var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/ANNUAL_V21').merge(ee.ImageCollection('NOAA/VIIRS/DNB/ANNUAL_V22'));
print('VIIRS years:', viirs.aggregate_array('system:index'));
var lights = ee.Image.cat([2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025].map(function (y) {
  var im = viirs.filterDate(y + '-01-01', (y + 1) + '-01-01').first().select('average_masked');
  return im.unmask(0).multiply(area).divide(1e6).rename('lights_' + y);   // radiance x km2
}));

// ---------- C. Population, GHSL, 2015 / 2020 / 2025 ----------
var popCol = ee.ImageCollection('JRC/GHSL/P2023A/GHS_POP');
var pop = ee.Image.cat([2015, 2020, 2025].map(function (y) {
  return popCol.filterDate(y + '-01-01', (y + 1) + '-01-01').first()
               .select('population_count').rename('pop_' + y);
}));
print('Population image:', pop);
print('Population epochs:', popCol.aggregate_array('system:index'));

function exportTable(fc, img, scale, desc, crs) {
  var args = {collection: fc, reducer: ee.Reducer.sum(), scale: scale, tileScale: 16};
  if (crs) { args.crs = crs; }
  Export.table.toDrive({
    collection: img.reduceRegions(args), description: desc, folder: FOLDER,
    fileNamePrefix: desc, fileFormat: 'CSV', selectors: ID.concat(img.bandNames().getInfo())
  });
}

exportTable(districts, settle, 100, 'p2_districts_buildings_by_settlement');
exportTable(districts, lights, 500, 'p2_districts_night_lights');
exportTable(districts, pop, 100, 'p2_districts_population', popCol.first().projection());
exportTable(cityAreas, settle.addBands(lights).addBands(pop), 100, 'p2_city_zones_all');

Map.setCenter(80.95, 26.85, 9);
Map.addLayer(smod, {min: 10, max: 30, palette: ['#202020', '#3b6e8f', '#f2c14e', '#d1495b']}, 'Settlement type 2020');
