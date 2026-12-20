"""Small geometry helpers: a local metric projection and compact GeoJSON I/O.

Santa Clara County is about 100 km across, so a flat projection centred on the
county is accurate to well under 1% and we don't need a projection library.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import mapping, shape

LAT0 = 37.25
LON0 = -121.75
M_PER_DEG_LAT = 110_574.0
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(LAT0))


def to_metres(geom):
    """Lon/lat geometry -> metres east/north of the county centre."""
    return affinity.affine_transform(
        geom, [M_PER_DEG_LON, 0, 0, M_PER_DEG_LAT, -LON0 * M_PER_DEG_LON, -LAT0 * M_PER_DEG_LAT]
    )


def to_lonlat(geom):
    """Inverse of :func:`to_metres`."""
    return affinity.affine_transform(
        geom, [1 / M_PER_DEG_LON, 0, 0, 1 / M_PER_DEG_LAT, LON0, LAT0]
    )


def xy_metres(lon, lat):
    """Vectorised lon/lat -> metres."""
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    return (lon - LON0) * M_PER_DEG_LON, (lat - LAT0) * M_PER_DEG_LAT


def lonlat_from_xy(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    return x / M_PER_DEG_LON + LON0, y / M_PER_DEG_LAT + LAT0


def write_geojson(path: Path, rows, digits: int = 5) -> None:
    """Write (properties, lon/lat geometry) pairs as a compact GeoJSON file."""

    def rnd(obj):
        if isinstance(obj, float):
            return round(obj, digits)
        if isinstance(obj, (list, tuple)):
            return [rnd(o) for o in obj]
        if isinstance(obj, dict):
            return {k: rnd(v) for k, v in obj.items()}
        return obj

    features = [
        {"type": "Feature", "properties": props, "geometry": rnd(mapping(geom))}
        for props, geom in rows
    ]
    Path(path).write_text(json.dumps({"type": "FeatureCollection", "features": features},
                                     separators=(",", ":")))


def read_geojson(path: Path):
    data = json.loads(Path(path).read_text())
    return [(f["properties"], shape(f["geometry"])) for f in data["features"]]
