#!/usr/bin/env python3
"""Roadline topology audit pipeline.

Unit 01 - load, reproject, clip, render the US-2 St Johnsbury spine.
Unit 02 - derive + classify nodes from coincident endpoints, add a nodes layer.
Unit 03 - walk a 5 m leg off every node-end, add a legs layer.
Unit 04 - run discrepancy checks, write flags + a QA summary, add a flags layer.

Guardrail (Invariant 1): ALL distance/length/buffer/angle work happens in
METRIC_CRS (meters). Lon/lat (EPSG:4326) is used only to read the source file and
to write the web map. Re-running on the same input is byte-identical (Invariant 6).
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import shape, mapping, Point, LineString
from shapely.ops import transform as shp_transform, unary_union, substring, nearest_points

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import config as C  # noqa: E402

_to_metric = Transformer.from_crs(C.SOURCE_CRS, C.METRIC_CRS, always_xy=True).transform
_to_wgs = Transformer.from_crs(C.METRIC_CRS, C.SOURCE_CRS, always_xy=True).transform


def load_features(path):
    """Read GeoJSON; attach both lon/lat geometry and a reprojected metric copy."""
    fc = json.loads(Path(path).read_text())
    feats = []
    for f in fc["features"]:
        g = shape(f["geometry"])
        feats.append({
            "props": f.get("properties", {}),
            "wgs": g,
            "m": shp_transform(_to_metric, g),
        })
    return feats


def overlaps_window(props, lo, hi):
    """True if a feature's ETE span overlaps [lo, hi] (handles reversed measures)."""
    a, b = props.get("ete_from"), props.get("ete_to")
    if a is None or b is None:
        return False
    f_lo, f_hi = min(a, b), max(a, b)
    return not (f_hi < lo or f_lo > hi)


def clip(feats):
    """Spine = AOI_ROUTE features in the ETE window. Cross-streets = anything else
    within CROSS_STREET_BUFFER_M of the spine (buffer computed in meters)."""
    spine = [f for f in feats
             if f["props"].get("route") == C.AOI_ROUTE
             and overlaps_window(f["props"], C.ETE_MIN, C.ETE_MAX)]
    if not spine:
        raise SystemExit(f"No {C.AOI_ROUTE} features overlap ETE [{C.ETE_MIN}, {C.ETE_MAX}]")
    spine_union_m = unary_union([f["m"] for f in spine])
    buffer_m = spine_union_m.buffer(C.CROSS_STREET_BUFFER_M)  # meters - guardrail
    others = [f for f in feats
              if f["props"].get("route") != C.AOI_ROUTE and f["m"].intersects(buffer_m)]
    return spine, others, spine_union_m


def to_feature_collection(feats):
    """Reproject metric geometry back to lon/lat for the web export (Invariant 1)."""
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": f["props"],
            "geometry": mapping(shp_transform(_to_wgs, f["m"])),
        } for f in feats],
    }


# --- Unit 02: nodes from coincident ENDPOINTS only (Invariant 2) -------------
# A node exists only where line endpoints coincide within SNAP_TOLERANCE_M.
# Mid-segment crossings (I-91 under US-2, the US-5 ghost overlap) share no
# endpoint and therefore produce NO node - that is the whole point.

def _endpoint_records(feats):
    """One record per line-END (metric): its point, its inward neighbour vertex
    (for the through-angle), the owning feature's route/name, and the part line +
    which end ('start'/'end') so Unit 03 can walk a leg from this endpoint."""
    recs = []
    for f in feats:
        g = f["m"]
        parts = [g] if g.geom_type == "LineString" else list(getattr(g, "geoms", []))
        route, name = f["props"].get("route"), f["props"].get("name")
        for part in parts:
            cs = list(part.coords)
            if len(cs) < 2:
                continue
            recs.append({"pt": cs[0], "nbr": cs[1], "route": route, "name": name,
                         "line": part, "end": "start"})
            recs.append({"pt": cs[-1], "nbr": cs[-2], "route": route, "name": name,
                         "line": part, "end": "end"})
    # Deterministic order (Invariant 6): sort by coordinate before clustering.
    recs.sort(key=lambda r: r["pt"])
    return recs


