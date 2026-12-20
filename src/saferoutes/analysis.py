"""Summaries of the per-school measurements in data/schools.csv."""

from __future__ import annotations

import json
import math
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd

from .geo import read_geojson, to_lonlat, to_metres, xy_metres

WALK_ZONE_M = 800  # about half a mile
LEVELS = ["Elementary", "Middle", "High"]
FRL_LABELS = ["Lowest", "2nd", "Middle", "4th", "Highest"]
HASHTAG = "SafeRoutesSCC"


def load_schools(data: Path) -> pd.DataFrame:
    df = pd.read_csv(Path(data) / "schools.csv", dtype={"nces_id": str})
    return df


def load_history(data: Path) -> pd.DataFrame:
    """Every saved snapshot of schools.csv, with its date."""
    frames = []
    for p in sorted((Path(data) / "history").glob("schools_*.csv")):
        d = pd.read_csv(p, dtype={"nces_id": str})
        d["snapshot"] = p.stem.removeprefix("schools_")
        frames.append(d)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_todo(data: Path):
    data = Path(data)
    return read_geojson(data / "todo_sidewalks.geojson"), read_geojson(data / "todo_crossings.geojson")


def county_totals(df: pd.DataFrame) -> dict:
    km = df["street_km"].sum()
    ix = df["intersections"].sum()
    return {
        "schools": int(len(df)),
        "sidewalk_known_share": df["sidewalk_known_km"].sum() / km if km else np.nan,
        "crossing_share": df["crossings_mapped"].sum() / ix if ix else np.nan,
        "sidewalk_tagged_share_of_known": (df["sidewalk_tagged_km"].sum() / df["sidewalk_known_km"].sum()
                                           if df["sidewalk_known_km"].sum() else np.nan),
        "schools_under_25pct": int((df["sidewalk_known_share"] < 0.25).sum()),
        "schools_over_75pct": int((df["sidewalk_known_share"] >= 0.75).sum()),
        "kerb_points": int(df["kerb_points"].sum()),
    }


def _ratio_table(df: pd.DataFrame, by) -> pd.DataFrame:
    g = df.groupby(by, observed=True)
    out = pd.DataFrame({
        "schools": g.size(),
        "street_km": g["street_km"].sum(),
        "sidewalk_known_share": g["sidewalk_known_km"].sum() / g["street_km"].sum(),
        "crossing_share": g["crossings_mapped"].sum() / g["intersections"].sum(),
        "median_school_share": g["sidewalk_known_share"].median(),
    })
    return out


def by_level(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df["level"].isin(LEVELS)].copy()
    d["level"] = pd.Categorical(d["level"], LEVELS, ordered=True)
    return _ratio_table(d, "level")


def by_city(df: pd.DataFrame, min_schools: int = 3) -> pd.DataFrame:
    t = _ratio_table(df, "city")
    return t[t["schools"] >= min_schools].sort_values("sidewalk_known_share")


def by_frl(df: pd.DataFrame) -> pd.DataFrame:
    """Schools split into fifths by the share of students on free or reduced-price lunch."""
    d = df.dropna(subset=["frl_share"]).copy()
    d["frl_fifth"] = pd.qcut(d["frl_share"].rank(method="first"), 5, labels=FRL_LABELS)
    t = _ratio_table(d, "frl_fifth")
    t["frl_range"] = d.groupby("frl_fifth", observed=True)["frl_share"].agg(
        lambda s: f"{s.min():.0%}–{s.max():.0%}")
    return t


def priority(df: pd.DataFrame, n: int = 25, levels=("Elementary", "Middle")) -> pd.DataFrame:
    """Schools where younger children walk and the most street is unmapped."""
    d = df[df["level"].isin(levels)].copy()
    d = d.sort_values(["sidewalk_missing_km", "crossings_missing"], ascending=False)
    cols = ["nces_id", "school", "city", "level", "students", "street_km", "sidewalk_known_share",
            "sidewalk_missing_km", "crossings_missing", "intersections", "lat", "lon"]
    return d[cols].head(n).reset_index(drop=True)


def nearest(df: pd.DataFrame, lat: float, lon: float, n: int = 10) -> pd.DataFrame:
    dx = (df["lon"] - lon) * 111.32 * math.cos(math.radians(lat))
    dy = (df["lat"] - lat) * 110.57
    d = df.assign(km_away=np.hypot(dx, dy))
    return d.sort_values("km_away").head(n)


def progress(history: pd.DataFrame) -> pd.DataFrame:
    """County-wide shares at each snapshot."""
    if history.empty:
        return pd.DataFrame(columns=["snapshot", "sidewalk_known_share", "crossing_share",
                                     "sidewalk_known_km", "crossings_mapped"])
    g = history.groupby("snapshot")
    return pd.DataFrame({
        "sidewalk_known_share": g["sidewalk_known_km"].sum() / g["street_km"].sum(),
        "crossing_share": g["crossings_mapped"].sum() / g["intersections"].sum(),
        "sidewalk_known_km": g["sidewalk_known_km"].sum(),
        "crossings_mapped": g["crossings_mapped"].sum(),
    }).reset_index()


def school_progress(history: pd.DataFrame, nces_id: str) -> pd.DataFrame:
    h = history[history["nces_id"] == nces_id]
    return h[["snapshot", "sidewalk_known_share", "sidewalk_missing_km", "crossings_mapped",
              "crossings_missing"]].sort_values("snapshot")


def editor_url(lat: float, lon: float, school: str, zoom: int = 17) -> str:
    """Link that opens the iD editor at a school with the comment and hashtag filled in."""
    params = urllib.parse.urlencode({
        "map": f"{zoom}/{lat:.5f}/{lon:.5f}",
        "comment": f"Add sidewalks and crossings near {school}",
        "hashtags": HASHTAG,
    }, safe="/", quote_via=urllib.parse.quote)
    return "https://www.openstreetmap.org/edit?editor=id#" + params


def clip_to_zone(items, lat: float, lon: float, radius: float = WALK_ZONE_M):
    """Keep the parts of (properties, geometry) items inside one school's walk zone."""
    from shapely.geometry import Point

    x, y = xy_metres([lon], [lat])
    zone = Point(float(x[0]), float(y[0])).buffer(radius, quad_segs=32)
    out = []
    for props, geom in items:
        g = to_metres(geom).intersection(zone)
        if not g.is_empty:
            out.append((props, to_lonlat(g)))
    return out


def school_todo(sidewalks, crossings, nces_id: str, lat: float, lon: float, radius: float = WALK_ZONE_M):
    """One school's to-do items, clipped to its walk zone."""
    mine = lambda items: [(p, g) for p, g in items if nces_id in str(p.get("schools", "")).split(",")]  # noqa: E731
    return clip_to_zone(mine(sidewalks), lat, lon, radius), clip_to_zone(mine(crossings), lat, lon, radius)


def todo_for_school(sidewalks, crossings, nces_id: str, lat: float, lon: float,
                    radius: float = WALK_ZONE_M) -> str:
    """GeoJSON text with one school's to-do items, for loading into the editor."""
    from shapely.geometry import mapping

    sw, cx = school_todo(sidewalks, crossings, nces_id, lat, lon, radius)
    feats = []
    for props, geom in sw + cx:
        label = (f"Sidewalk info missing: {props.get('name') or 'unnamed street'}"
                 if props["kind"] == "sidewalk"
                 else f"No crossing mapped: {props.get('streets') or 'intersection'}")
        feats.append({"type": "Feature", "properties": {"todo": label, **props}, "geometry": mapping(geom)})
    return json.dumps({"type": "FeatureCollection", "features": feats})
