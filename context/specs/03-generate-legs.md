# Spec 03 - generate 5 m legs

## Goal
For every node, emit one short "leg" per incident line - the first `LEG_LENGTH_M`
metres of that line walked from the node along its real geometry - write
`output/legs.geojson`, and add a legs layer to `audit_map.html`. Legs make each
node's local connectivity visible and set up the Unit 04 length/continuity checks.

## Design decisions (resolved 2026-06-16)
- **Every node.** One leg per incident line-END, at all nodes including degree-1
  dangles. Leg count == sum of node degrees == number of endpoint records (18 on
  the synthetic file).
- Leg geometry follows the line's vertices via `shapely.ops.substring(line, 0,
  LEG_LENGTH_M)`, measured in METRIC_CRS (Invariant 1) - not a straight bearing.
- Short line (`line.length < LEG_LENGTH_M`): take the WHOLE line and set
  `is_short: true`. (No synthetic line is < 5 m, so this path is implemented but
  not exercised until the real file or a tiny stub triggers it.)
- Leg attributes (parity with nodes): `leg_id`, `node_id`, `route`, `name`,
  `length_m`, `is_short`.
- Map: a separate toggleable `Legs (5 m)` overlay (magenta #E83E8C, short-line
  legs #7A1FA2), drawn under the node markers so dots stay on top.

## Implementation (src/audit.py)
- `_endpoint_records` extended to carry the part `line` and which `end`
  (start/end) each record sits at - reused by both nodes and legs (one pass).
- `build_legs(recs, nodes)` - orient each incident line to start at its endpoint,
  `substring` the first LEG_LENGTH_M m (or whole line if short), tag with the
  owning node via `_nearest_node_id`.
- `legs_to_fc` - reproject legs to lon/lat for export.
- `write_map` / `HTML_TEMPLATE` - third GeoJSON layer + layer-control + legend row.

## Invariants exercised
- **Invariant 1** - leg length/substring computed on metric geometry.
- **Invariant 5** - one constant `LEG_LENGTH_M = 5.0`; no rule engine.
- **Invariant 6** - legs built from the sorted endpoint records -> deterministic
  ids and byte-identical reruns.

## Dependencies
None new. `shapely.ops.substring` ships with shapely>=2.0.

## Verify when done (against sample_us2_stj.geojson)
- [ ] `python src/audit.py` runs clean; prints `legs: 18 total (5 m each ...; 0
      short-line flags)`.
- [ ] Leg count (18) == sum of node degrees (10x1 + 1x2 + 2x3).
- [ ] Every non-short leg measures ~5.0 m (`length_m` ~ 5.0 in legs.geojson).
- [ ] `output/legs.geojson` coordinates are lon/lat (x ~ -72); each leg carries
      leg_id/node_id/route/length_m.
- [ ] Map shows magenta legs stubbing off each node, toggleable, node dots on top.
- [ ] Re-running is byte-identical (legs.geojson + audit_map.html md5 unchanged).