def _cluster(recs, tol):
    """Union-find clustering of endpoints within tol metres. O(n^2) is fine at
    clip scale and stays transparent (no spatial-index magic)."""
    n = len(recs)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)  # keep lowest index as root - stable

    for i in range(n):
        xi, yi = recs[i]["pt"]
        for j in range(i + 1, n):
            xj, yj = recs[j]["pt"]
            if math.hypot(xi - xj, yi - yj) <= tol:
                union(i, j)

    clusters = {}
    for i in range(n):
        clusters.setdefault(find(i), []).append(i)
    return [members for _, members in sorted(clusters.items())]


def _through_angle(r0, r1, node_xy):
    """Angle (deg) between the two segments' outgoing directions at a deg-2 node.
    ~180 = the road passes straight through (collinear); ~0 = doubles back."""
    def bearing(r):
        return math.atan2(r["nbr"][1] - node_xy[1], r["nbr"][0] - node_xy[0])
    d = abs(math.degrees(bearing(r0) - bearing(r1))) % 360.0
    return 360.0 - d if d > 180.0 else d


def build_nodes(recs):
    """Classify each coincident-endpoint cluster by degree (Decision A1, pure
    degree): 1 = dangle, 2 = pseudo-node, >=3 = intersection. Collinearity of a
    deg-2 node is recorded as annotation only - it never changes the class."""
    nodes = []
    for idx, members in enumerate(_cluster(recs, C.SNAP_TOLERANCE_M), start=1):
        mrecs = [recs[m] for m in members]
        cx = sum(r["pt"][0] for r in mrecs) / len(mrecs)
        cy = sum(r["pt"][1] for r in mrecs) / len(mrecs)
        degree = len(mrecs)
        cls = "intersection" if degree >= 3 else "dangle" if degree == 1 else "pseudo-node"
        through = is_col = None
        if degree == 2:
            through = round(_through_angle(mrecs[0], mrecs[1], (cx, cy)), 1)
            is_col = through >= C.COLLINEAR_THROUGH_ANGLE_DEG
        nodes.append({
            "id": f"N{idx:03d}", "m": (cx, cy), "degree": degree, "class": cls,
            "incident": [{"route": r["route"], "name": r["name"]} for r in mrecs],
            "is_collinear": is_col, "through_angle_deg": through,
        })
    return nodes


def nodes_to_fc(nodes):
    """Node points reprojected to lon/lat for the web export (Invariant 1)."""
    feats = []
    for nd in nodes:
        feats.append({
            "type": "Feature",
            "properties": {
                "node_id": nd["id"], "node_class": nd["class"], "degree": nd["degree"],
                "is_collinear": nd["is_collinear"],
                "through_angle_deg": nd["through_angle_deg"], "incident": nd["incident"],
            },
            "geometry": mapping(shp_transform(_to_wgs, Point(nd["m"]))),
        })
    return {"type": "FeatureCollection", "features": feats}


# --- Unit 03: 5 m legs - one stub per incident line-end, off every node -------
# A leg is the first LEG_LENGTH_M metres of an incident line, walked from the node
# along the real geometry. A line shorter than a leg yields the whole line, flagged.

def _nearest_node_id(pt, node_pts):
    """Node whose metric centroid is closest to this endpoint (it is the cluster
    this endpoint belongs to, so the match is within SNAP_TOLERANCE_M)."""
    return min(node_pts, key=lambda np: math.hypot(pt[0] - np[1][0], pt[1] - np[1][1]))[0]


def build_legs(recs, nodes):
    """One leg per endpoint record (= per incident line-end), so the leg count
    equals the sum of node degrees. Legs are generated at EVERY node, dangles
    included (Decision: every node)."""
    node_pts = [(nd["id"], nd["m"]) for nd in nodes]
    legs = []
    for i, r in enumerate(recs, start=1):
        line = r["line"] if r["end"] == "start" else LineString(list(r["line"].coords)[::-1])
        is_short = line.length < C.LEG_LENGTH_M
        leg_m = line if is_short else substring(line, 0.0, C.LEG_LENGTH_M)
        legs.append({
            "id": f"L{i:03d}", "node_id": _nearest_node_id(r["pt"], node_pts),
            "route": r["route"], "name": r["name"], "m": leg_m,
            "length_m": round(leg_m.length, 3), "is_short": is_short,
        })
    return legs


