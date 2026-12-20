# Walkthrough: how this project works

This explains, step by step, how the code measures OpenStreetMap's walking data around schools,
and how it turns that into a to-do list for volunteer mapping.

## 1. The question

> Around each public school in Santa Clara County, how much of what a child needs to walk there
> (sidewalks and crossings) is actually on the map?

The question is about the **map**, not the streets themselves. A street with no sidewalk is fine,
for this project's purposes, as long as the map says so with `sidewalk=no`. What's missing is
*information*. Navigation apps, wheelchair routing tools, city planners and researchers all use
OpenStreetMap, and they can't route a child or a wheelchair along a sidewalk the map doesn't know
about.

## 2. The data (`scripts/prepare_data.py`)

| What | Source | Notes |
|---|---|---|
| Streets, sidewalks, crossings, curbs | OpenStreetMap, via Geofabrik's daily Northern California extract | A 660 MB `.osm.pbf` file. PBF is OpenStreetMap's compressed binary format. |
| Schools | NCES (U.S. Department of Education) school characteristics | Location, level, enrollment and free/reduced-price lunch counts for 2024–25. |

The California Department of Education school list now sits behind a CAPTCHA, so the project uses
the federal NCES copy. It has the same schools, plus enrollment and lunch counts.

Only regular elementary, middle and high schools with students are kept. Alternative, special
education and fully virtual schools are left out, because their students often don't walk from
the neighborhood.

## 3. Reading OpenStreetMap (`src/saferoutes/osm.py`)

OpenStreetMap has three kinds of objects:

- **Nodes:** points with a latitude and longitude, for example a crossing.
- **Ways:** ordered lists of nodes, for example a street or a sidewalk.
- **Tags:** `key=value` labels on either, for example `highway=residential` or `sidewalk=both`.

A way only stores the *IDs* of its nodes, not their coordinates. To get a street's shape, the
reader needs every node's location first. `pyosmium` does this with a node-location index
(`with_locations()`): it remembers each node's position as the file streams past, then fills in
the coordinates when it reaches the ways.

The reader keeps only:

- **Streets people walk along:** `highway=residential`, `unclassified`, `living_street`,
  `tertiary`, `secondary`, `primary`. Freeways (`motorway`, `trunk`) are left out because people
  can't walk on them. Driveways and parking aisles (`service`) are left out too.
- **Sidewalks drawn as their own line:** `highway=footway` + `footway=sidewalk`.
- **Crossings:** points tagged `highway=crossing`, or lines tagged `footway=crossing`.
- **Curbs:** points with `kerb=*` or `barrier=kerb`.

## 4. Measuring a walk zone (`src/saferoutes/measure.py`)

Each school gets a circle with an **800 m** radius, about half a mile. That's a common "walking
distance" in Safe Routes to School programs. Everything is converted to metres with a flat
projection centred on the county (see `geo.py`). Over a county this size, that's accurate to
well under 1%.

### Sidewalk information

For every street inside the circle, the code measures how much of its length is:

1. **Tagged:** the street has any of `sidewalk`, `sidewalk:both`, `sidewalk:left` or
   `sidewalk:right`, or
2. **Drawn:** a separate sidewalk line runs within **20 m**. The code puts a 20 m buffer around
   every sidewalk line and measures how much of the street falls inside, so a sidewalk that only
   covers half a block only counts for that half.

`sidewalk_known_share = (tagged + drawn) / total street length`.

### Crossings

First, the code finds intersections. A street is often stored as several ways joined end to end,
so "two ways share a node" isn't enough. An intersection is a node shared by **differently named**
streets, where at least one is a busier road (`tertiary` or higher). Those are the crossings that
matter most for children.

A crossing counts as mapped if a crossing point or crossing line is within **30 m**. That's
because mappers usually put the crossing on the crosswalk, not at the exact centre of the
intersection.

### Spatial indexes

There are about 400 schools and tens of thousands of streets, and checking every school against
every street would be slow. An **STRtree** (from Shapely) indexes shapes by their bounding boxes,
so each walk zone only examines the streets that could possibly touch it.

## 5. The to-do list

`todo_features` collects, across all walk zones combined:

- each piece of street with no sidewalk information (orange), and
- each busier intersection with no crossing nearby (red),

and records which schools' zones each one falls in. Overlapping zones would otherwise list the
same street twice, so the pieces come from the *union* of all zones and each appears once.

The dashboard can give any school its own to-do file to load into the iD editor. The file is a
guide for where to look, **not data to copy into the map**. OpenStreetMap only accepts edits made
by hand from allowed sources (see [MAPPING_GUIDE.md](MAPPING_GUIDE.md)).

## 6. Comparing schools (`src/saferoutes/analysis.py`)

- **County and group totals are length-weighted:** total known km ÷ total street km. Averaging
  each school's percentage instead would let a school with 2 km of streets count as much as one
  with 20 km.
- **School income:** schools are split into fifths by the share of students on free or
  reduced-price lunch, a common stand-in for family income.
- **Priority list:** elementary and middle schools, ranked by kilometres of street with no
  sidewalk information. Younger children are the ones who walk with parents, and the most
  unmapped streets means the most useful work.

## 7. Tracking the volunteering (`src/saferoutes/contrib.py`)

Every OpenStreetMap edit is a public **changeset**: who made it, when, a comment, and how many
objects changed. `scripts/track_contributions.py` reads a user's changesets from the official
API (read-only, no login) and keeps the ones tagged **#SafeRoutesSCC** or inside the county.

So the volunteer hours in [VOLUNTEER_LOG.md](VOLUNTEER_LOG.md) can be checked against a public
record anyone can open.

Each run of `prepare_data.py` also saves a dated copy of the school table in `data/history/`. The
dashboard's **Progress** tab charts these snapshots, which shows the map improving, school by
school, as the edits are made.

## 8. Tests

The tests build a **tiny fake map** in OpenStreetMap's XML format, so the right answers are known
exactly:

- Main St is split into two ways. The test checks that the split isn't counted as an
  intersection.
- Oak St is tagged `sidewalk=both`, so its 800 m count as known.
- Pine Way has a sidewalk drawn 10 m beside it. Only the part inside the zone counts, and the test
  works it out by geometry: √(500² − 450²) − 50 ≈ 168 m.
- One intersection has a crossing 10 m away and the other has none.

Other tests cover:

- reading changesets and filtering them by hashtag and county,
- the length-weighted totals,
- the editor link,
- the per-school to-do files,
- the report figures,
- the dashboard rendering and responding to the school picker.

## 9. Limits

- A sidewalk drawn on one side of a street counts that stretch of street as known, even if the
  other side is unmapped.
- A red intersection may truly have no crosswalk. It's a place to check, not a mistake.
- NCES school points can sit at the edge of a campus, which shifts the walk zone slightly.
- "Mapped" doesn't mean "safe". This measures the map, not the streets.
