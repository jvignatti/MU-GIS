# Constraints & Complexity

This document records the rules the pipeline must obey, the real-world data limits we have
discovered, the computational cost of each stage, and the decisions still open. It is the
companion to `architecture.md` (the why) and `progress-tracker.md` (the where).

---

## 1. Hard invariants (never violate)

These are enforced in code and asserted in `tests/`. Full reasoning in `architecture.md`.

| # | Invariant | Where it lives |
|---|---|---|
| 1 | Never measure in degrees — all length/distance/buffer/angle in EPSG:32145 | `_to_metric`, every `*_m` value |
| 2 | A node exists only where line **endpoints** coincide (≤ `SNAP_TOLERANCE_M`) | `_endpoint_records` + `_cluster` |
| 3 | Only at-grade endpoints share a node; other crossings are flagged, not joined | `crossing_no_node` check |
| 4 | Measure ≠ geometry is a review flag, not a defect; ghost sections are annotated | `ghost_overlap`, `window_overshoot` |
| 5 | The leg length is one constant (`LEG_LENGTH_M`), not a rule engine | `build_legs` |
| 6 | Source is read-only; runs are byte-identical | sorted inputs, pinned deps, `output/` only |

### Determinism requirements (to keep Invariant 6 true)
- Endpoint records are **sorted by coordinate** before clustering; union-find keeps the
  lowest index as root. Node/leg/flag IDs are therefore stable across runs.
- Pairwise checks iterate features in **clip order** and pairs in **index order**.
- `requirements.txt` pins `shapely`/`pyproj` **exactly** — byte-identical output only holds
  for a fixed GEOS/PROJ build. A different PROJ version can change low-order coordinate
  digits and break the guarantee.

---

## 2. Input constraints (what the pipeline assumes about the data)

The synthetic file and the loader currently assume:

| Assumption | Detail |
|---|---|
| CRS | source is lon/lat, declared `EPSG:4326` (CRS84 is equivalent). A projected source would be silently mis-measured — **not** auto-detected from the file's `crs` member yet. |
| Geometry | `LineString` or `MultiLineString`. Points/Polygons are skipped by `_endpoint_records`. |
| Properties | `route`, `name`, `ete_from`, `ete_to`. Missing ETE ⇒ feature excluded from the window and length/continuity checks. |
| Measure units | ETE is in **miles**; converted via `METERS_PER_MILE` before any metric comparison. |
| Topology | nodes come from **coincident endpoints only**; routes that merely cross do not share a node. |

---

## 3. Real-data constraints (discovered from `LRS_Route_ete_geojson.geojson`)

The real VTrans export is materially different from the synthetic stand-in. These are the
constraints that block a drop-in run and define the next unit.

- **Size / scale.** 1,743 features, ~15 MB, CRS84. The loader reprojects *every* feature
  before clipping (see complexity below).
- **Field schema is different** — the loader's assumed names do not exist:

  | Pipeline expects | Real field | Note |
  |---|---|---|
  | `route` = `"US-2"` | `RouteID` = `"U002"` | route IDs are coded, not signed names |
  | `name` | — | use `RouteID` / `Comments` / `TWN_LR` |
  | `ete_from` / `ete_to` | `STARTMEASURE` / `ENDMEASURE` | the LRS M-values, in miles |

  Other fields present: `OBJECTID, BeginDate, StateID, ETE_LR, LENGTH, SHAPE_MILES,
  CTCODE, AOTMILESUM, VersionDate`. Run as-is, the filter `route == "US-2"` matches nothing
  and the pipeline exits with *"No US-2 features…"*.

- **Segmentation is coarse and route-long.** US-2 (`RouteID = "U002"`) is **3 features for
  the entire route**: measures `0–39.011`, `39.011–113.945`, `113.945–140.925` mi. The
  8.6-mile St Johnsbury window sits *inside* two of these. So:
  - **A precise measure-cut at the window bounds is mandatory**, not optional. Keeping whole
    overlapping segments (the current Unit-01 behaviour) would clip in ≈ 100 miles of US-2
    and a statewide cross-street buffer. This upgrades the previously-deferred
    "boundary trimming" question to required work.
