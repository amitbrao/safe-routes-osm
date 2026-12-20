"""Download the sources and measure OpenStreetMap's walking data around every school.

Run from the project folder:

    python scripts/prepare_data.py

Downloads (cached in data/raw/, about 700 MB, not committed):

* Geofabrik's Northern California OpenStreetMap extract (updated daily).
* NCES public school locations and characteristics for Santa Clara County.

Writes small files to data/:

* schools.csv             one row per school with its walk-zone measurements
* todo_sidewalks.geojson  street pieces near schools with no sidewalk information
* todo_crossings.geojson  busier intersections near schools with no mapped crossing
* snapshot.json           when the OpenStreetMap data is from, and totals
* history/schools_<date>.csv   a copy of schools.csv for tracking progress over time
"""

from __future__ import annotations

import json
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saferoutes.geo import write_geojson  # noqa: E402
from saferoutes.measure import Network, measure_schools, todo_features, unique_street_km  # noqa: E402
from saferoutes.osm import read_osm  # noqa: E402

RAW = ROOT / "data" / "raw"
DATA = ROOT / "data"
UA = {"User-Agent": "safe-routes-osm/0.1 (student data project)"}

OSM_URL = "https://download.geofabrik.de/north-america/us/california/norcal-latest.osm.pbf"
NCES_URL = ("https://services1.arcgis.com/Ua5sjt3LWTPigjyD/arcgis/rest/services/"
            "School_Characteristics_Current/FeatureServer/1/query")
NCES_FIELDS = ("NCESSCH,SURVYEAR,LEA_NAME,SCH_NAME,LSTREET1,LCITY,CHARTER_TEXT,GSLO,GSHI,"
               "SCHOOL_LEVEL,SCHOOL_TYPE_TEXT,TOTFRL,TOTAL,LATCOD,LONCOD")
MARGIN_DEG = 0.012  # about 1.1-1.3 km, more than a walk zone


def download(url: str, dest: Path, tries: int = 3) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, \
                    open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            tmp.rename(dest)
            return dest
        except Exception as e:  # noqa: BLE001
            print(f"  download failed ({e}); retrying" if attempt < tries - 1 else "  giving up")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")


def nces_url() -> str:
    q = {"where": "NMCNTY='Santa Clara County'", "outFields": NCES_FIELDS,
         "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"}
    return NCES_URL + "?" + urllib.parse.urlencode(q)


def read_schools(path: Path) -> pd.DataFrame:
    """Regular elementary, middle and high schools with students and coordinates."""
    rows = [f["attributes"] for f in json.loads(path.read_text())["features"]]
    df = pd.DataFrame(rows)
    df = df[(df["SCHOOL_TYPE_TEXT"] == "Regular School")
            & df["SCHOOL_LEVEL"].isin(["Elementary", "Middle", "High"])
            & (df["TOTAL"] > 0)
            & df["LATCOD"].notna()]
    out = pd.DataFrame({
        "nces_id": df["NCESSCH"].astype(str),
        "school": df["SCH_NAME"],
        "district": df["LEA_NAME"],
        "city": df["LCITY"].str.title(),
        "address": df["LSTREET1"],
        "level": df["SCHOOL_LEVEL"],
        "charter": df["CHARTER_TEXT"].eq("Yes"),
        "grades": df["GSLO"].astype(str) + "-" + df["GSHI"].astype(str),
        "students": df["TOTAL"].astype(int),
        "free_reduced_lunch": df["TOTFRL"].where(df["TOTFRL"] >= 0),
        "lat": df["LATCOD"].astype(float),
        "lon": df["LONCOD"].astype(float),
        "school_year": df["SURVYEAR"],
    })
    out["frl_share"] = out["free_reduced_lunch"] / out["students"]
    return out.sort_values("nces_id").reset_index(drop=True)


def bbox_for(schools: pd.DataFrame) -> tuple[float, float, float, float]:
    return (schools["lon"].min() - MARGIN_DEG, schools["lat"].min() - MARGIN_DEG,
            schools["lon"].max() + MARGIN_DEG, schools["lat"].max() + MARGIN_DEG)


def main() -> None:
    print("Downloading (cached after the first run)...")
    pbf = download(OSM_URL, RAW / "norcal-latest.osm.pbf")
    nces = download(nces_url(), RAW / "nces_schools.json")

    schools = read_schools(nces)
    print(f"{len(schools)} schools")

    t = time.time()
    osm = read_osm(pbf, bbox_for(schools))
    print(f"Read OpenStreetMap in {time.time() - t:.0f}s: {len(osm.streets):,} streets, "
          f"{len(osm.sidewalks):,} sidewalk lines, "
          f"{len(osm.crossing_nodes) + len(osm.crossing_ways):,} crossings, "
          f"{len(osm.kerb_nodes):,} curbs (data as of {osm.timestamp})")

    net = Network(osm)
    measured = measure_schools(net, schools)
    streets, crossings = todo_features(net, schools)
    zone_km, zone_known_km = unique_street_km(net, schools)

    DATA.mkdir(exist_ok=True)
    measured.to_csv(DATA / "schools.csv", index=False, float_format="%.4f")
    write_geojson(DATA / "todo_sidewalks.geojson", streets)
    write_geojson(DATA / "todo_crossings.geojson", crossings)

    date = (osm.timestamp or time.strftime("%Y-%m-%dT00:00:00Z"))[:10]
    hist = DATA / "history"
    hist.mkdir(exist_ok=True)
    measured.to_csv(hist / f"schools_{date}.csv", index=False, float_format="%.4f")

    snapshot = {
        "osm_data_as_of": osm.timestamp,
        "osm_source": OSM_URL,
        "schools_source": "NCES EDGE / Common Core of Data, School Characteristics (current)",
        "school_year": str(schools["school_year"].iloc[0]),
        "schools": int(len(schools)),
        "streets_near_schools_km": round(zone_km, 1),
        "streets_near_schools_known_share": round(zone_known_km / zone_km, 4) if zone_km else None,
        "todo_sidewalk_pieces": len(streets),
        "todo_sidewalk_km": round(sum(p["metres"] for p, _ in streets) / 1000, 1),
        "todo_crossings": len(crossings),
    }
    (DATA / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
