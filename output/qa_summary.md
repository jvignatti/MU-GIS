# QA Summary - US-2 St Johnsbury topology audit

Spine length: **13,944 m (8.664 mi)** vs route log 8.659 mi (delta +0.005 mi, within tolerance).

Flags: **1 error, 6 warning, 3 info.**

| ID | Severity | Type | Message | Lat, Lon |
|---|---|---|---|---|
| F006 | error | crossing_no_node | US-2 (US-2 (downtown)) x I-91 (I-91 (grade separated)) cross with no shared node (grade-separated overpass or missing intersection - review) | 44.42057, -72.00003 |
| F001 | warning | length_mismatch | US-2 (US-2 (west)): geometry 3,187 m vs ETE span 1,609 m (delta +1,578 m) | 44.41850, -72.08000 |
| F002 | warning | length_mismatch | US-2 (US-2 (approach)): geometry 3,187 m vs ETE span 4,828 m (delta -1,641 m) | 44.41950, -72.04000 |
| F003 | warning | length_mismatch | US-2 (US-2 (downtown)): geometry 2,789 m vs ETE span 4,828 m (delta -2,039 m) | 44.42050, -72.00250 |
| F004 | warning | length_mismatch | US-2 (US-2 (east)): geometry 4,779 m vs ETE span 4,023 m (delta +756 m) | 44.42050, -71.95500 |
| F005 | warning | length_mismatch | US-5 (US-5 (ghost overlap)): geometry 638 m vs ETE span 183 m (delta +454 m) | 44.42074, -71.99400 |
| F008 | warning | near_miss_gap | dangle N011 (TH-40) is 6.5 m from US-2 (US-2 (east)) but not snapped (near-miss gap) | 44.42078, -71.97520 |
| F007 | info | ghost_overlap | US-2 (US-2 (downtown)) and US-5 (US-5 (ghost overlap)) run within 1 m for 638 m (concurrency / ghost section - expected gap, not a defect) | 44.42074, -71.99400 |
| F009 | info | window_overshoot | US-2 (US-2 (west)) spans ETE 110.0-111.0, outside the audit window [110.326, 118.985] (segment kept whole) | 44.41850, -72.08000 |
| F010 | info | window_overshoot | US-2 (US-2 (east)) spans ETE 117.0-119.5, outside the audit window [110.326, 118.985] (segment kept whole) | 44.42050, -71.95500 |
