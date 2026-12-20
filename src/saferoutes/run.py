"""Turn data/ into report tables, figures and headline numbers.

    python -m saferoutes.run
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import analysis as A
from . import plots

ROOT = Path(__file__).resolve().parents[2]


def run(data: Path, out: Path) -> dict:
    out = Path(out)
    figs = out / "figures"
    figs.mkdir(parents=True, exist_ok=True)

    df = A.load_schools(data)
    sidewalks, crossings = A.load_todo(data)
    level = A.by_level(df)
    frl = A.by_frl(df)
    city = A.by_city(df)
    top = A.priority(df)
    totals = A.county_totals(df)

    level.to_csv(out / "by_level.csv", float_format="%.4f")
    frl.to_csv(out / "by_free_lunch.csv", float_format="%.4f")
    city.to_csv(out / "by_city.csv", float_format="%.4f")
    top.to_csv(out / "priority_schools.csv", index=False, float_format="%.4f")

    plots.school_map(df, sidewalks, figs / "school_map.png")
    plots.by_level(level, figs / "by_level.png")
    lo, hi = frl["sidewalk_known_share"].iloc[0], frl["sidewalk_known_share"].iloc[-1]
    title = "Higher-poverty schools look better mapped, mostly because most are in San Jose"
    plots.by_frl(frl, figs / "by_free_lunch.png", title)
    plots.priority(top, figs / "priority_schools.png")
    plots.cities(city, figs / "cities.png")

    snapshot = json.loads((Path(data) / "snapshot.json").read_text())
    metrics = {**snapshot, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in totals.items()},
               "frl_lowest_fifth_share": round(float(lo), 4), "frl_highest_fifth_share": round(float(hi), 4),
               "top_priority": top["school"].head(5).tolist()}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=ROOT / "data", type=Path)
    ap.add_argument("--out", default=ROOT / "reports", type=Path)
    a = ap.parse_args()
    print(json.dumps(run(a.data, a.out), indent=2))


if __name__ == "__main__":
    main()
