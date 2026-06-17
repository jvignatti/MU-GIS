# Spec 01 - load, reproject, clip, render spine

## Goal
From the centerline GeoJSON, produce a clipped test-area dataset and a self-contained
localhost map showing the US-2 spine and intersecting roads. This is the end-to-end
skeleton every later unit hangs a layer on.

## Design
- Clip the spine by ETE measure window [ETE_MIN, ETE_MAX]; clip cross-streets by a metric
  buffer (CROSS_STREET_BUFFER_M) of the spine, because intersections cannot be audited
  without the cross-streets.
- Map: US-2 drawn thick blue (#185FA5), other roads thin gray (#888780); OpenStreetMap
  basemap; click a feature to see route / name / ete; legend bottom-right.

## Implementation
- `load_features` - read GeoJSON; attach `wgs` and reprojected `m` geometry.
- `overlaps_window` - ETE-span overlap test (handles reversed measures).
- `clip` - spine (AOI_ROUTE in window) + others within the metric buffer.
- `to_feature_collection` - reproject `m` back to lon/lat for export (Invariant 1).
- `write_map` - inject data + center into the Leaflet template.

## Dependencies
- shapely>=2.0, pyproj>=3.6. Installed once via `requirements.txt`.

## Verify when done
- [x] `python src/audit.py` runs with no error.
- [x] Console prints the metric CRS (guardrail visible).
- [x] `output/us2_clip.geojson` coordinates are lon/lat (x ~ -72).
- [x] Spine length is within range of 8.659 mi.
- [x] `output/audit_map.html` opens, centered on St Johnsbury, spine visible, clickable.
- [x] Re-running is byte-identical (md5 unchanged).
