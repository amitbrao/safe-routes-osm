# Mapping the Walk to School

**A volunteer OpenStreetMap project: finding and filling the gaps in sidewalk and crossing data
around Santa Clara County's public schools.**

**[▶ Open the interactive dashboard](https://santa-clara-safe-routes.streamlit.app/)** · built with Streamlit and Plotly

Navigation apps, wheelchair routing tools, Safe Routes to School planners and researchers all use
**OpenStreetMap**, the free map of the world that anyone can edit. They can only route a child
along a sidewalk, or across a crosswalk, if the map knows it's there.

This project does two things:

1. **Measures the gaps.** For every public school in the county, it checks how much of the street
   network within an 800 m walk (about half a mile) has sidewalk information, and whether the
   busier intersections have crossings mapped.
2. **Turns them into volunteer work.** It produces a to-do list for each school, a guide to
   mapping it correctly, and a tracker that records the volunteer's edits from OpenStreetMap's
   public history. Re-running the measurement shows the map improving.

![Map of schools colored by sidewalk mapping completeness](reports/figures/school_map.png)

## Key findings (baseline, OpenStreetMap data as of 19 December 2026)

1. **Most school walk zones are well mapped, but not everywhere.** Of the 5,032 km of streets within
   800 m of the county's 372 regular public schools, **77% have sidewalk information**.
   Summed over the schools' walk zones, **86% of busier intersections** have a crossing mapped.
   268 schools are at 75% or better, and 30 schools are below 25%.

2. **What's mapped depends on the city.** San Jose (94%), Santa Clara (96%), Cupertino (98%) and
   Campbell (92%) are nearly complete; some volunteers there have drawn every sidewalk. **Palo
   Alto (30%), Saratoga (34%), Los Altos (36%), Milpitas (39%), Morgan Hill (41%) and Gilroy
   (42%)** are not.

   ![Sidewalk mapping by city](reports/figures/cities.png)

3. **Crossings are the weak spot in the south county.** Only **37% of busier intersections near
   Gilroy schools and 42% near Morgan Hill schools** have a crossing mapped, against 92% in San
   Jose. Milpitas is at 61%.

4. **The gap isn't about school income, once you account for city.** Higher-poverty schools look
   *better* mapped (94% vs 64% for the lowest-poverty fifth), but that's because most of them are
   in San Jose, which is mapped almost everywhere.
   - Within San Jose, every income group is between 93% and 96%.
   - Outside San Jose there's no steady trend either: 50%, 59%, 66%, 70% and 58% from the
     lowest-poverty fifth to the highest.
   - Nine schools have at least half their students on free or reduced-price lunch and under
     half their streets mapped: 4 in Gilroy, 2 in Morgan Hill, 2 in Milpitas and 1 in San Martin.
     These areas are also missing many crossings, which makes them a good place to start.

   ![Mapping completeness by school income](reports/figures/by_free_lunch.png)

5. **There's a clear starting list.** The elementary and middle schools with the most unmapped
   street are in Palo Alto, Saratoga, Milpitas, Gilroy, Los Altos and Morgan Hill. Each has 18–23
   km of street in its walk zone with no sidewalk information.

   ![Schools with the most unmapped streets](reports/figures/priority_schools.png)

In total, **1,144 km of street and 1,297 intersections** near schools are on the to-do list.

## How the volunteering works

| Step | Where |
|---|---|
| 1. Create an OpenStreetMap account and do the iD editor walkthrough | [MAPPING_GUIDE.md](MAPPING_GUIDE.md#before-you-start) |
| 2. Pick a school in the dashboard and click **To-do layer** to download its file | [Dashboard](https://santa-clara-safe-routes.streamlit.app/), tab **Map a school** |
| 3. Click **Open editor**, load the file under **Map Data**, and map from imagery | [MAPPING_GUIDE.md](MAPPING_GUIDE.md#a-mapping-session-step-by-step) |
| 4. Save each small batch with the hashtag **#SafeRoutesSCC** | the editor fills it in |
| 5. Log the session (date, hours, changesets) | [VOLUNTEER_LOG.md](VOLUNTEER_LOG.md) |
| 6. Re-run the tracker and the measurement to show the results | `track_contributions.py`, `prepare_data.py` |

**Every edit is made by hand, from allowed sources.** The to-do layer only shows where to look;
it is never imported into OpenStreetMap. Google Maps and Street View are never used, because their
terms forbid copying into OpenStreetMap. The [guide](MAPPING_GUIDE.md) explains the community's
rules and tagging.

**The work can be checked.** Each edit is a public changeset on openstreetmap.org with the
mapper's name, date and hashtag. `track_contributions.py` totals them straight from the official
API, so the hours in the log line up with a public record.

## How "mapped" is measured

- **Walk zone:** a circle of 800 m around each school, a common Safe Routes to School walking
  distance.
- **Streets:** residential streets up to primary roads. Freeways, ramps, driveways and parking
  aisles are left out.
- **Sidewalk information:** the street has a `sidewalk=*` tag (`both`, `left`, `right`, `no` or
  `separate`), **or** a sidewalk drawn as its own line runs within 20 m of it. A street tagged
  `sidewalk=no` counts as mapped, because the map knows the answer.
- **Crossings:** places where differently named streets meet and at least one is a busier road
  (tertiary or above). A crossing counts as mapped if a crossing point or line is within 30 m.
- **Totals are length-weighted:** total known km ÷ total street km, so big walk zones count for
  more than small ones.

More detail is in [WALKTHROUGH.md](WALKTHROUGH.md).

## Limitations

- **This measures the map, not the streets.** A well-mapped zone can still be unsafe to walk, and
  a poorly mapped one can be fine.
- **A sidewalk on one side counts the street as known.** A sidewalk line within 20 m counts that
  stretch, even if the other side is unmapped.
- **A red intersection is "check this", not "missing".** Some intersections really have no
  crosswalk, and the right fix is then to leave them alone.
- **School points come from NCES** and sometimes sit at the edge of a campus.
- **Schools left out:** alternative, special education and fully virtual schools, whose students
  mostly don't walk from the neighborhood.

## The dashboard

The Streamlit app (`app.py`) is live at
**[santa-clara-safe-routes.streamlit.app](https://santa-clara-safe-routes.streamlit.app/)**. It has
five tabs:

- **Map a school:** the walk zone with its to-do items, a link that opens the OpenStreetMap editor
  there with the comment and hashtag filled in, and a download of that school's to-do layer.
- **County map:** every school colored by completeness, with the unmapped streets in orange.
- **Where the gaps are:** by school income, school level and city.
- **Progress:** volunteer edit totals, and the county's completeness over time as new snapshots
  are added.
- **How it works:** the method and its limits.

## How to run it

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

python scripts/prepare_data.py     # downloads ~660 MB, measures every school (about 10 minutes)
python -m saferoutes.run           # tables and figures in reports/
streamlit run app.py               # the dashboard
pytest                             # 22 tests

# record a volunteer's edits (public data, no login)
python scripts/track_contributions.py --user <osm-username> --since 2026-12-20
```

`prepare_data.py` saves a dated copy of the results in `data/history/` on every run. That's what
the **Progress** tab charts.

### Free hosting on Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with this GitHub account.
2. Click **Create app**, then choose this repository, the `main` branch, and `app.py`.
3. Deploy. The dashboard doesn't need the big OpenStreetMap download; it reads the small files in
   `data/`.

## Project layout

```
app.py                       the Streamlit dashboard
MAPPING_GUIDE.md             how to map sidewalks, crossings and curb ramps the OpenStreetMap way
VOLUNTEER_LOG.md             one row per mapping session, linked to public changesets
scripts/prepare_data.py      downloads the data and measures every school
scripts/track_contributions.py   totals a mapper's #SafeRoutesSCC edits from the OSM API
src/saferoutes/
    osm.py                   reads streets, sidewalks, crossings and curbs from an .osm.pbf file
    measure.py               walk zones, sidewalk and crossing completeness, the to-do list
    analysis.py              summaries, priority list, editor links, per-school to-do files
    contrib.py               reads and filters OpenStreetMap changesets
    plots.py, run.py         report figures and tables
    geo.py                   a local metric projection and GeoJSON helpers
data/                        results (small; the raw download is not committed)
reports/                     tables, figures and metrics.json
tests/                       tests on a tiny made-up map with known answers
```

## Data and credit

- **Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors**, available
  under the [Open Database License](https://opendatacommons.org/licenses/odbl/). It was downloaded
  from [Geofabrik](https://download.geofabrik.de/). The files in `data/` derived from it
  (`todo_*.geojson` and the measurements) are shared under the same license.
- **Schools:** U.S. Department of Education, National Center for Education Statistics, Common Core
  of Data / EDGE school characteristics, 2024–25.

Author: Amit Rao
