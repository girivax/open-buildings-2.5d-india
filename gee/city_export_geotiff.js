// Open Buildings 2.5D Temporal: export 2016 and 2023 for one city as a GeoTIFF
// Paste into the Earth Engine Code Editor (code.earthengine.google.com) and click Run.
// Then open the Tasks tab (top right) and click RUN on the export.

// 1. Choose the city: name, longitude, latitude
var CITY = 'Coimbatore';
var LON = 76.956, LAT = 11.017;
var HALF_KM = 15;            // half-width of the box; 15 gives a 30 km by 30 km area

// 2. Area of interest (a square box around the city centre)
var centre = ee.Geometry.Point([LON, LAT]);
var aoi = centre.buffer(HALF_KM * 1000).bounds();

// 3. Load the dataset and build one image per year
var col = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1');
function year(y) {
  return col.filterBounds(aoi)
            .filterDate(y + '-01-01', (y + 1) + '-01-01')
            .mosaic();
}
var a = year(2016), b = year(2023);

// 4. Keep three bands per year, stored compactly
//    presence: model confidence 0-1, stored as 0-100
//    height:   building height in metres, rounded
//    count:    fractional building count, scaled by 1e6 so it can be summed later
function pack(img, y) {
  return ee.Image.cat([
    img.select('building_presence').multiply(100).round().toUint8().rename('presence_' + y),
    img.select('building_height').round().toUint8().rename('height_' + y),
    img.select('building_fractional_count').multiply(1e6).round().toUint16().rename('count_' + y)
  ]);
}
var out = pack(a, 2016).addBands(pack(b, 2023)).clip(aoi);

// 5. Quick look on the map
Map.centerObject(aoi, 11);
Map.addLayer(a.select('building_presence'), {min: 0, max: 1, palette: ['000000', 'ffd27f']}, 'Presence 2016');
Map.addLayer(b.select('building_presence'), {min: 0, max: 1, palette: ['000000', 'ff5a1f']}, 'Presence 2023');

// 6. Export to Google Drive as a GeoTIFF at 5 m (about 6,000 by 6,000 pixels)
Export.image.toDrive({
  image: out,
  description: 'OpenBuildings_' + CITY + '_2016_2023',
  folder: 'OpenBuildings_exports',
  region: aoi,
  scale: 5,
  crs: 'EPSG:32643',          // UTM zone 43N; use EPSG:32644 for cities east of 78 E
  maxPixels: 1e10,
  fileFormat: 'GeoTIFF'
});
