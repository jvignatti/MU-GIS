# Project Overview

## One paragraph
Given a road-centerline GeoJSON that carries a VTrans LRS `ete` measure, build the node
topology of the network (a node at every line endpoint, intersections sharing a node) and
a derived "legs" layer (a short stub of each line at each node, 5 m for now), clipped to a
test area, and surface it on a localhost map so a human can audit topology correctness and
catch length/continuity discrepancies.

## Goals (measurable)
1. From one input file, produce three GeoJSON layers (classified nodes, 5 m legs, flags)
   plus a one-page QA summary, with one command.
2. Render the input plus all three layers on a localhost map, centered on the test area,
   with click-to-inspect feature attributes.
3. The clipped spine length is within tolerance of the route log's 8.659 mi, or the
   discrepancy is itemized.
4. Every intersection in the route log is present as a node or listed as a flag with
   coordinates.
5. Re-running on the same input is byte-identical.

## Core flow
1. Load the centerline GeoJSON; reproject to meters.
2. Clip to the test area (US-2 by ETE window for the spine; cross-streets by buffer).
3. Build nodes at line endpoints; classify by degree (intersection / pseudo / dangle).
4. Build a 5 m leg per incident line at each node.
5. Run discrepancy checks (length vs measure, continuity, crossings without a node,
   ghost sections); emit flags + summary.
6. Write all layers to `output/` and render `audit_map.html`.

## In scope (v1)
- One test area (US-2, St Johnsbury). The synthetic stand-in, then the real file.
- Node classification, 5 m legs, the discrepancy checks above.
- A read-only localhost audit map.

## Out of scope (v1) - prevents drift
- The future leg-exception rule (only the 5 m constant for now).
- Editing or repairing the source data (audit only; flag, do not fix).
- Multiple routes / statewide processing.
- Divided-highway dual-centerline modeling and ghost-section *resolution* (detect and
  flag only).
- Any production tiling / vector-tile server (a small clip renders fine from GeoJSON).
- A designed UI - the map is a functional debugging tool.

## Success criteria
A signed-off v1 means: `python src/audit.py` produces the three layers and the summary;
`audit_map.html` shows them centered on St Johnsbury and is clickable; the spine length
matches 8.659 mi within tolerance or the gap is listed; every route-log intersection is a
node or a flagged item; reruns are identical.
