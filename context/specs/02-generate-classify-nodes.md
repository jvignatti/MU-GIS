# Spec 02 - generate + classify nodes

## Goal
From the clipped features, derive the network's nodes - one node per cluster of
coincident line ENDPOINTS - classify each by degree, write `output/nodes.geojson`,
and add a colored, toggleable nodes layer to `audit_map.html`. This is the
topology layer every later unit (legs, flags) hangs off.

## Design decisions (resolved 2026-06-16)
- **A1 - pure degree.** A node's class is its degree, full stop: degree 1 =
  `dangle`, degree 2 = `pseudo-node`, degree >=3 = `intersection`. The angle of a
  degree-2 node is recorded as annotation (`through_angle_deg`, `is_collinear`)
  but NEVER changes the class. No fourth class, no classification constant.
- **B1 - rich node attributes.** Each node carries `node_id`, `node_class`,
  `degree`, `incident` (list of {route, name} per incident line-end),
  `is_collinear`, `through_angle_deg`, so a click on the map tells the full story.
- Endpoint clustering: naive O(n^2) union-find within `SNAP_TOLERANCE_M`, input
  pre-sorted by coordinate. Transparent and byte-identical (Invariant 6); a
  spatial index is overkill at clip scale.
- Through-angle measured in METRIC_CRS (Invariant 1). ~180deg = straight through.
- Map: a separate toggleable `Nodes` overlay of circle markers, colored
  intersection=#D7263D / pseudo-node=#F49D1A / dangle=#6C757D, with a layer
  control and an extended legend.

## Implementation (src/audit.py)
- `_endpoint_records` - one record per line-END: its metric point, the inward
  neighbour vertex (for the angle), and owning route/name. Sorted by coordinate.
- `_cluster` - union-find grouping of endpoints within `SNAP_TOLERANCE_M`.
- `_through_angle` - angle between the two outgoing directions at a deg-2 node.
- `build_nodes` - cluster -> centroid + degree + class (+ deg-2 annotation).
- `nodes_to_fc` - reproject node points to lon/lat for export (Invariant 1).
- `write_map` / `HTML_TEMPLATE` - second GeoJSON layer, layer control, legend.
- `config.COLLINEAR_THROUGH_ANGLE_DEG = 170.0` - annotation threshold only.

## Invariants exercised
- **Invariant 2** - nodes come only from coincident endpoints. The I-91 crossing
  (under US-2) and the US-5 ghost overlap share no endpoint, so they produce NO
  node. This is the explicit pass/fail of the unit, not an afterthought.
- **Invariant 1** - clustering, centroid, and angle all computed on metric geometry.
- **Invariant 6** - sorted input + stable union-find -> byte-identical reruns.

## Dependencies
None new. shapely>=2.0, pyproj>=3.6 already installed.

## Verify when done (against sample_us2_stj.geojson -> expected 13 nodes)
- [ ] `python src/audit.py` runs clean; prints `nodes: 13 total - 2 intersection,
      1 pseudo-node, 10 dangle`.
- [ ] The two US-2 + cross-street junctions (VT-2B, Railroad St) are degree-3
      `intersection`.
- [ ] The US-2 west<->approach join is a degree-2 `pseudo-node` with
      `is_collinear: true`.
- [ ] The TH-40 near-miss tip, both I-91 tips, and both US-5 ghost tips are
      `dangle` - the I-91 and US-5 mid-segment crossings produce NO node.
- [ ] `output/nodes.geojson` coordinates are lon/lat (x ~ -72); each node has
      node_id/class/degree/incident.
- [ ] Map shows nodes colored by class, toggleable via the layer control, popups
      list incident roads.
- [ ] Re-running is byte-identical (nodes.geojson + audit_map.html md5 unchanged).
