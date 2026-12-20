"""How complete is OpenStreetMap's walking information around each school?

For each school we draw a "walk zone" (800 m, about half a mile) and measure:

* **Sidewalk info:** the share of street length where OpenStreetMap says whether
  there is a sidewalk, either with a ``sidewalk=*`` tag on the street or with a
  sidewalk drawn as its own line running alongside it.
* **Crossings:** the share of intersections on busier roads (tertiary and up)
  that have a mapped crossing within 30 m.

Everything is worked out in metres using :mod:`saferoutes.geo`.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from .analysis import WALK_ZONE_M
from .geo import lonlat_from_xy, to_lonlat, xy_metres
from .osm import MAJOR_TYPES, OsmData

SIDEWALK_NEAR_M = 20
CROSSING_NEAR_M = 30


def _line_m(coords):
    x, y = xy_metres([c[0] for c in coords], [c[1] for c in coords])
    return LineString(np.column_stack([x, y]))


def find_intersections(streets: list[dict]) -> pd.DataFrame:
    """Points where differently named streets meet and at least one is a busier road.

    A long street is often split into several OpenStreetMap ways, so two ways of
    the same street meeting is not an intersection. Unnamed ways count as
    different from each other.
    """
    meeting = defaultdict(list)
    where = {}
    for s in streets:
        key = s["name"] or f"way{s['id']}"
        for ref, (lon, lat) in zip(s["nodes"], s["coords"]):
            meeting[ref].append((key, s["highway"]))
            where[ref] = (lon, lat)
    rows = []
    for ref, ways in meeting.items():
        names = {k for k, _ in ways}
        if len(names) < 2:
            continue
        if not any(hw in MAJOR_TYPES for _, hw in ways):
            continue
        lon, lat = where[ref]
        rows.append({"node": ref, "lon": lon, "lat": lat,
                     "streets": " & ".join(sorted(n for n in names if not n.startswith("way")))})
    df = pd.DataFrame(rows, columns=["node", "lon", "lat", "streets"])
    df["x"], df["y"] = xy_metres(df["lon"], df["lat"])
    return df


class Network:
    """The street, sidewalk and crossing geometry in metres, with spatial indexes."""

    def __init__(self, osm: OsmData):
        self.streets = osm.streets
        self.street_lines = [_line_m(s["coords"]) for s in osm.streets]
        self.street_tagged = np.array([s["sidewalk"] is not None for s in osm.streets], dtype=bool)
        self.street_tree = STRtree(self.street_lines)

        sw = [_line_m(c) for c in osm.sidewalks]
        self.sidewalk_buffers = [g.buffer(SIDEWALK_NEAR_M, quad_segs=4) for g in sw]
        self.sidewalk_tree = STRtree(self.sidewalk_buffers)

        cross = [_line_m(c) for c in osm.crossing_ways]
        if osm.crossing_nodes:
            x, y = xy_metres([p[0] for p in osm.crossing_nodes], [p[1] for p in osm.crossing_nodes])
            cross += [Point(a, b) for a, b in zip(x, y)]
        self.crossings = cross
        self.crossing_tree = STRtree(cross)

        if osm.kerb_nodes:
            kx, ky = xy_metres([p[0] for p in osm.kerb_nodes], [p[1] for p in osm.kerb_nodes])
            self.kerbs = [Point(a, b) for a, b in zip(kx, ky)]
        else:
            self.kerbs = []
        self.kerb_tree = STRtree(self.kerbs)

        self.intersections = find_intersections(osm.streets)
        ix = self.intersections
        self.intersection_points = [Point(a, b) for a, b in zip(ix["x"], ix["y"])]
        self.intersection_tree = STRtree(self.intersection_points)

    # -- sidewalks ---------------------------------------------------------
    def sidewalk_cover(self, area):
        """Union of the 20 m sidewalk buffers that touch ``area``."""
        idx = self.sidewalk_tree.query(area)
        return unary_union([self.sidewalk_buffers[i] for i in idx]) if len(idx) else None

    def streets_in(self, area):
        """(street index, clipped geometry) for every street crossing ``area``."""
        out = []
        for i in self.street_tree.query(area):
            g = self.street_lines[i].intersection(area)
            if not g.is_empty and g.length > 0:
                out.append((int(i), g))
        return out

    def missing_sidewalk_parts(self, area):
        """Street pieces inside ``area`` with no sidewalk tag and no sidewalk line nearby."""
        cover = self.sidewalk_cover(area)
        parts = []
        for i, g in self.streets_in(area):
            if self.street_tagged[i]:
                continue
            rest = g.difference(cover) if cover is not None else g
            if not rest.is_empty and rest.length >= 1:
                parts.append((i, rest))
        return parts

    # -- crossings ---------------------------------------------------------
    def crossing_mapped(self, ix_rows: pd.DataFrame) -> np.ndarray:
        out = np.zeros(len(ix_rows), dtype=bool)
        for k, (x, y) in enumerate(zip(ix_rows["x"], ix_rows["y"])):
            p = Point(x, y)
            idx = self.crossing_tree.query(p.buffer(CROSSING_NEAR_M))
            out[k] = any(self.crossings[i].distance(p) <= CROSSING_NEAR_M for i in idx)
        return out


def zone_metrics(net: Network, x: float, y: float, radius: float = WALK_ZONE_M) -> dict:
    """Mapping completeness inside one school's walk zone."""
    zone = Point(x, y).buffer(radius, quad_segs=32)
    cover = net.sidewalk_cover(zone)
    total = tagged = drawn = 0.0
    for i, g in net.streets_in(zone):
        total += g.length
        if net.street_tagged[i]:
            tagged += g.length
        elif cover is not None:
            drawn += g.intersection(cover).length
    ix_idx = net.intersection_tree.query(zone)
    ix = net.intersections.iloc[[i for i in ix_idx if zone.contains(net.intersection_points[i])]]
    mapped = net.crossing_mapped(ix)
    kerbs = sum(1 for i in net.kerb_tree.query(zone) if zone.contains(net.kerbs[i]))
    known = tagged + drawn
    return {
        "street_km": total / 1000,
        "sidewalk_tagged_km": tagged / 1000,
        "sidewalk_drawn_km": drawn / 1000,
        "sidewalk_known_km": known / 1000,
        "sidewalk_missing_km": (total - known) / 1000,
        "sidewalk_known_share": known / total if total else np.nan,
        "intersections": int(len(ix)),
        "crossings_mapped": int(mapped.sum()),
        "crossings_missing": int((~mapped).sum()),
        "crossing_share": mapped.mean() if len(ix) else np.nan,
        "kerb_points": kerbs,
    }