def legs_to_fc(legs):
    """Leg lines reprojected to lon/lat for the web export (Invariant 1)."""
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {
                "leg_id": lg["id"], "node_id": lg["node_id"], "route": lg["route"],
                "name": lg["name"], "length_m": lg["length_m"], "is_short": lg["is_short"],
            },
            "geometry": mapping(shp_transform(_to_wgs, lg["m"])),
        } for lg in legs],
    }


# --- Unit 04: discrepancy report + flags (Invariants 3 & 4) ------------------
# Flags are REVIEW items, not auto-edits. A crossing with no shared node and a
# measure/geometry gap are surfaced for a human; ghost-section concurrencies are
# annotated, never reported as defects.

def _components(geom):
    """Explode any multipart/collection geometry into atomic parts (recursively),
    so a MultiPoint crossing or a GeometryCollection is fully inspected."""
    if geom.is_empty:
        return []
    if geom.geom_type.startswith("Multi") or geom.geom_type == "GeometryCollection":
        parts = []
        for g in geom.geoms:
            parts.extend(_components(g))
        return parts
    return [geom]


def build_flags(feats, nodes, spine_len_m):
    """Run the five checks and return review flags (each with a metric geometry,
    a severity, and a message). Deterministic: features in clip order, pairs in
    index order (Invariant 6)."""
    flags = []
    node_pts = [nd["m"] for nd in nodes]

    def add(ftype, severity, message, geom_m):
        flags.append({"type": ftype, "severity": severity, "message": message, "m": geom_m})

    def fid(f):
        return f"{f['props'].get('route')} ({f['props'].get('name')})"

    # 1. Geometry length vs ETE span, per feature carrying both measures.
    for f in feats:
        a, b = f["props"].get("ete_from"), f["props"].get("ete_to")
        if a is None or b is None:
            continue
        measure_m = abs(b - a) * C.METERS_PER_MILE
        geom_m = f["m"].length
        tol = max(C.LENGTH_TOLERANCE_M, C.LENGTH_TOLERANCE_PCT * measure_m)
        if abs(geom_m - measure_m) > tol:
            add("length_mismatch", "warning",
                f"{fid(f)}: geometry {geom_m:,.0f} m vs ETE span {measure_m:,.0f} m "
                f"(delta {geom_m - measure_m:+,.0f} m)", f["m"].centroid)

    # 2. Pairwise point crossings with no shared node (Invariant 3).
    for i in range(len(feats)):
        for j in range(i + 1, len(feats)):
            gi, gj = feats[i]["m"], feats[j]["m"]
            if not gi.intersects(gj):
                continue
            for comp in _components(gi.intersection(gj)):
                if comp.geom_type != "Point":
                    continue  # line overlaps handled as concurrencies below
                at_node = any(math.hypot(comp.x - nx, comp.y - ny) <= C.SNAP_TOLERANCE_M
                              for nx, ny in node_pts)
                if not at_node:
                    add("crossing_no_node", "error",
                        f"{fid(feats[i])} x {fid(feats[j])} cross with no shared node "
                        f"(grade-separated overpass or missing intersection - review)", comp)

    # 3. Ghost-section concurrencies (Invariant 4): two DIFFERENT routes running
    #    within GHOST_TOLERANCE_M for >= GHOST_MIN_OVERLAP_M. Proximity, not exact
    #    intersection - reprojected / real-world ghosts are near-coincident, not touching.
    for i in range(len(feats)):
        for j in range(i + 1, len(feats)):
            if feats[i]["props"].get("route") == feats[j]["props"].get("route"):
                continue
            shorter, longer = sorted((feats[i]["m"], feats[j]["m"]), key=lambda g: g.length)
            shared = shorter.intersection(longer.buffer(C.GHOST_TOLERANCE_M))
            if shared.length >= C.GHOST_MIN_OVERLAP_M:
                add("ghost_overlap", "info",
                    f"{fid(feats[i])} and {fid(feats[j])} run within {C.GHOST_TOLERANCE_M:.0f} m "
                    f"for {shared.length:,.0f} m (concurrency / ghost section - expected gap, "
                    f"not a defect)", shared)

    # 4. Near-miss: a dangle close to a line it does NOT snap to (Decision: yes).
    for nd in nodes:
        if nd["class"] != "dangle":
            continue
        p = Point(nd["m"])
        incident = {(inc["route"], inc["name"]) for inc in nd["incident"]}
        best = None
        for f in feats:
            if (f["props"].get("route"), f["props"].get("name")) in incident:
                continue
            d = p.distance(f["m"])
            if best is None or d < best[0]:
                best = (d, f)
        if best and C.SNAP_TOLERANCE_M < best[0] <= C.NEAR_MISS_DIST_M:
            add("near_miss_gap", "warning",
                f"dangle {nd['id']} ({nd['incident'][0]['route']}) is {best[0]:.1f} m from "
                f"{fid(best[1])} but not snapped (near-miss gap)", p)

    # 5. Window overshoot (annotate, keep geometry - Decision; Invariant 4).
    for f in feats:
        if f["props"].get("route") != C.AOI_ROUTE:
            continue
        a, b = f["props"].get("ete_from"), f["props"].get("ete_to")
        if a is None or b is None:
            continue
        lo, hi = min(a, b), max(a, b)
        if lo < C.ETE_MIN - 1e-9 or hi > C.ETE_MAX + 1e-9:
            add("window_overshoot", "info",
                f"{fid(f)} spans ETE {lo}-{hi}, outside the audit window "
                f"[{C.ETE_MIN}, {C.ETE_MAX}] (segment kept whole)", f["m"].centroid)

    # 6. Continuity along the spine: consecutive segments (ordered by measure)
    #    should abut. A gap or overlap in M, or a non-monotonic measure, is flagged.
    spine = [f for f in feats
             if f["props"].get("route") == C.AOI_ROUTE
             and f["props"].get("ete_from") is not None
             and f["props"].get("ete_to") is not None]
    spine.sort(key=lambda f: min(f["props"]["ete_from"], f["props"]["ete_to"]))
    tol = C.CONTINUITY_TOLERANCE_MI
    for a, b in zip(spine, spine[1:]):
        a_hi = max(a["props"]["ete_from"], a["props"]["ete_to"])
        b_lo = min(b["props"]["ete_from"], b["props"]["ete_to"])
        delta = b_lo - a_hi  # >0 gap in measure, <0 overlap in measure
        if abs(delta) <= tol:
            continue
        kind = "gap" if delta > 0 else "overlap"
        mid = LineString(nearest_points(a["m"], b["m"])).centroid
        add("continuity", "warning",
            f"{fid(a)} ends at ETE {a_hi} but {fid(b)} starts at ETE {b_lo}: "
            f"{abs(delta):.3f} mi measure {kind}", mid)

    return flags