- **Endpoint-nodes will be sparse.** Each route is digitized independently, so cross-streets
  rarely share an endpoint with U002 — they cross mid-segment. Under Invariant 2 that means
  most real intersections surface as `crossing_no_node` flags, **not** as nodes. This is the
  invariant working as designed, but it changes what a real run looks like and is itself a
  decision (accept it, or introduce an explicit at-grade intersection rule).

---

## 4. Computational complexity

`n` = features in the clipped set (small); `N` = features in the source file (large);
`e` = endpoint records (≈ 2·n); `v` = vertices in a geometry.

| Stage | Cost | Notes |
|---|---|---|
| Load + reproject | `O(N·v)` | reprojects **all** source features; dominant cost on the 15 MB real file |
| Clip (spine + buffer) | `O(N)` intersect tests against one buffered union | one `unary_union` + buffer of the spine |
| Endpoint clustering | `O(e²)` union-find | transparent, fine for a clip; would need a spatial index (STRtree) at source scale |
| Node classification | `O(e)` | |
| Legs | `O(e)` | one `substring` per endpoint |
| Crossings + ghosts | `O(n²)` pairwise | acceptable post-clip; **not** safe to run over all `N` |
| Continuity | `O(n log n)` | sort spine by measure, scan |
| Web export | `O(n·v)` | reproject back to lon/lat, embed JSON |

**Scaling guidance.** Everything after the clip is bounded by `n` and is cheap. The two
costs that grow with the *source* file are the up-front reproject (`O(N·v)`) and — if the
clip were ever removed — the `O(n²)` pairwise checks. To process statewide rather than a
clip, the reproject should be lazy (reproject only what the clip keeps) and clustering /
pairwise checks should move onto an STRtree. Not needed for the test-area scope.

---

## 5. Known limitations (current, on synthetic scope)

- **No precise measure-cut.** Spine segments are kept whole; the overshoot is annotated
  (`window_overshoot`), not trimmed. Fine on synthetic, required on real (§3).
- **Source CRS is trusted, not verified** from the file's `crs` member.
- **Length-vs-measure is noisy on synthetic data** — the synthetic ETE values are round
  illustrative numbers, so 5 `length_mismatch` warnings fire that are artifacts, not real
  miscalibration. Expected to clear on the calibrated LRS.
- **Near-miss / ghost / continuity thresholds are tuned for the synthetic file**
  (`NEAR_MISS_DIST_M`, `GHOST_*`, `CONTINUITY_TOLERANCE_MI`) and will need re-tuning on real
  data.
- **No automated geometry repair.** By design (Invariant 4) — the tool flags, never fixes.

---

## 6. Open decisions (gate the next unit)

The real-data adapter (proposed **Unit 05**) is specced but not built because it carries
decisions that should not be made silently:

1. **Field mapping.** Confirm `route ← RouteID`, `name ← ?` (RouteID / Comments / TWN_LR),
   `ete_from/to ← STARTMEASURE/ENDMEASURE`, `AOI_ROUTE = "U002"`. Make the field names
   configurable in `config.py` so the loader normalizes either schema.
2. **Measure-cut algorithm.** Cut the spine at ETE `110.326 / 118.985` by interpolating each
   route-long segment at the measure fraction. Assumes M is linear-proportional to geometry
   length within a segment — acceptable for a clip; document the assumption.
3. **Sparse endpoint-nodes (§3).** Accept that real intersections appear as
   `crossing_no_node` flags, or add an explicit at-grade intersection rule? This changes the
   meaning of the nodes layer on real data.

When these are answered, Unit 05 is mechanical and the existing `tests/` protect Units 01–04
against regression.
