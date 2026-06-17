# Progress Tracker

Current phase: v1 complete + hardened + GitHub-ready - next is the real-data adapter
Current goal: Unit 05 real-data adapter (field mapping + mandatory measure-cut)
Next up: re-tune near-miss/ghost/continuity thresholds on real data
Blocked on 3 decisions (context/constraints.md section 6): field mapping, measure-cut
algorithm, sparse endpoint-node semantics.

## Done
- Unit 01 - load + reproject + clip + render spine. Verified: 9 features clip to
  4 spine + 5 cross-streets; measured in EPSG:32145; web export in EPSG:4326; spine
  8.664 mi vs 8.659 route-log; reruns byte-identical.
- Unit 02 - generate + classify nodes. Verified: 13 nodes (2 intersection, 1
  pseudo-node, 10 dangle) from coincident endpoints; the US-2+VT-2B and US-2+Railroad
  junctions are degree-3 intersections; the US-2 west/approach join is a collinear
  pseudo-node (through angle 180); the I-91 grade-separated crossing and the US-5 ghost
  overlap produce NO node (Invariant 2); near-miss TH-40 tip is a dangle. nodes.geojson
  in EPSG:4326; map nodes layer toggleable + colored by class; reruns byte-identical.
  Decisions: A1 pure-degree classification (collinearity is annotation only); B1 rich
  node attributes (incident routes, is_collinear, through_angle_deg).
- Unit 03 - generate 5 m legs. Verified: 18 legs (= sum of node degrees), one per
  incident line-end off every node (dangles included); each non-short leg measures
  exactly 5.000 m via metric substring along real geometry; 0 short-line flags on the
  synthetic file; legs.geojson in EPSG:4326; map legs layer toggleable (magenta), node
  dots drawn on top; reruns byte-identical. Decision: legs at every node.
- Unit 04 - discrepancy report + flags layer. Verified: 10 flags (1 error / 6 warning /
  3 info). I-91 crossing = crossing_no_node ERROR; US-5 overlap = ghost_overlap INFO
  (not a defect); TH-40 = near_miss_gap warning; 2 window_overshoot info; 5 length_mismatch
  warnings (synthetic ETE artifacts). qa_summary.md + flags.geojson written; flags map
  layer colored by severity; reruns byte-identical. Decisions: near-miss proximity check
  (NEAR_MISS_DIST_M=10); annotate overshoot (no measure-cut); ghost detection by PROXIMITY
  not exact intersection (GHOST_TOLERANCE_M=1, GHOST_MIN_OVERLAP_M=25) - exact .intersects()
  missed US-5 because reprojection leaves it ~9 cm off US-2.
- Post-v1 hardening + packaging. Added the spec'd continuity / monotonic-M check (check #6,
  0 flags on the contiguous synthetic spine - output byte-identical); _components now explodes
  MultiPoint intersections so multi-point crossings are caught; pinned shapely==2.1.2 /
  pyproj==3.7.2; added tests/ (11 tests, all pass) pinning node/leg/flag counts + the I-91
  crossing + US-5 ghost + determinism; wrote README.md, LICENSE (MIT), .gitignore,
  context/constraints.md (invariants + real-data limits + complexity + open decisions).
  Inspected the real file: U002 is 3 route-long segments -> measure-cut is now MANDATORY.

## Open questions
- Real data: does `LRS_Route_ete.geojson` store the US-5 ghost overlap as one shared line
  or two overlapping lines? Affects Unit 02 dedup on that stretch.
- Real data: confirm fields present - `ete_from`/`ete_to` (or M-values), `route`, `name`,
  any Z/grade field. Pipeline currently assumes route + name + ete; no Z.
- Boundary trimming: Unit 01 keeps whole US-2 features that overlap the ETE window
  (so the spine slightly overshoots the town lines). Decide if a precise measure-cut at
  110.326 / 118.985 is needed for the Unit 04 length check.

## Decisions log
- Stack: shapely + pyproj + json (no GeoPandas/GDAL) for portable installs and transparency.
- Metric CRS: EPSG:32145 (NAD83 / Vermont, meters).
- Map: self-contained Leaflet HTML with data embedded; server only for basemap tiles.
- Running on synthetic `sample_us2_stj.geojson` until the real file is provided.
- Unit 02 node classification is pure-degree (A1): deg 1 dangle / deg 2 pseudo-node /
  deg >=3 intersection. Collinearity of a deg-2 node is recorded as annotation
  (`is_collinear`, `through_angle_deg`, threshold `COLLINEAR_THROUGH_ANGLE_DEG=170`)
  and never changes the class. Node attributes are rich (B1): incident route+name list.