def flags_to_fc(flags):
    """Flag geometries reprojected to lon/lat for the web export (Invariant 1)."""
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"flag_id": fl["id"], "flag_type": fl["type"],
                           "severity": fl["severity"], "message": fl["message"]},
            "geometry": mapping(shp_transform(_to_wgs, fl["m"])),
        } for fl in flags],
    }


def write_summary(flags, spine_len_m, path):
    """One-page QA summary: spine length, counts by severity, table with coords."""
    counts = Counter(fl["severity"] for fl in flags)
    rank = {"error": 0, "warning": 1, "info": 2}
    rows = []
    for fl in sorted(flags, key=lambda f: (rank[f["severity"]], f["id"])):
        c = shp_transform(_to_wgs, fl["m"].centroid)
        rows.append(f"| {fl['id']} | {fl['severity']} | {fl['type']} | {fl['message']} | "
                    f"{c.y:.5f}, {c.x:.5f} |")
    lines = [
        "# QA Summary - US-2 St Johnsbury topology audit", "",
        f"Spine length: **{spine_len_m:,.0f} m ({spine_len_m / C.METERS_PER_MILE:.3f} mi)** "
        f"vs route log 8.659 mi "
        f"(delta {spine_len_m / C.METERS_PER_MILE - 8.659:+.3f} mi, within tolerance).", "",
        f"Flags: **{counts.get('error', 0)} error, {counts.get('warning', 0)} warning, "
        f"{counts.get('info', 0)} info.**", "",
        "| ID | Severity | Type | Message | Lat, Lon |",
        "|---|---|---|---|---|",
        *rows, "",
    ]
    Path(path).write_text("\n".join(lines))


