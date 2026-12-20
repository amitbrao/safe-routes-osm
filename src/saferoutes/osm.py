"""Read the OpenStreetMap features this project needs from an .osm.pbf (or .osm XML) file.

We keep only what matters for walking to school:

* streets people walk along (residential up to primary roads),
* sidewalks drawn as their own lines (``highway=footway`` + ``footway=sidewalk``),
* crossings, drawn either as points on the road or as short crossing lines,
* curb points (``kerb=*`` or ``barrier=kerb``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import osmium

STREET_TYPES = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street"}
MAJOR_TYPES = {"primary", "secondary", "tertiary"}
SIDEWALK_KEYS = ("sidewalk", "sidewalk:both", "sidewalk:left", "sidewalk:right")


@dataclass
class OsmData:
    streets: list[dict] = field(default_factory=list)
    sidewalks: list[list[tuple[float, float]]] = field(default_factory=list)
    crossing_ways: list[list[tuple[float, float]]] = field(default_factory=list)
    crossing_nodes: list[tuple[float, float]] = field(default_factory=list)
    kerb_nodes: list[tuple[float, float]] = field(default_factory=list)
    timestamp: str | None = None


def sidewalk_value(tags: dict) -> str | None:
    """Summarise the sidewalk tags on a street, or None if it has none."""
    found = [f"{k}={tags[k]}" for k in SIDEWALK_KEYS if k in tags]
    return ";".join(found) if found else None


def _in_bbox(coords, bbox) -> bool:
    w, s, e, n = bbox
    return any(w <= x <= e and s <= y <= n for x, y in coords)


def read_osm(path, bbox=None) -> OsmData:
    """Read streets, sidewalks, crossings and curbs, optionally limited to ``bbox``
    (west, south, east, north). A way is kept if any of its points is inside."""
    out = OsmData()
    try:
        out.timestamp = osmium.io.Reader(str(path), osmium.osm.osm_entity_bits.NOTHING) \
            .header().get("osmosis_replication_timestamp") or None
    except Exception:  # XML test files have no replication header
        out.timestamp = None

    fp = (osmium.FileProcessor(str(path))
          .with_locations()
          .with_filter(osmium.filter.KeyFilter("highway", "kerb", "barrier", "crossing", "footway")))
    for obj in fp:
        tags = {t.k: t.v for t in obj.tags}
        if obj.is_node():
            if not obj.location.valid():
                continue
            pt = (obj.location.lon, obj.location.lat)
            if bbox and not _in_bbox([pt], bbox):
                continue
            if tags.get("highway") == "crossing" or ("crossing" in tags and "highway" not in tags):
                out.crossing_nodes.append(pt)
            if "kerb" in tags or tags.get("barrier") == "kerb":
                out.kerb_nodes.append(pt)
            continue
        if not obj.is_way():
            continue
        hw = tags.get("highway")
        if hw is None:
            continue
        try:
            coords = [(n.location.lon, n.location.lat) for n in obj.nodes]
        except osmium.InvalidLocationError:
            continue
        if len(coords) < 2 or (bbox and not _in_bbox(coords, bbox)):
            continue
        if hw in STREET_TYPES:
            out.streets.append({
                "id": obj.id,
                "highway": hw,
                "name": tags.get("name", ""),
                "sidewalk": sidewalk_value(tags),
                "nodes": [n.ref for n in obj.nodes],
                "coords": coords,
            })
        elif hw in ("footway", "path") and tags.get("footway") == "sidewalk":
            out.sidewalks.append(coords)
        elif hw in ("footway", "path") and tags.get("footway") == "crossing":
            out.crossing_ways.append(coords)
    return out
