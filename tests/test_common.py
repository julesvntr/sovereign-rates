import json

import common


def test_tenor_years():
    assert common.tenor_years("3M") == 0.25
    assert common.tenor_years("1M") == 0.0833
    assert common.tenor_years("30Y") == 30.0


def test_merge_keeps_old_value_when_new_is_missing():
    old = {"2026-01-02": [1.0, 2.0]}
    new = {"2026-01-02": [1.5, None], "2026-01-05": [1.6, 2.1]}
    assert common.merge_rows(old, new) == {"2026-01-02": [1.5, 2.0], "2026-01-05": [1.6, 2.1]}


def test_build_curve_sorts_drops_empty_and_old_rows():
    rows = {"2026-01-05": [1.23456, None], "2007-12-31": [1.0, 1.0], "2026-01-02": [None, None], "2015-01-02": [0.5, 0.6]}
    c = common.build_curve({"id": "x"}, ["1Y", "10Y"], rows, decimals=2)
    assert c["dates"] == ["2015-01-02", "2026-01-05"]
    assert c["values"][1] == [1.23, None]
    assert c["years"] == [1.0, 10.0]


def test_write_curve_writes_json_and_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "CURVES", tmp_path)
    c = common.build_curve({"id": "t"}, ["1Y"], {"2020-01-02": [1.5], "2020-01-03": [None]})
    c["values"].append([None]); c["dates"].append("2020-01-03")
    common.write_curve(c)
    assert json.loads((tmp_path / "t.json").read_text())["dates"][0] == "2020-01-02"
    assert (tmp_path / "t.csv").read_text().splitlines() == ["date,1Y", "2020-01-02,1.5", "2020-01-03,"]


def test_parse_float():
    assert common.parse_float(" 4.18 ") == 4.18
    assert common.parse_float("") is None and common.parse_float("N/A") is None and common.parse_float("x") is None


def test_needs_backfill():
    assert common.needs_backfill(None)
    assert common.needs_backfill({"dates": ["2015-01-02"]})
    assert not common.needs_backfill({"dates": ["2008-01-02"]})