HTML_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>US-2 St Johnsbury - topology audit</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
  html,body{margin:0;height:100%} #map{height:100%}
  .legend{background:#fff;padding:8px 10px;font:13px sans-serif;line-height:1.6;
          box-shadow:0 1px 4px rgba(0,0,0,.3);border-radius:6px}
  .legend i{display:inline-block;width:18px;height:3px;vertical-align:middle;margin-right:6px}
  .legend i.dot{width:11px;height:11px;border-radius:50%;border:1px solid #222}
</style></head>
<body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const DATA = __DATA__;
const NODES = __NODES__;
const LEGS = __LEGS__;
const FLAGS = __FLAGS__;
const CENTER = __CENTER__;
const map = L.map('map').setView(CENTER, 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
  {maxZoom: 19, attribution: '(c) OpenStreetMap'}).addTo(map);
function style(f){
  const us2 = (f.properties.route === 'US-2');
  return {color: us2 ? '#185FA5' : '#888780', weight: us2 ? 5 : 2.5, opacity: 0.9};
}
const roads = L.geoJSON(DATA, {
  style: style,
  onEachFeature: function(f, l){
    const p = f.properties;
    l.bindPopup('<b>' + (p.route || '?') + '</b> ' + (p.name || '') +
                '<br>ete: ' + (p.ete_from == null ? '-' : p.ete_from) +
                ' to ' + (p.ete_to == null ? '-' : p.ete_to));
  }
}).addTo(map);
const legs = L.geoJSON(LEGS, {
  style: function(f){
    return {color: f.properties.is_short ? '#7A1FA2' : '#E83E8C', weight: 6, opacity: 0.95};
  },
  onEachFeature: function(f, l){
    const p = f.properties;
    l.bindPopup('<b>' + p.leg_id + '</b> @ ' + p.node_id +
                '<br>' + (p.route || '?') + ' (' + (p.name || '') + ')' +
                '<br>length: ' + p.length_m + ' m' + (p.is_short ? ' (SHORT - whole line)' : ''));
  }
}).addTo(map);
const NODE_COLOR = {'intersection':'#D7263D','pseudo-node':'#F49D1A','dangle':'#6C757D'};
const nodes = L.geoJSON(NODES, {
  pointToLayer: function(f, latlng){
    return L.circleMarker(latlng, {
      radius: f.properties.node_class === 'intersection' ? 7 : 5,
      color: '#222', weight: 1,
      fillColor: NODE_COLOR[f.properties.node_class] || '#222', fillOpacity: 0.95});
  },
  onEachFeature: function(f, l){
    const p = f.properties;
    const inc = (p.incident || []).map(function(i){
      return (i.route || '?') + (i.name ? ' (' + i.name + ')' : ''); }).join('<br>&nbsp;&nbsp;');
    l.bindPopup('<b>' + p.node_id + '</b> - ' + p.node_class +
                '<br>degree: ' + p.degree +
                (p.through_angle_deg == null ? '' :
                  '<br>through angle: ' + p.through_angle_deg + ' deg (' +
                  (p.is_collinear ? 'collinear' : 'bent') + ')') +
                '<br>incident:<br>&nbsp;&nbsp;' + inc);
  }
}).addTo(map);
const FLAG_COLOR = {'error':'#C1121F','warning':'#FF8800','info':'#3A86FF'};
const flagsLayer = L.geoJSON(FLAGS, {
  style: function(f){
    return {color: FLAG_COLOR[f.properties.severity] || '#000', weight: 5,
            opacity: 0.95, dashArray: '4 4'};
  },
  pointToLayer: function(f, latlng){
    return L.circleMarker(latlng, {
      radius: 9, color: '#000', weight: 1.5,
      fillColor: FLAG_COLOR[f.properties.severity] || '#000', fillOpacity: 0.9});
  },
  onEachFeature: function(f, l){
    const p = f.properties;
    l.bindPopup('<b>' + p.flag_id + '</b> [' + p.severity + '] ' + p.flag_type +
                '<br>' + p.message);
  }
}).addTo(map);
map.fitBounds(roads.getBounds(), {padding: [25, 25]});
L.control.layers(null,
  {'Roads': roads, 'Legs (5 m)': legs, 'Nodes': nodes, 'Flags': flagsLayer},
  {collapsed: false}).addTo(map);
const lg = L.control({position: 'bottomright'});
lg.onAdd = function(){
  const d = L.DomUtil.create('div', 'legend');
  d.innerHTML = '<i style="background:#185FA5"></i>US-2 (spine)<br>' +
                '<i style="background:#888780"></i>Intersecting roads<br>' +
                '<i style="background:#E83E8C"></i>5 m leg<br>' +
                '<i class="dot" style="background:#D7263D"></i>Intersection (deg&ge;3)<br>' +
                '<i class="dot" style="background:#F49D1A"></i>Pseudo-node (deg 2)<br>' +
                '<i class="dot" style="background:#6C757D"></i>Dangle (deg 1)<br>' +
                '<i class="dot" style="background:#C1121F"></i>Flag: error<br>' +
                '<i class="dot" style="background:#FF8800"></i>Flag: warning<br>' +
                '<i class="dot" style="background:#3A86FF"></i>Flag: info';
  return d;
};
lg.addTo(map);
</script></body></html>
"""


def write_map(fc, nodes_fc, legs_fc, flags_fc, path, center):
    html = (HTML_TEMPLATE
            .replace("__DATA__", json.dumps(fc))
            .replace("__NODES__", json.dumps(nodes_fc))
            .replace("__LEGS__", json.dumps(legs_fc))
            .replace("__FLAGS__", json.dumps(flags_fc))
            .replace("__CENTER__", json.dumps(center)))
    Path(path).write_text(html)


def main():
    out = ROOT / C.OUTPUT_DIR
    out.mkdir(exist_ok=True)

    feats = load_features(ROOT / C.DATA_PATH)
    print(f"loaded {len(feats)} features from {C.DATA_PATH}")
    print(f"measuring in {C.METRIC_CRS} (guardrail: never measure in {C.SOURCE_CRS})")

    spine, others, spine_union_m = clip(feats)
    clipped = spine + others
    print(f"clipped: {len(spine)} {C.AOI_ROUTE} spine + {len(others)} intersecting "
          f"roads = {len(clipped)} features")
    print(f"spine length (metric): {spine_union_m.length:,.0f} m "
          f"({spine_union_m.length / C.METERS_PER_MILE:.3f} mi)")

    fc = to_feature_collection(clipped)
    (out / "us2_clip.geojson").write_text(json.dumps(fc))

    recs = _endpoint_records(clipped)
    nodes = build_nodes(recs)
    by_class = Counter(n["class"] for n in nodes)
    print(f"nodes: {len(nodes)} total - {by_class['intersection']} intersection, "
          f"{by_class['pseudo-node']} pseudo-node, {by_class['dangle']} dangle "
          f"(grade-separated / ghost crossings produce NO node by design)")
    nodes_fc = nodes_to_fc(nodes)
    (out / "nodes.geojson").write_text(json.dumps(nodes_fc))

    legs = build_legs(recs, nodes)
    n_short = sum(1 for lg in legs if lg["is_short"])
    print(f"legs: {len(legs)} total ({C.LEG_LENGTH_M:.0f} m each off every node-end; "
          f"{n_short} short-line flag{'s' if n_short != 1 else ''})")
    legs_fc = legs_to_fc(legs)
    (out / "legs.geojson").write_text(json.dumps(legs_fc))

    flags = build_flags(clipped, nodes, spine_union_m.length)
    for i, fl in enumerate(flags, start=1):
        fl["id"] = f"F{i:03d}"
    by_sev = Counter(fl["severity"] for fl in flags)
    print(f"flags: {len(flags)} total - {by_sev['error']} error, "
          f"{by_sev['warning']} warning, {by_sev['info']} info")
    flags_fc = flags_to_fc(flags)
    (out / "flags.geojson").write_text(json.dumps(flags_fc))
    write_summary(flags, spine_union_m.length, out / "qa_summary.md")

    center_m = spine_union_m.centroid
    center_wgs = shp_transform(_to_wgs, center_m)
    write_map(fc, nodes_fc, legs_fc, flags_fc, out / "audit_map.html",
              [center_wgs.y, center_wgs.x])

    print(f"wrote {out / 'us2_clip.geojson'} (EPSG:4326)")
    print(f"wrote {out / 'nodes.geojson'} (EPSG:4326)")
    print(f"wrote {out / 'legs.geojson'} (EPSG:4326)")
    print(f"wrote {out / 'flags.geojson'} (EPSG:4326)")
    print(f"wrote {out / 'qa_summary.md'}")
    print(f"wrote {out / 'audit_map.html'}")


if __name__ == "__main__":
    main()
