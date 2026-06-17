# CLAUDE.md - Roadline Topology Audit

Read this file at the start of every session, then `context/architecture.md` (the
invariants), `context/constraints.md` (data limits, complexity, open decisions), and
`context/progress-tracker.md` (where we are). Do not skip them. `README.md` is the
public front page; `tests/` pins the verified synthetic outputs (`python -m pytest tests/`).

## What we are building
A small, reproducible Python pipeline that takes a road-centerline GeoJSON (VTrans
LRS, the `ete` measure) and, for a clipped test area, produces:
1. classified nodes - intersection / pseudo-node / dangle,
2. 5 m legs off each node,
3. a discrepancy report - length, continuity, crossings-without-a-node, ghost sections,
and renders all of it on a localhost Leaflet map for visual audit.

Test area: US-2 through St Johnsbury, VT - Danville town line to Kirby town line
(route log U002-0311, ETE 110.326 to 118.985, ~8.659 mi).

## Invariants - never violate (full reasoning in context/architecture.md)
1. Never measure in degrees. Reproject to EPSG:32145 (meters) before any
   length / distance / buffer / leg operation. Lon/lat (EPSG:4326) is only for the
   final web export.
2. A node exists only where line ENDPOINTS coincide (within SNAP_TOLERANCE_M).
   Never invent a node from a mid-segment line crossing - that is what keeps
   grade-separated crossings (I-91 under US-2) node-free.
3. Only at-grade endpoints share a node. A crossing with no shared endpoint is
   FLAGGED for review, never auto-connected.
4. Measure != geometry is a review flag, not an auto-error. Ghost sections and
   concurrencies produce expected geometry gaps - annotate, do not report as defects.
5. The leg length is one named constant (LEG_LENGTH_M). The future exception rule is
   a swap, not a rewrite. Do not build a rule engine now.
6. Read source data, never modify it. All outputs go to `output/`. Re-running on the
   same input must be byte-identical.

## How we work (Karpathy)
- One unit at a time, one change per step. Implement exactly the current spec; nothing
  speculative.
- Before coding a unit, state assumptions and trade-offs. If multiple interpretations
  exist, surface them - do not pick silently.
- Every unit ends with a visible, verifiable result on the localhost map AND the verify
  checklist in its spec passing.
- Surgical edits: touch only what the current unit requires. Do not refactor working code.

## Layout
`src/` code (`audit.py` pipeline, `config.py` tunables), `context/` planning docs
(architecture, build-plan, progress-tracker, project-overview) with per-unit specs under
`context/specs/`, `data/` read-only source, `output/` generated artifacts, `docs/` the
VTrans user guide. Run everything from the project root.

## Build plan (context/build-plan.md)
- [x] 01 - load + reproject + clip + render spine
- [x] 02 - generate + classify nodes
- [x] 03 - generate 5 m legs
- [x] 04 - discrepancy report + flags layer

## Run
```
pip install -r requirements.txt
python src/audit.py
python -m http.server -d output 8000   # then open http://localhost:8000/audit_map.html
```
`audit_map.html` is self-contained (data embedded), so it also opens by double-click;
the local server is only needed for the OpenStreetMap basemap tiles.

## Data
Currently runs on `data/sample_us2_stj.geojson`, a synthetic stand-in encoding the real
complications (at-grade X, pseudo-node split, near-miss dangle, grade-separated I-91
crossing, US-5 ghost-section overlap). The real VTrans file is present at
`data/LRS_Route_ete_geojson.geojson`; point `DATA_PATH` in `src/config.py` at it when
ready - no code change required. Confirm its fields against the open questions in
context/progress-tracker.md first (the synthetic file assumes `route` / `name` /
`ete_from` / `ete_to`, no Z).

## Protected files - do not modify without explicit instruction
- `data/` (source data is read-only)
- `context/architecture.md` invariants (change only with a stated reason)
