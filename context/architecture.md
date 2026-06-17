# Architecture

## Stack
| Layer | Technology | Role |
|---|---|---|
| Geometry | Shapely 2.x (GEOS) | build, buffer, intersect, measure |
| Projection | pyproj 3.x (PROJ) | reproject EPSG:4326 <-> EPSG:32145 |
| I/O | Python `json` | read/write GeoJSON (no GDAL/fiona dependency) |
| Viz | Leaflet 1.9 (CDN) + `python -m http.server` | localhost visual audit |

Deliberately no GeoPandas/GDAL: shapely + pyproj ship clean manylinux wheels, so the
pipeline installs and runs anywhere with `pip` and stays transparent (no magic clip/CRS).

## System boundaries
- `src/config.py` - every tunable (CRS, AOI window, buffer, leg length, tolerance,
  thresholds, paths). Nothing configurable lives outside this file.
- `src/audit.py` - the pipeline. Grows one unit at a time; each unit adds functions, not
  rewrites.
- `data/` - source, read-only.
- `output/` - all generated artifacts (`us2_clip.geojson`, per-layer GeoJSON, `audit_map.html`).

## Storage model
Source GeoJSON in `data/`. Each feature is loaded once and carries two geometries in
memory: `wgs` (lon/lat, for display) and `m` (EPSG:32145, for all computation). Outputs
are written to `output/` reprojected back to lon/lat for the web map.

## Invariants (hard rules - the guardrails)

1. **Never measure in degrees.** A degree of longitude is not a fixed distance, so a
   "5 m leg" or any length computed in EPSG:4326 is wrong. All length, distance, buffer
   and leg geometry is computed on the `m` (EPSG:32145, meters) copy. Lon/lat exists only
   to read the file and to write the web map.

2. **Nodes come only from coincident endpoints.** A node is created where two line
   *endpoints* fall within `SNAP_TOLERANCE_M`. The pipeline never computes a node from a
   mid-segment line-line crossing. This is the single rule that keeps grade-separated
   crossings correct: I-91 passes under US-2 with no shared vertex, so no node appears
   there automatically.

3. **Only at-grade endpoints share a node; ambiguous crossings are flagged, never
   joined.** Where two geometries cross but share no endpoint, the pipeline records a
   "crossing without shared node" flag for human review. It never auto-connects them -
   that crossing is either a correct overpass or a missing intersection, and code cannot
   tell which.

4. **Measure != geometry is a flag, not a defect.** LRS measures can be calibrated and
   can legitimately differ from rebuilt geometry; concurrencies (ghost sections) leave a
   real gap in one route's standalone geometry by design. A geometry/measure mismatch is
   surfaced as a review item, not auto-corrected and not reported as an error inside a
   tagged ghost section.

5. **The leg rule is one constant.** Today it is a flat `LEG_LENGTH_M = 5.0`. The future
   rule (with exceptions) is intended to replace that one value with one function - it is
   not a reason to build a configurable rule engine now.

6. **Source is read-only; runs are idempotent.** The pipeline never writes to `data/`.
   Re-running on the same input produces byte-identical `output/` files.
