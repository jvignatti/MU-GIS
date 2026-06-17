# Roadline Topology Audit — configuration.
# Every tunable lives here. No hardcoded CRS codes, measures, or thresholds elsewhere.

# --- Coordinate reference systems (Invariant 1) -----------------------------
SOURCE_CRS = "EPSG:4326"    # GeoJSON lon/lat, degrees. NEVER measure distance in this.
METRIC_CRS = "EPSG:32145"   # NAD83 / Vermont (meters). ALL length/buffer/leg work here.

# --- Area of interest: US-2 through St Johnsbury (route log U002-0311) -------
AOI_ROUTE = "US-2"
ETE_MIN = 110.326           # Danville town line
ETE_MAX = 118.985           # Kirby town line
CROSS_STREET_BUFFER_M = 50.0  # capture intersecting roads within this distance of the spine

# --- Leg rule (Invariant 5: one constant, not a rule engine) ----------------
LEG_LENGTH_M = 5.0

# --- Node identification (used from Unit 02 on) -----------------------------
SNAP_TOLERANCE_M = 0.5      # two endpoints within this distance are the same node
COLLINEAR_THROUGH_ANGLE_DEG = 170.0  # a degree-2 node whose two segments pass straight
                                     # through (angle >= this) is ANNOTATED is_collinear.
                                     # Annotation only - it does NOT change the node class.
                                     # Classification is pure-degree (Decision A1): deg 1 =
                                     # dangle, deg 2 = pseudo-node, deg >=3 = intersection.

# --- Discrepancy thresholds (used from Unit 04 on) --------------------------
LENGTH_TOLERANCE_PCT = 0.01  # flag if |geometry - measure| exceeds this fraction...
LENGTH_TOLERANCE_M = 2.0     # ...or this many meters, whichever is larger
NEAR_MISS_DIST_M = 10.0      # a dangle this close to a line it does NOT snap to is a
                             # near-miss gap (beyond SNAP_TOLERANCE_M, within this)
METERS_PER_MILE = 1609.344   # ETE measure is in miles; convert before comparing to metres
# Ghost-section / concurrency detection (Invariant 4). Two different routes that run
# within GHOST_TOLERANCE_M of each other for at least GHOST_MIN_OVERLAP_M are a
# concurrency - annotated, never a defect. Proximity not exact intersection, because
# reprojection and real-world digitizing leave near-coincident (not touching) lines.
GHOST_TOLERANCE_M = 1.0      # lateral separation still counted as "shared pavement"
GHOST_MIN_OVERLAP_M = 25.0   # minimum shared length to call it a concurrency
CONTINUITY_TOLERANCE_MI = 0.005  # measure gap/overlap between consecutive spine segments
                                 # beyond this (miles, ~8 m) is a continuity flag

# --- Paths ------------------------------------------------------------------
DATA_PATH = "data/sample_us2_stj.geojson"  # swap for the real LRS_Route_ete.geojson
OUTPUT_DIR = "output"
