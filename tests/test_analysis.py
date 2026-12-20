import json
import urllib.parse

import pandas as pd
import pytest

from saferoutes import analysis as A


def test_county_totals_are_length_weighted(data_dir):
    df = A.load_schools(data_dir)
    t = A.county_totals(df)
    assert t["schools"] == 5
    expected = df["sidewalk_known_km"].sum() / df["street_km"].sum()
    assert t["sidewalk_known_share"] == pytest.approx(expected)
    assert 0 <= t["crossing_share"] <= 1


def test_frl_fifths(data_dir):
    t = A.by_frl(A.load_schools(data_dir))
    assert list(t.index) == A.FRL_LABELS
    assert t["schools"].sum() == 5


def test_priority_skips_high_schools(data_dir):
    top = A.priority(A.load_schools(data_dir))
    assert "High" not in set(top["level"])
    assert list(top["sidewalk_missing_km"]) == sorted(top["sidewalk_missing_km"], reverse=True)


def test_progress_from_history(data_dir):
    h = A.load_history(data_dir)
    later = h.copy()
    later["snapshot"] = "2027-01-15"
    later["sidewalk_known_km"] = later["street_km"]  # everything mapped
    p = A.progress(pd.concat([h, later]))
    assert list(p["snapshot"]) == ["2026-12-19", "2027-01-15"]
    assert p["sidewalk_known_share"].iloc[-1] == pytest.approx(1.0)


def test_editor_url():
    url = A.editor_url(37.3, -121.9, "Lincoln Elementary")
    assert url.startswith("https://www.openstreetmap.org/edit?editor=id#map=17/37.30000/-121.90000")
    frag = urllib.parse.parse_qs(url.split("#", 1)[1])
    assert frag["hashtags"] == ["SafeRoutesSCC"]
    assert frag["comment"] == ["Add sidewalks and crossings near Lincoln Elementary"]


def test_todo_for_school(data_dir):
    sw, cx = A.load_todo(data_dir)
    df = A.load_schools(data_dir).set_index("nces_id")
    lat, lon = df.at["S0", "lat"], df.at["S0", "lon"]
    gj = json.loads(A.todo_for_school(sw, cx, "S0", lat, lon))
    assert gj["features"]
    assert all("S0" in f["properties"]["schools"].split(",") for f in gj["features"])
    assert all(f["properties"]["todo"] for f in gj["features"])
    assert json.loads(A.todo_for_school(sw, cx, "nope", lat, lon))["features"] == []
    # clipped to the school's own zone: nothing farther than 800 m (plus rounding)
    from shapely.geometry import shape
    from saferoutes.geo import to_metres, xy_metres
    from shapely.geometry import Point
    x, y = xy_metres([lon], [lat])
    centre = Point(float(x[0]), float(y[0]))
    assert all(to_metres(shape(f["geometry"])).hausdorff_distance(centre) <= 801 for f in gj["features"])


def test_nearest():
    df = pd.DataFrame({"lat": [37.3, 37.4, 37.31], "lon": [-121.9, -121.9, -121.9]})
    assert list(A.nearest(df, 37.3, -121.9, 2).index) == [0, 2]
