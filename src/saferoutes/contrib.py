"""Track a volunteer's OpenStreetMap edits for this project.

Every OpenStreetMap edit is saved as a public "changeset" with the mapper's
username, a time, a comment and a count of changes. This module reads them from
the official API (read-only, no login needed) and keeps the ones that belong to
this project: tagged with the project hashtag, or at least inside the county.
"""

from __future__ import annotations

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd

API = "https://api.openstreetmap.org/api/0.6/changesets"
HASHTAG = "#SafeRoutesSCC"
COUNTY_BBOX = (-122.21, 36.89, -121.20, 37.49)  # west, south, east, north
UA = {"User-Agent": "safe-routes-osm/0.1 (student data project)"}


def parse_changesets(xml_text: str) -> list[dict]:
    rows = []
    for cs in ET.fromstring(xml_text).iter("changeset"):
        a = cs.attrib
        tags = {t.get("k"): t.get("v") for t in cs.iter("tag")}
        bbox = None
        if "min_lon" in a:
            bbox = tuple(float(a[k]) for k in ("min_lon", "min_lat", "max_lon", "max_lat"))
        rows.append({
            "changeset": int(a["id"]),
            "user": a.get("user", ""),
            "created_at": a.get("created_at"),
            "open": a.get("open") == "true",
            "changes": int(a.get("changes_count", 0)),
            "comment": tags.get("comment", ""),
            "hashtags": tags.get("hashtags", ""),
            "editor": tags.get("created_by", ""),
            "bbox": bbox,
        })
    return rows


def in_county(bbox, county=COUNTY_BBOX) -> bool:
    if bbox is None:
        return False
    w, s, e, n = bbox
    cw, cs, ce, cn = county
    return w >= cw and e <= ce and s >= cs and n <= cn


def is_project_edit(row: dict, hashtag: str = HASHTAG) -> bool:
    tag = hashtag.lower()
    return tag in row["comment"].lower() or tag.lstrip("#") in row["hashtags"].lower().replace("#", "")


def fetch_changesets(user: str, since: str | None = None, max_pages: int = 50) -> list[dict]:
    """All of ``user``'s changesets (newest first), 100 per request, stopping at ``since``."""
    rows, before = [], None
    for _ in range(max_pages):
        q = {"display_name": user}
        if before:
            q["time"] = f"2004-01-01,{before}"
        url = API + "?" + urllib.parse.urlencode(q)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            page = parse_changesets(r.read().decode())
        page = [p for p in page if not rows or p["changeset"] < rows[-1]["changeset"]]
        if not page:
            break
        rows += page
        if since and page[-1]["created_at"] < since:
            break
        if len(page) < 100:
            break
        before = page[-1]["created_at"]
    if since:
        rows = [r for r in rows if r["created_at"] >= since]
    return rows


def summarise(rows: list[dict], hashtag: str = HASHTAG) -> tuple[pd.DataFrame, dict]:
    """Project edits as a table, plus totals by day and overall."""
    df = pd.DataFrame(rows, columns=["changeset", "user", "created_at", "open", "changes",
                                     "comment", "hashtags", "editor", "bbox"])
    if df.empty:
        return df, {"changesets": 0, "changes": 0, "days_active": 0, "first": None, "last": None}
    df["project"] = [is_project_edit(r, hashtag) for r in rows]
    df["in_county"] = [in_county(r["bbox"]) for r in rows]
    df = df[df["project"] | df["in_county"]].copy()
    df["date"] = df["created_at"].str[:10]
    totals = {
        "changesets": int(len(df)),
        "changes": int(df["changes"].sum()),
        "days_active": int(df["date"].nunique()),
        "first": df["date"].min() if len(df) else None,
        "last": df["date"].max() if len(df) else None,
    }
    return df.drop(columns=["bbox"]), totals
