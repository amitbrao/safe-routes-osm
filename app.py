"""Safe Routes to School mapping dashboard.

    streamlit run app.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from saferoutes import analysis as A  # noqa: E402
from saferoutes.analysis import WALK_ZONE_M  # noqa: E402

DATA = ROOT / "data"
REPO = "https://github.com/amitbrao/safe-routes-osm"
ORANGE, RED, BLUE = "#f08c00", "#e03131", "#1c7ed6"

st.set_page_config(page_title="Safe Routes to School: mapping sidewalks", page_icon="🚸", layout="wide")


@st.cache_data
def load():
    df = A.load_schools(DATA)
    sidewalks, crossings = A.load_todo(DATA)
    history = A.load_history(DATA)
    snapshot = json.loads((DATA / "snapshot.json").read_text())
    contrib_path = DATA / "contributions.json"
    contrib = json.loads(contrib_path.read_text()) if contrib_path.exists() else None
    return df, sidewalks, crossings, history, snapshot, contrib


df, todo_sw, todo_cx, history, snapshot, contrib = load()
totals = A.county_totals(df)


def line_xy(geoms):
    lon, lat = [], []
    for g in geoms:
        for part in getattr(g, "geoms", [g]):
            xs, ys = part.xy
            lon += list(xs) + [None]
            lat += list(ys) + [None]
    return lon, lat


def circle(lat, lon, r_m, n=72):
    dlat = r_m / 110_574
    dlon = r_m / (111_320 * math.cos(math.radians(lat)))
    pts = [(lon + dlon * math.cos(2 * math.pi * k / n), lat + dlat * math.sin(2 * math.pi * k / n))
           for k in range(n + 1)]
    return [p[0] for p in pts], [p[1] for p in pts]


# ---------------------------------------------------------------- header
st.title("🚸 Mapping the walk to school")
st.markdown(
    "Kids walking to school need sidewalks and safe crossings, and so do the apps, city planners "
    "and accessibility tools that rely on **OpenStreetMap**, the free map anyone can edit. This "
    "dashboard measures how much of that information is mapped within a "
    f"**{WALK_ZONE_M} m walk** (about half a mile) of each public school in **Santa Clara County**, "
    "and lists what's missing so volunteers can add it."
)
c = st.columns(4)
c[0].metric("Schools", f"{totals['schools']}", delta_arrow="off")
c[1].metric("Streets with sidewalk info",
            f"{snapshot.get('streets_near_schools_known_share', totals['sidewalk_known_share']):.0%}",
            f"{snapshot['streets_near_schools_km']:,.0f} km near schools", delta_color="off", delta_arrow="off")
c[2].metric("Crossings mapped", f"{totals['crossing_share']:.0%}", "at busier intersections",
            delta_color="off", delta_arrow="off")
c[3].metric("Left to map", f"{snapshot['todo_sidewalk_km']:,.0f} km",
            f"and {snapshot['todo_crossings']:,} intersections", delta_color="off", delta_arrow="off")

with st.sidebar:
    st.header("About")
    st.markdown(
        f"OpenStreetMap data as of **{(snapshot['osm_data_as_of'] or '')[:10]}**.\n\n"
        f"Schools: NCES, {snapshot['school_year']}.\n\n"
        f"[Code, data and mapping guide on GitHub]({REPO})"
    )
    st.caption("Map data © OpenStreetMap contributors, available under the Open Database License.")

tab_school, tab_map, tab_gaps, tab_progress, tab_method = st.tabs(
    ["📍 Map a school", "🗺️ County map", "📊 Where the gaps are", "📈 Progress", "ℹ️ How it works"])

# ---------------------------------------------------------------- map a school
with tab_school:
    top = A.priority(df, n=len(df))
    order = list(top["nces_id"]) + [i for i in df.sort_values("school")["nces_id"] if i not in set(top["nces_id"])]
    names = df.set_index("nces_id")
    label = {i: f"{names.at[i, 'school']} ({names.at[i, 'city']})" for i in order}
    by_label = {label[i]: i for i in order}
    sel = by_label[st.selectbox("School (elementary and middle schools with the most unmapped streets first)",
                                list(by_label))]
    s = names.loc[sel]

    m = st.columns(4)
    m[0].metric("Streets in walk zone", f"{s['street_km']:.1f} km", delta_arrow="off")
    m[1].metric("With sidewalk info", f"{s['sidewalk_known_share']:.0%}", delta_arrow="off")
    m[2].metric("No sidewalk info", f"{s['sidewalk_missing_km']:.1f} km", delta_arrow="off")
    m[3].metric("Intersections to check", f"{int(s['crossings_missing'])} of {int(s['intersections'])}",
                delta_arrow="off")

    sw_items, mine_cx = A.school_todo(todo_sw, todo_cx, sel, s["lat"], s["lon"])
    mine_sw = [g for _, g in sw_items]

    fig = go.Figure()
    zx, zy = circle(s["lat"], s["lon"], WALK_ZONE_M)
    fig.add_trace(go.Scattermap(lon=zx, lat=zy, mode="lines", line=dict(color=BLUE, width=2),
                                name=f"{WALK_ZONE_M} m walk zone", hoverinfo="skip"))
    lx, ly = line_xy(mine_sw)
    fig.add_trace(go.Scattermap(lon=lx, lat=ly, mode="lines", line=dict(color=ORANGE, width=4),
                                name="No sidewalk info", hoverinfo="skip"))
    if mine_cx:
        fig.add_trace(go.Scattermap(
            lon=[g.x for _, g in mine_cx], lat=[g.y for _, g in mine_cx], mode="markers",
            marker=dict(size=10, color=RED), name="No crossing mapped",
            text=[p["streets"] or "intersection" for p, _ in mine_cx], hovertemplate="%{text}<extra></extra>"))
    fig.add_trace(go.Scattermap(lon=[s["lon"]], lat=[s["lat"]], mode="markers+text",
                                marker=dict(size=14, color="black"), text=[s["school"]],
                                textposition="top center", name="School", hoverinfo="skip"))
    fig.update_layout(map=dict(style="carto-positron", center=dict(lat=s["lat"], lon=s["lon"]), zoom=13.9),
                      height=560, margin=dict(l=0, r=0, t=0, b=0),
                      legend=dict(orientation="h", y=0.01, x=0.01, bgcolor="rgba(255,255,255,0.8)"))
    st.plotly_chart(fig, width="stretch")

    b = st.columns([1.2, 1, 1.8])
    b[0].link_button("✏️ Open editor", A.editor_url(s["lat"], s["lon"], s["school"]),
                     width="stretch")
    b[1].download_button("⬇️ To-do layer", A.todo_for_school(todo_sw, todo_cx, sel, s["lat"], s["lon"]),
                         file_name=f"todo_{sel}.geojson", mime="application/geo+json", width="stretch")
    b[2].caption(
        "The editor opens at this school with the changeset comment and **#SafeRoutesSCC** filled in. "
        "To see the orange and red to-do items there, open **Map Data** (shortcut **U**), choose "
        "**Custom Map Data**, and pick the downloaded file. The layer only shows where to look; "
        "always map from imagery or a walk, never by copying the layer. See the "
        f"[mapping guide]({REPO}/blob/main/MAPPING_GUIDE.md).")

    if not history.empty and history["snapshot"].nunique() > 1:
        st.subheader("This school over time")
        st.dataframe(A.school_progress(history, sel), hide_index=True)

# ---------------------------------------------------------------- county map
with tab_map:
    lx, ly = line_xy([g for _, g in todo_sw])
    fig = go.Figure()
    fig.add_trace(go.Scattermap(lon=lx, lat=ly, mode="lines", line=dict(color=ORANGE, width=1),
                                opacity=0.5, name="No sidewalk info", hoverinfo="skip"))
    fig.add_trace(go.Scattermap(
        lon=df["lon"], lat=df["lat"], mode="markers", name="School",
        marker=dict(size=9, color=df["sidewalk_known_share"] * 100, colorscale="RdYlGn", cmin=0, cmax=100,
                    colorbar=dict(title="Sidewalk<br>info %", thickness=12)),
        text=df["school"] + " (" + df["city"] + ")<br>" + (df["sidewalk_known_share"] * 100).round().astype(int).astype(str)
        + "% of streets have sidewalk info", hovertemplate="%{text}<extra></extra>"))
    fig.update_layout(map=dict(style="carto-positron", center=dict(lat=37.22, lon=-121.88), zoom=9.1),
                      height=620, margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.caption("Each dot is a school, colored by how much of the street network within "
               f"{WALK_ZONE_M} m has sidewalk information. Orange lines are the streets still missing it.")

# ---------------------------------------------------------------- gaps
def paired(table, labels, xtitle):
    t = pd.DataFrame({"group": labels,
                      "Streets with sidewalk info": table["sidewalk_known_share"].values * 100,
                      "Busier intersections with a crossing": table["crossing_share"].values * 100})
    long = t.melt("group", var_name="measure", value_name="pct")
    fig = px.bar(long, x="group", y="pct", color="measure", barmode="group", text_auto=".0f",
                 color_discrete_map={"Streets with sidewalk info": BLUE,
                                     "Busier intersections with a crossing": ORANGE})
    fig.update_layout(yaxis=dict(title="%", range=[0, 100]), xaxis_title=xtitle, legend_title=None,
                      legend=dict(orientation="h", y=-0.25), height=420, margin=dict(t=10))
    return fig


with tab_gaps:
    st.subheader("By school income")
    frl = A.by_frl(df)
    st.plotly_chart(paired(frl, [f"{a} ({b})" for a, b in zip(frl.index, frl["frl_range"])],
                           "Schools in fifths by share of students on free or reduced-price lunch"),
                    width="stretch")
    st.caption("Higher-poverty schools look better mapped mostly because most of them are in San Jose, "
               "where volunteers have mapped almost every sidewalk. Within San Jose every income group is "
               "93–96%; outside it there is no steady trend by income.")
    st.subheader("By school level")
    lvl = A.by_level(df)
    st.plotly_chart(paired(lvl, list(lvl.index), ""), width="stretch")
    st.subheader("By city")
    city = A.by_city(df).reset_index()
    st.dataframe(city.rename(columns={"city": "City", "schools": "Schools", "street_km": "Street km",
                                      "sidewalk_known_share": "Sidewalk info",
                                      "crossing_share": "Crossings mapped",
                                      "median_school_share": "Median school"}),
                 hide_index=True, width="stretch",
                 column_config={"Street km": st.column_config.NumberColumn(format="%.0f"),
                                **{c: st.column_config.ProgressColumn(c, format="percent", min_value=0, max_value=1)
                                   for c in ["Sidewalk info", "Crossings mapped", "Median school"]}})

# ---------------------------------------------------------------- progress
with tab_progress:
    prog = A.progress(history)
    if contrib:
        st.subheader("Volunteer edits")
        k = st.columns(3)
        k[0].metric("Changesets", contrib["changesets"], delta_arrow="off")
        k[1].metric("Map changes", f"{contrib['changes']:,}", delta_arrow="off")
        k[2].metric("Days mapping", contrib["days_active"], delta_arrow="off")
        st.markdown(f"Every edit is public: [{contrib['user']}'s edit history]({contrib['profile']}).")
    if len(prog) > 1:
        fig = px.line(prog, x="snapshot", y=["sidewalk_known_share", "crossing_share"], markers=True)
        fig.update_layout(yaxis=dict(title="Share mapped", tickformat=".0%", range=[0, 1]), xaxis_title=None,
                          legend_title=None, height=380)
        st.plotly_chart(fig, width="stretch")
    else:
        st.info(f"Baseline recorded on {prog['snapshot'].iloc[0] if len(prog) else 'n/a'}. Each time the data is "
                "refreshed a new snapshot is saved, and this tab charts how the map improves.")

# ---------------------------------------------------------------- method
with tab_method:
    st.markdown(f"""
**Walk zone.** A circle of {WALK_ZONE_M} m (about half a mile) around each school, the distance
many Safe Routes to School programs use for walking.

**Streets counted.** Residential streets up to primary roads. Freeways, ramps, driveways and
parking aisles are left out.

**Sidewalk info.** A street counts as mapped if it has a `sidewalk=*` tag (including
`sidewalk=no`), or if a sidewalk drawn as its own line runs within 20 m of it. This measures
whether the *map* knows, not whether a sidewalk exists.

**Crossings.** Places where differently named streets meet and at least one is a busier road
(tertiary, secondary or primary). A crossing counts as mapped if a crossing point or crossing line
is within 30 m.

**Limits.** A sidewalk drawn on one side of a street counts the whole street as known. Some
intersections genuinely have no crosswalk, so a red dot means "check", not "missing". School
locations are NCES's coordinates, which can sit a little off the building.

Data: OpenStreetMap via Geofabrik (© OpenStreetMap contributors, ODbL) and NCES school
characteristics, {snapshot['school_year']}.
""")
