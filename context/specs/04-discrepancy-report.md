# Spec 04 - discrepancy report + flags layer

## Goal
Run the five audit checks over the clipped network, write a `output/flags.geojson`
review layer and a one-page `output/qa_summary.md`, and add a colored flags layer
to `audit_map.html`. Flags are REVIEW items, never auto-edits (Invariants 3, 4).

## Design decisions (resolved 2026-06-16/17)
- **Near-miss check (Decision: yes).** A degree-1 dangle within `NEAR_MISS_DIST_M`
  (but beyond `SNAP_TOLERANCE_M`) of a line it does NOT belong to = `near_miss_gap`
  warning. Catches the TH-40 tip (~6.5 m off US-2).
- **Window overshoot (Decision: annotate, keep geometry).** A spine segment whose
  ETE span falls outside [`ETE_MIN`, `ETE_MAX`] gets a `window_overshoot` info note;
  geometry is left whole (Invariant 4). No measure-cut in v1.
- **Ghost sections by PROXIMITY, not exact intersection.** Two different routes
  within `GHOST_TOLERANCE_M` for >= `GHOST_MIN_OVERLAP_M` = `ghost_overlap` info.
  Exact `.intersects()` misses ghosts: reprojection leaves US-5 ~9 cm off US-2 (and
  real LRS ghosts are near-coincident, never touching). This was found by running
  Unit 04 - the exact-intersection first cut produced no ghost flag.
- Severity model: error / warning / info, colored red / orange / blue on the map.

## The five checks (src/audit.py build_flags)
1. **length_mismatch** (warning) - geometry length vs ETE-span-in-metres per
   feature with both measures, flag beyond `max(LENGTH_TOLERANCE_M, PCT*measure)`.
2. **crossing_no_node** (error) - pairwise point intersection not coincident with
   any node (Invariant 3). Catches I-91 under US-2.
3. **ghost_overlap** (info) - proximity concurrency of two routes (Invariant 4).
4. **near_miss_gap** (warning) - dangle near a non-incident line.
5. **window_overshoot** (info) - spine segment outside the ETE window.
Outputs: `flags_to_fc` (lon/lat), `write_summary` (markdown table with coords),
flags map layer + legend. Determinism: clip order + pair index order (Invariant 6).

## Dependencies
None new. Uses shapely buffer / intersection / distance.

## Verify when done (against sample_us2_stj.geojson)
- [ ] `python src/audit.py` runs clean; prints `flags: 10 total - 1 error, 6
      warning, 3 info`.
- [ ] The I-91 crossing is a single `crossing_no_node` ERROR (not auto-connected).
- [ ] The US-5 overlap is a `ghost_overlap` INFO annotation, NOT an error.
- [ ] The TH-40 near-miss is a `near_miss_gap` warning (~6.5 m).
- [ ] Spine 8.664 mi vs 8.659 reported as within tolerance (not a defect).
- [ ] `output/qa_summary.md` lists counts by severity + a coord table.
- [ ] Map shows a toggleable Flags layer colored by severity, popups carry the
      message.
- [ ] Re-running is byte-identical (flags.geojson + qa_summary.md + audit_map.html
      md5 unchanged).

## Note on synthetic data
The 5 `length_mismatch` warnings are expected ARTIFACTS: the synthetic ETE values
are round illustrative numbers that do not match the geometry. On the calibrated
real LRS these should largely clear; the check is what surfaces real miscalibration.