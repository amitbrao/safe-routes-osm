import math

import pytest

from saferoutes.measure import Network, find_intersections, measure_schools, todo_features, unique_street_km
from saferoutes.osm import read_osm, sidewalk_value


def test_read_osm_keeps_only_walking_features(osm_file):
    osm = read_osm(osm_file)
    names = sorted({s["name"] for s in osm.streets})
    assert names == ["Ash St", "Main St", "Oak St", "Pine Way"]  # motorway dropped
    assert len(osm.sidewalks) == 1
    assert len(osm.crossing_nodes) == 1
    assert len(osm.kerb_nodes) == 1


def test_bbox_filter(osm_file):
    osm = read_osm(osm_file, bbox=(-121.80, 37.0, -121.70, 37.1))  # far away
    assert osm.streets == [] and osm.crossing_nodes == []


def test_sidewalk_value():
    assert sidewalk_value({"sidewalk": "no"}) == "sidewalk=no"
    assert sidewalk_value({"sidewalk:left": "yes", "name": "x"}) == "sidewalk:left=yes"
    assert sidewalk_value({"name": "x"}) is None


def test_split_street_is_not_an_intersection(osm_file):
    ix = find_intersections(read_osm(osm_file).streets)
    assert sorted(ix["streets"]) == ["Ash St & Main St", "Main St & Oak St"]


def test_zone_metrics(osm_file, school):
    net = Network(read_osm(osm_file))
    m = measure_schools(net, school, radius=500).iloc[0]
    # Inside 500 m: Main St 1000 m; Oak and Ash 800 m each (they end at y = +/-400);
    # Pine Way (x=450) from y=50 to sqrt(500^2 - 450^2) = 218 m, i.e. 168 m.
    pine = math.sqrt(500**2 - 450**2) - 50
    assert m["street_km"] == pytest.approx((1000 + 1600 + pine) / 1000, rel=0.01)
    assert m["sidewalk_tagged_km"] == pytest.approx(0.8, rel=0.01)  # Oak St
    assert m["sidewalk_drawn_km"] == pytest.approx(pine / 1000, rel=0.02)  # Pine Way
    assert m["sidewalk_missing_km"] == pytest.approx(1.8, rel=0.01)  # Main + Ash
    assert m["intersections"] == 2
    assert m["crossings_mapped"] == 1 and m["crossings_missing"] == 1
    assert m["kerb_points"] == 1


def test_drawn_sidewalk_counts(osm_file, school):
    net = Network(read_osm(osm_file))
    m = measure_schools(net, school, radius=800).iloc[0]
    # Pine Way runs from y=50 to y=400 at x=450, all inside 800 m (450^2+400^2 < 800^2)
    assert m["sidewalk_drawn_km"] == pytest.approx(0.35, abs=0.01)


def test_todo_lists(osm_file, school):
    net = Network(read_osm(osm_file))
    streets, crossings = todo_features(net, school, radius=500)
    names = sorted({p["name"] for p, _ in streets})
    assert names == ["Ash St", "Main St"]  # Oak tagged, Pine outside
    assert [p["streets"] for p, _ in crossings] == ["Ash St & Main St"]
    assert all(p["schools"] == "S1" for p, _ in streets + crossings)


def test_unique_km_counts_overlaps_once(osm_file, school):
    import pandas as pd
    net = Network(read_osm(osm_file))
    two = pd.concat([school, school.assign(nces_id="S2")], ignore_index=True)  # same spot twice
    one_km, one_known = unique_street_km(net, school, radius=500)
    two_km, two_known = unique_street_km(net, two, radius=500)
    assert two_km == pytest.approx(one_km) and two_known == pytest.approx(one_known)
    assert one_known == pytest.approx(one_km - 1.8, abs=0.01)
