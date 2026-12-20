from saferoutes.contrib import in_county, is_project_edit, parse_changesets, summarise

XML = """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6">
  <changeset id="3" user="mapper" created_at="2026-12-21T18:00:00Z" open="false" changes_count="40"
     min_lat="37.30" min_lon="-121.95" max_lat="37.31" max_lon="-121.94">
    <tag k="comment" v="Add sidewalks near Test Elementary #SafeRoutesSCC"/>
    <tag k="created_by" v="iD 2.30"/>
  </changeset>
  <changeset id="2" user="mapper" created_at="2026-12-20T18:00:00Z" open="false" changes_count="12"
     min_lat="37.32" min_lon="-121.90" max_lat="37.33" max_lon="-121.89">
    <tag k="comment" v="Crossings on Main St"/>
  </changeset>
  <changeset id="1" user="mapper" created_at="2026-12-19T18:00:00Z" open="false" changes_count="5"
     min_lat="40.70" min_lon="-74.01" max_lat="40.71" max_lon="-74.00">
    <tag k="comment" v="Fixed a cafe in New York"/>
  </changeset>
</osm>"""


def test_parse():
    rows = parse_changesets(XML)
    assert [r["changeset"] for r in rows] == [3, 2, 1]
    assert rows[0]["changes"] == 40 and rows[0]["editor"] == "iD 2.30"
    assert rows[0]["bbox"] == (-121.95, 37.30, -121.94, 37.31)


def test_project_filter():
    rows = parse_changesets(XML)
    assert is_project_edit(rows[0]) and not is_project_edit(rows[1])
    assert in_county(rows[1]["bbox"]) and not in_county(rows[2]["bbox"])
    assert is_project_edit({"comment": "", "hashtags": "#SafeRoutesSCC;#other"})


def test_summarise_keeps_county_and_hashtag_edits():
    table, totals = summarise(parse_changesets(XML))
    assert list(table["changeset"]) == [3, 2]  # New York edit dropped
    assert totals == {"changesets": 2, "changes": 52, "days_active": 2,
                      "first": "2026-12-20", "last": "2026-12-21"}


def test_summarise_empty():
    table, totals = summarise([])
    assert table.empty and totals["changesets"] == 0
