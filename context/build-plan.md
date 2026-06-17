# Build Plan

Each unit is one scoped, verifiable change. Build in order. Do not start a unit until the
previous one's verify checklist passes. Each unit adds a layer to `audit_map.html`.

## Unit 01 - load + reproject + clip + render spine  [DONE]
Load the GeoJSON, reproject to EPSG:32145, clip US-2 to the ETE window and cross-streets
to a buffer, write the clip and a self-contained Leaflet map.
Verify: runs clean; prints metric CRS; output GeoJSON is lon/lat; spine length near
8.659 mi; map opens centered on St Johnsbury; rerun byte-identical. (All passing.)

## Unit 02 - generate + classify nodes  [DONE]
Collect every line endpoint (in meters), snap within SNAP_TOLERANCE_M, and classify each
node by degree: >=3 intersection, ==1 dangle, ==2 pseudo-node (pure degree, Decision A1;
collinearity is annotation only). Write `output/nodes.geojson`; add a colored, toggleable
nodes layer to the map.
Verify: 13 nodes printed (2 intersection / 1 pseudo-node / 10 dangle); the US-2+VT-2B and
US-2+Railroad junctions are intersections; the US-2 split is a collinear pseudo-node; the
near-miss tip is a dangle; the I-91 crossing AND the US-5 ghost overlap produce NO node;
map shows nodes colored by class. (All passing; reruns byte-identical.)
Open question deferred to real data: does `LRS_Route_ete_geojson.geojson` store the US-5
ghost overlap as one shared line or two overlapping lines? (Changes dedup on that stretch.)

## Unit 03 - generate 5 m legs  [DONE]
For each node, one leg per incident line = first LEG_LENGTH_M meters of that line from the
node, following real geometry. Line shorter than the leg: take the whole line and flag it.
Legs at every node (dangles included). Write `output/legs.geojson`; add a legs layer.
Verify: 18 legs = sum of node degrees; each is exactly 5.000 m (metric substring); 0
short-line flags on the synthetic file; map shows legs stubbing off each node, node dots on
top. (All passing; reruns byte-identical.)

## Unit 04 - discrepancy report + flags layer  [DONE]
Checks: geometric length vs ETE span per segment (flag beyond LENGTH_TOLERANCE); spine
total vs 8.659 mi; crossings without a shared node; ghost-section overlaps by PROXIMITY
(annotate, not defect); near-miss dangles; window overshoot (annotate). Write
`output/flags.geojson` and `output/qa_summary.md`; add a flags layer.
Verify: 10 flags (1 error / 6 warning / 3 info). The I-91 crossing is a single
"crossing_no_node" error; the US-5 overlap is a "ghost_overlap" annotation (found that
exact intersection misses it after reprojection - switched to proximity); the TH-40
near-miss is a "near_miss_gap" warning; spine 8.664 vs 8.659 within tolerance; summary
lists counts by severity with coordinates. (All passing; reruns byte-identical.)
Note: the 5 length_mismatch warnings are synthetic-data artifacts (round illustrative ETE
values), expected to clear on the calibrated real LRS.
Post-Unit-04 hardening (done): added the spec'd continuity / monotonic-M check (0 flags on
the contiguous synthetic spine); made crossing detection explode MultiPoint intersections;
pinned deps; added tests/ pinning all verified outputs; README + context/constraints.md.

## Unit 05 - real-data adapter  [NEXT, gated on decisions]
Make the pipeline read data/LRS_Route_ete_geojson.geojson: configurable field mapping
(route<-RouteID, ete_from/to<-STARTMEASURE/ENDMEASURE, AOI_ROUTE="U002"), and a mandatory
measure-cut of the route-long U002 segments at ETE 110.326/118.985. See context/constraints.md
section 6 for the three open decisions (field mapping, measure-cut algorithm, sparse
endpoint-nodes). tests/ protect Units 01-04 during this refactor.
