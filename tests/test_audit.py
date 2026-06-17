"""Pin the synthetic pipeline's verified outputs so the real-data adapter (Unit 05)
cannot silently regress Units 01-04. Run: python -m pytest tests/ -q

These import the pipeline functions directly (no file writes) and exercise the same
sample the build was verified against.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import audit  # noqa: E402
import config as C  # noqa: E402


def _pipeline():
    """Run load -> clip -> nodes -> legs -> flags on the sample, return everything."""
    feats = audit.load_features(ROOT / C.DATA_PATH)
    spine, others, spine_union_m = audit.clip(feats)
    clipped = spine + others
    recs = audit._endpoint_records(clipped)
    nodes = audit.build_nodes(recs)
    legs = audit.build_legs(recs, nodes)
    flags = audit.build_flags(clipped, nodes, spine_union_m.length)
    for i, fl in enumerate(flags, start=1):
        fl["id"] = f"F{i:03d}"
    return dict(feats=feats, clipped=clipped, spine=spine, others=others,
                spine_len_m=spine_union_m.length, nodes=nodes, legs=legs, flags=flags)


# --- Unit 01: load + clip ----------------------------------------------------

def test_clip_counts_and_spine_length():
    r = _pipeline()
    assert len(r["spine"]) == 4
    assert len(r["others"]) == 5
    assert len(r["clipped"]) == 9
    miles = r["spine_len_m"] / C.METERS_PER_MILE
    assert abs(miles - 8.659) < 0.05  # within tolerance of the route log


def test_export_is_lonlat():
    r = _pipeline()
    fc = audit.to_feature_collection(r["clipped"])
    x = fc["features"][0]["geometry"]["coordinates"][0][0]
    assert -73 < x < -71  # Vermont longitude, i.e. reprojected back to lon/lat


# --- Unit 02: nodes ----------------------------------------------------------

def test_node_count_and_classes():
    nodes = _pipeline()["nodes"]
    by_class = Counter(n["class"] for n in nodes)
    assert len(nodes) == 13
    assert by_class["intersection"] == 2
    assert by_class["pseudo-node"] == 1
    assert by_class["dangle"] == 10


def test_pseudo_node_is_collinear():
    nodes = _pipeline()["nodes"]
    pseudo = [n for n in nodes if n["class"] == "pseudo-node"]
    assert len(pseudo) == 1
    assert pseudo[0]["is_collinear"] is True
    assert pseudo[0]["through_angle_deg"] >= C.COLLINEAR_THROUGH_ANGLE_DEG


def test_grade_separated_crossing_makes_no_node():
    # I-91 and US-5 cross / overlap US-2 mid-segment: their endpoints are dangles,
    # never intersections (Invariant 2).
    nodes = _pipeline()["nodes"]
    for route in ("I-91", "US-5"):
        incident = [n for n in nodes
                    if any(i["route"] == route for i in n["incident"])]
        assert incident, f"expected {route} endpoints present"
        assert all(n["class"] == "dangle" for n in incident), \
            f"{route} should produce only dangles, no node"


# --- Unit 03: legs -----------------------------------------------------------

def test_leg_count_equals_sum_of_degrees():
    r = _pipeline()
    legs, nodes = r["legs"], r["nodes"]
    assert len(legs) == sum(n["degree"] for n in nodes) == 18


def test_legs_are_five_metres():
    legs = _pipeline()["legs"]
    assert all(abs(lg["length_m"] - C.LEG_LENGTH_M) < 1e-6
               for lg in legs if not lg["is_short"])
    assert sum(lg["is_short"] for lg in legs) == 0


# --- Unit 04: flags ----------------------------------------------------------

def test_flag_taxonomy():
    flags = _pipeline()["flags"]
    by_type = Counter(fl["type"] for fl in flags)
    by_sev = Counter(fl["severity"] for fl in flags)
    assert len(flags) == 10
    assert by_sev == Counter({"warning": 6, "info": 3, "error": 1})
    assert by_type["crossing_no_node"] == 1   # I-91 under US-2 (Invariant 3)
    assert by_type["ghost_overlap"] == 1       # US-5 concurrency (Invariant 4)
    assert by_type["near_miss_gap"] == 1       # TH-40 ~6.5 m off US-2
    assert by_type["window_overshoot"] == 2
    assert by_type["length_mismatch"] == 5     # synthetic ETE artifacts
    assert by_type["continuity"] == 0          # synthetic spine is contiguous


def test_i91_is_an_error_not_a_node():
    flags = _pipeline()["flags"]
    crossings = [fl for fl in flags if fl["type"] == "crossing_no_node"]
    assert len(crossings) == 1
    assert crossings[0]["severity"] == "error"
    assert "I-91" in crossings[0]["message"]


def test_us5_is_annotation_not_defect():
    flags = _pipeline()["flags"]
    ghosts = [fl for fl in flags if fl["type"] == "ghost_overlap"]
    assert len(ghosts) == 1
    assert ghosts[0]["severity"] == "info"  # never an error - Invariant 4


# --- Invariant 6: determinism ------------------------------------------------

def test_outputs_are_deterministic():
    a, b = _pipeline(), _pipeline()
    assert json.dumps(audit.nodes_to_fc(a["nodes"])) == json.dumps(audit.nodes_to_fc(b["nodes"]))
    assert json.dumps(audit.legs_to_fc(a["legs"])) == json.dumps(audit.legs_to_fc(b["legs"]))
    assert json.dumps(audit.flags_to_fc(a["flags"])) == json.dumps(audit.flags_to_fc(b["flags"]))
