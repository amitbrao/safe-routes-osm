# Mapping guide

How to add sidewalks, crossings and curb ramps around a school in OpenStreetMap, by hand, the way
the OpenStreetMap community expects. Read this once before the first session.

## Before you start

1. **Create your own OpenStreetMap account** at [openstreetmap.org](https://www.openstreetmap.org/user/new).
   Pick a display name you're happy to have on a résumé, because every edit shows it publicly.
2. **Do the built-in walkthrough.** Open the editor (the **Edit** button on openstreetmap.org) and
   follow the iD walkthrough. It takes about 15 minutes.
3. **Read the community rules:**
   - [How to contribute](https://wiki.openstreetmap.org/wiki/How_to_contribute)
   - [Copyright and sources](https://wiki.openstreetmap.org/wiki/Copyright)

## The three rules that matter most

1. **Only use allowed sources.** That means the imagery built into the iD editor (Esri World
   Imagery, Bing, Mapbox), the street-level photos it shows (Mapillary, Panoramax), and what you
   see yourself on a walk.
   **Never copy from Google Maps, Google Street View or Apple Maps.** Their terms forbid it, and
   copied data gets deleted.
2. **Every edit is made by hand.** The to-do layer from this project only shows *where* to look.
   Never import it or copy its lines into the map. Automated or bulk edits need a community review
   first; see the [Automated Edits code of conduct](https://wiki.openstreetmap.org/wiki/Automated_Edits_code_of_conduct).
3. **Map what's really there.** If you can't tell from imagery whether there's a sidewalk, skip it
   and check on foot later. Tagging `sidewalk=no` is useful too, when it's true.

## A mapping session, step by step

1. In the [dashboard](README.md#the-dashboard), pick a school.
   - Click **To-do layer** to download that school's file.
   - Click **Open editor**. The iD editor opens at the school with the
     changeset comment and the `#SafeRoutesSCC` hashtag already filled in.
   - In iD, open **Map Data** (shortcut `U`), choose **Custom Map Data**, click `…` and pick the
     downloaded file. Orange lines are streets with no sidewalk information; red dots are busier
     intersections with no crossing mapped.
2. Switch the background to **Esri World Imagery (Clarity Beta)** or **Bing** to see which shows
   sidewalks most clearly there.
3. Work through the orange streets and red dots (see *What to add* below).
4. Click **Save**. Check the comment describes what you did, for example
   `Add sidewalks and crossings near Lincoln Elementary #SafeRoutesSCC`, and upload.
   Keep each save to a few streets, so each changeset is small and easy to review.
5. Write the session in [VOLUNTEER_LOG.md](VOLUNTEER_LOG.md): the date, time spent, school and
   changeset numbers.

## What to add

### Sidewalks

OpenStreetMap allows two ways to record sidewalks. **Follow whatever is already used on nearby
streets**, so the area stays consistent.

| | Way 1: tag the street | Way 2: draw the sidewalk |
|---|---|---|
| What you do | Select the street and add a tag | Draw a new line along each sidewalk |
| Tags | `sidewalk=both`, `left`, `right` or `no` | On the new line: `highway=footway` + `footway=sidewalk`. On the street: `sidewalk=separate` |
| Good for | Quick coverage of residential streets | Busy roads, school frontages, places where sidewalk routing matters |

"Left" and "right" are relative to the direction the street line was drawn. iD shows that
direction with small arrows when the street is selected.

If you draw sidewalks, connect them to crossings at the corners. That's what lets walking
directions use them.

### Crossings

At each red dot, look at the corners where people cross the busier road:

- **Add a crossing point on the road** where the crosswalk is: `highway=crossing`, plus:
  - `crossing=traffic_signals` if there's a walk signal,
  - `crossing=uncontrolled` if it's painted but has no signal,
  - `crossing=unmarked` if there's a curb ramp but no paint.
  - Add `crossing:markings=zebra` (or `yes` / `no`) for the paint.
- If you drew sidewalks, also draw the crossing as a short line from curb to curb:
  `highway=footway` + `footway=crossing`, with the same `crossing=*` tags.
- If there's **really no crosswalk** at that corner, leave it. The red dot is a place to check,
  not proof something is missing.

### Curb ramps

Where a sidewalk meets a crossing, add a point with `barrier=kerb` and:

- `kerb=lowered` for a curb ramp,
- `kerb=raised` for a full-height curb,
- `kerb=flush` for no step.

Curb ramps matter a lot for wheelchair users and strollers, and they're the least-mapped feature.
They are hard to see in imagery, so they're best added on a walk (see below).

## On foot

Some details only show up in person: curb ramps, broken sidewalks, signal buttons. On a walk
around a school:

- **Android:** [StreetComplete](https://streetcomplete.app/) asks simple questions, such as "Does
  this street have a sidewalk?" or "What kind of crossing is this?", and uploads the answers.
- **iPhone:** [Every Door](https://every-door.app/) or [Go Map!!](https://gomaposm.com/).

Go in daylight, stay on public sidewalks, and don't map while crossing a street.

## Checking your work

- After saving, open your changeset on openstreetmap.org and look at what changed.
- iD's **Issues** panel flags disconnected lines and other common mistakes. Fix them before saving.
- Experienced mappers sometimes comment on changesets. Reply politely, and treat it as free
  mentoring.
- Re-run `python scripts/prepare_data.py` every few weeks to see the measurements improve, and
  `python scripts/track_contributions.py --user <name>` to update your contribution totals.