def measure_schools(net: Network, schools: pd.DataFrame, radius: float = WALK_ZONE_M) -> pd.DataFrame:
    """Add walk-zone metrics to every school (needs ``lon`` and ``lat`` columns)."""
    x, y = xy_metres(schools["lon"], schools["lat"])
    rows = [zone_metrics(net, a, b, radius) for a, b in zip(x, y)]
    return pd.concat([schools.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def todo_features(net: Network, schools: pd.DataFrame, radius: float = WALK_ZONE_M):
    """Street pieces missing sidewalk info and intersections missing crossings,
    inside any school's walk zone, as (properties, lon/lat geometry) pairs.

    Each item is listed once, with the schools whose zone it falls in.
    """
    x, y = xy_metres(schools["lon"], schools["lat"])
    zones = [Point(a, b).buffer(radius, quad_segs=32) for a, b in zip(x, y)]
    zone_tree = STRtree(zones)
    all_zones = unary_union(zones)
    ids = schools["nces_id"].tolist()

    def schools_for(geom):
        return ",".join(str(ids[i]) for i in zone_tree.query(geom) if zones[i].intersects(geom))

    streets = []
    for i, g in net.missing_sidewalk_parts(all_zones):
        s = net.streets[i]
        streets.append(({"kind": "sidewalk", "way": s["id"], "name": s["name"], "highway": s["highway"],
                         "metres": round(g.length), "schools": schools_for(g)}, to_lonlat(g)))
    ix_idx = net.intersection_tree.query(all_zones)
    ix = net.intersections.iloc[[i for i in ix_idx if all_zones.contains(net.intersection_points[i])]]
    mapped = net.crossing_mapped(ix)
    crossings = []
    for (_, r), ok in zip(ix.iterrows(), mapped):
        if ok:
            continue
        lon, lat = lonlat_from_xy(r["x"], r["y"])
        crossings.append(({"kind": "crossing", "node": int(r["node"]), "streets": r["streets"],
                           "schools": schools_for(Point(r["x"], r["y"]))},
                          Point(float(lon), float(lat))))
    return streets, crossings


def unique_street_km(net: Network, schools: pd.DataFrame, radius: float = WALK_ZONE_M) -> tuple[float, float]:
    """(street km, km with sidewalk info) inside the union of all walk zones, each street counted once."""
    x, y = xy_metres(schools["lon"], schools["lat"])
    zones = unary_union([Point(a, b).buffer(radius, quad_segs=32) for a, b in zip(x, y)])
    total = sum(g.length for _, g in net.streets_in(zones))
    missing = sum(g.length for _, g in net.missing_sidewalk_parts(zones))
    return total / 1000, (total - missing) / 1000
