# Roadline Topology Audit

A small, reproducible Python pipeline that audits a road-centerline GeoJSON (VTrans
LRS, the `ete` measure) for topology and measure discrepancies, and renders the result
on a localhost Leaflet map for visual review.

For a clipped test area it produces:

1. **Classified nodes** — intersection / pseudo-node / dangle, derived only from
   coincident line **endpoints**.
2. **5 m legs** — a short stub of every incident line at each node.
3. **A discrepancy report** — length vs measure, continuity, crossings without a node,
   ghost-section concurrencies, near-miss gaps — as a flags layer plus a one-page QA
   summary.

**Test area:** US-2 through St Johnsbury, VT — Danville town line to Kirby town line
(route log U002-0311, ETE 110.326 → 118.985, ≈ 8.659 mi).

![layers: roads, 5 m legs, nodes, flags](docs/screenshot.png)
<!-- screenshot optional; the map is generated at output/audit_map.html -->

## Quick start

```bash
pip install -r requirements.txt
python src/audit.py
python -m http.server -d output 8000   # open http://localhost:8000/audit_map.html
```

`audit_map.html` is self-contained (all data embedded), so it also opens by
double-click; the local server is only needed for the OpenStreetMap basemap tiles.

## What a run produces (in `output/`, git-ignored, regenerated each run)

| File | Contents |
|---|---|
| `us2_clip.geojson` | the clipped spine + cross-streets (lon/lat) |
| `nodes.geojson` | classified nodes with degree, incidence, collinearity |
| `legs.geojson` | one 5 m leg per incident line-end |
| `flags.geojson` | review flags, colored by severity |
| `qa_summary.md` | spine length + flag counts by severity, with coordinates |
| `audit_map.html` | self-contained Leaflet map of all four layers |

On the bundled synthetic data a clean run reports **13 nodes** (2 intersection,
1 pseudo-node, 10 dangle), **18 legs** (all 5.000 m), and **10 flags**
(1 error, 6 warning, 3 info).

## How it works

```
load GeoJSON ──▶ reproject to metres ──▶ clip to test area
   (EPSG:4326)        (EPSG:32145)        (route by ETE window + buffer)
        │
        ▼
   nodes (coincident endpoints)  ──▶  5 m legs  ──▶  discrepancy flags
        │                                                   │
        └───────────────▶ reproject back to lon/lat ◀───────┘
                                   │
                                   ▼
                       self-contained Leaflet map
```

Stack: **Shapely** (geometry/GEOS) + **pyproj** (projection/PROJ) + the standard-library
`json`. Deliberately no GeoPandas/GDAL, so it installs anywhere with `pip` and stays
transparent. See [`context/architecture.md`](context/architecture.md).

## The invariants (hard rules)

1. **Never measure in degrees.** All length/distance/buffer/angle work happens in
   EPSG:32145 (metres); lon/lat is only for reading and the web export.
2. **Nodes only from coincident endpoints** — never from a mid-segment crossing. This is
   what keeps grade-separated crossings (I-91 under US-2) node-free.
3. **Only at-grade endpoints share a node;** ambiguous crossings are *flagged*, never
   auto-connected.
4. **Measure ≠ geometry is a review flag, not a defect.** Ghost-section concurrencies are
   annotated, not "fixed".
5. **The leg length is one constant** (`LEG_LENGTH_M`), not a rule engine.
6. **Source is read-only; runs are idempotent** — re-running on the same input is
   byte-identical.

Full reasoning and the real-world data constraints are in
[`context/constraints.md`](context/constraints.md).

## Data

Runs by default on `data/sample_us2_stj.geojson`, a synthetic stand-in that encodes the
real complications (at-grade X, collinear pseudo-node split, near-miss dangle,
grade-separated I-91 crossing, US-5 ghost-section overlap). The real VTrans export is at
`data/LRS_Route_ete_geojson.geojson`; wiring it requires a field adapter and a
measure-cut — see the **Real-data constraints** section of
[`context/constraints.md`](context/constraints.md). `data/` is read-only.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

The tests pin the synthetic pipeline's expected outputs (node/leg/flag counts, the I-91
crossing, the US-5 ghost, determinism) so the real-data adapter can be built without
silently regressing Units 01–04.

## Repository layout

```
src/        audit.py (pipeline), config.py (every tunable)
context/    architecture.md, build-plan.md, progress-tracker.md, project-overview.md,
            constraints.md, and per-unit specs under context/specs/
data/       read-only source GeoJSON (synthetic + real)
output/     generated artifacts (git-ignored)
docs/       VTrans Road Centerline user guide
tests/      pytest suite pinning the synthetic outputs
```

## Project status

Units 01–04 (load/clip/render, nodes, legs, discrepancy report) are complete and verified
on the synthetic data. The next unit is the **real-data adapter** (field mapping +
measure-cut), specced in [`context/constraints.md`](context/constraints.md) and
[`context/progress-tracker.md`](context/progress-tracker.md).

## License

MIT — see [LICENSE](LICENSE).
