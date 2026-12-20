"""Record a volunteer's OpenStreetMap edits for this project.

    python scripts/track_contributions.py --user YOUR_OSM_USERNAME --since 2026-12-01

Reads the public edit history from the OpenStreetMap API (no login) and writes:

* data/contributions.csv   one row per changeset that is tagged #SafeRoutesSCC
                           or lies inside Santa Clara County
* data/contributions.json  totals (changesets, map changes, days active)

Anyone can re-run this to check the numbers: the edits are public at
https://www.openstreetmap.org/user/<username>/history
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saferoutes.contrib import HASHTAG, fetch_changesets, summarise  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--user", required=True, help="OpenStreetMap display name")
    ap.add_argument("--since", default=None, help="only count edits on or after this date (YYYY-MM-DD)")
    ap.add_argument("--hashtag", default=HASHTAG)
    args = ap.parse_args()

    rows = fetch_changesets(args.user, since=args.since)
    table, totals = summarise(rows, args.hashtag)
    totals |= {"user": args.user, "since": args.since, "hashtag": args.hashtag,
               "profile": f"https://www.openstreetmap.org/user/{args.user}/history"}
    out = ROOT / "data"
    table.to_csv(out / "contributions.csv", index=False)
    (out / "contributions.json").write_text(json.dumps(totals, indent=2) + "\n")
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
