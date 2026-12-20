from saferoutes.run import run


def test_run_writes_everything(data_dir, tmp_path):
    out = tmp_path / "reports"
    m = run(data_dir, out)
    for name in ["by_level.csv", "by_free_lunch.csv", "by_city.csv", "priority_schools.csv", "metrics.json"]:
        assert (out / name).exists(), name
    for fig in ["school_map", "by_level", "by_free_lunch", "priority_schools", "cities"]:
        assert (out / "figures" / f"{fig}.png").stat().st_size > 5000, fig
    assert m["schools"] == 5 and 0 <= m["sidewalk_known_share"] <= 1
