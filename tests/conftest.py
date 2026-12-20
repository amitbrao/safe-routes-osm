"""A tiny made-up OpenStreetMap file around one school, with known answers.

Layout (school at the centre, X = intersection):

          Oak St   Ash St
            |        |
  Main St --X--------X--   (secondary road, runs east-west through the school)
            |        |

* Oak St and Ash St: residential, running north-south, 300 m apart.
* Oak St has ``sidewalk=both`` on it.
* Ash St has nothing, but Pine Way (a residential street further east) has a
  sidewalk drawn as its own line 10 m beside it.
* Main & Oak has a crossing 10 m away; Main & Ash has none.
* Main St is split into two ways that meet at a plain node, which must NOT count
  as an intersection.
"""

from __future__ import annotations

import pandas as pd
import pytest

LON0, LAT0 = -121.90, 37.30
DLAT = 1 / 110_574.0  # degrees per metre north
DLON = 1 / (111_320.0 * 0.7955)  # degrees per metre east, near 37.25 N


def ll(x_m: float, y_m: float) -> tuple[float, float]:
    return LON0 + x_m * DLON, LAT0 + y_m * DLAT


def _osm_xml() -> str:
    nodes = {
        # Main St, split at node 3 (x=0) into two ways
        1: ll(-600, 0), 2: ll(-150, 0), 3: ll(0, 0), 4: ll(150, 0), 5: ll(600, 0),
        # Oak St (x=-150) crosses Main at node 2
        10: ll(-150, -400), 11: ll(-150, 400),
        # Ash St (x=150) crosses Main at node 4
        20: ll(150, -400), 21: ll(150, 400),
        # Pine Way (x=450), short, with a separate sidewalk 10 m east
        30: ll(450, 50), 31: ll(450, 400),
        40: ll(460, 50), 41: ll(460, 400),
        # crossing node 10 m east of Main & Oak, kerb next to it
        50: ll(-140, 0), 51: ll(-140, 5),
    }
    tags = {50: {"highway": "crossing", "crossing": "marked"}, 51: {"barrier": "kerb", "kerb": "lowered"}}
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<osm version="0.6" generator="test">']
    for nid, (lon, lat) in nodes.items():
        t = tags.get(nid)
        if t:
            out.append(f'<node id="{nid}" version="1" lat="{lat:.7f}" lon="{lon:.7f}">')
            out += [f'<tag k="{k}" v="{v}"/>' for k, v in t.items()]
            out.append("</node>")
        else:
            out.append(f'<node id="{nid}" version="1" lat="{lat:.7f}" lon="{lon:.7f}"/>')

    def way(wid, refs, wtags):
        out.append(f'<way id="{wid}" version="1">')
        out.extend(f'<nd ref="{r}"/>' for r in refs)
        out.extend(f'<tag k="{k}" v="{v}"/>' for k, v in wtags.items())
        out.append("</way>")

    way(100, [1, 2, 3], {"highway": "secondary", "name": "Main St"})
    way(101, [3, 4, 5], {"highway": "secondary", "name": "Main St"})
    way(110, [10, 2, 11], {"highway": "residential", "name": "Oak St", "sidewalk": "both"})
    way(120, [20, 4, 21], {"highway": "residential", "name": "Ash St"})
    way(130, [30, 31], {"highway": "residential", "name": "Pine Way"})
    way(140, [40, 41], {"highway": "footway", "footway": "sidewalk"})
    way(150, [1, 5], {"highway": "motorway", "name": "Freeway"})  # ignored type
    out.append("</osm>")
    return "\n".join(out)


@pytest.fixture
def osm_file(tmp_path):
    p = tmp_path / "tiny.osm"
    p.write_text(_osm_xml())
    return p


@pytest.fixture
def school():
    lon, lat = ll(0, 0)
    return pd.DataFrame({"nces_id": ["S1"], "school": ["Test Elementary"], "lon": [lon], "lat": [lat]})


@pytest.fixture
def data_dir(tmp_path, osm_file):
    """A complete data/ folder built from the tiny map, with five schools."""
    import json

    from saferoutes.geo import write_geojson
    from saferoutes.measure import Network, measure_schools, todo_features
    from saferoutes.osm import read_osm

    pts = [ll(0, 0), ll(-300, 200), ll(300, -200), ll(450, 300), ll(-500, -300)]
    schools = pd.DataFrame({
        "nces_id": [f"S{i}" for i in range(5)],
        "school": [f"School {i}" for i in range(5)],
        "district": "Test USD",
        "city": ["Westville", "Westville", "Eastburg", "Eastburg", "Westville"],
        "address": "1 Main St",
        "level": ["Elementary", "Elementary", "Middle", "High", "Elementary"],
        "charter": False,
        "grades": "KG-05",
        "students": [400, 500, 600, 1500, 300],
        "free_reduced_lunch": [300, 200, 100, 300, 50],
        "lon": [p[0] for p in pts],
        "lat": [p[1] for p in pts],
        "school_year": "2024-2025",
    })
    schools["frl_share"] = schools["free_reduced_lunch"] / schools["students"]
    net = Network(read_osm(osm_file))
    measured = measure_schools(net, schools)
    streets, crossings = todo_features(net, schools)
    d = tmp_path / "data"
    (d / "history").mkdir(parents=True)
    measured.to_csv(d / "schools.csv", index=False)
    measured.to_csv(d / "history" / "schools_2026-12-19.csv", index=False)
    write_geojson(d / "todo_sidewalks.geojson", streets)
    write_geojson(d / "todo_crossings.geojson", crossings)
    (d / "snapshot.json").write_text(json.dumps({
        "osm_data_as_of": "2026-12-19T21:21:00Z", "school_year": "2024-2025", "schools": 5,
        "streets_near_schools_km": round(float(measured["street_km"].sum()), 1),
        "todo_sidewalk_pieces": len(streets),
        "todo_sidewalk_km": round(sum(p["metres"] for p, _ in streets) / 1000, 1),
        "todo_crossings": len(crossings)}))
    return d
