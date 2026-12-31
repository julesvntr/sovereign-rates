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


class Reply:
    def __enter__(self): return self
    def __exit__(self, *exc): return False
    def read(self): return b"ok"


def http(monkeypatch, outcomes):
    """Run http_get against a list of outcomes (exception or reply); return the result or the error, and the pauses."""
    pauses, calls = [], iter(outcomes)

    def urlopen(req, timeout):
        o = next(calls)
        if isinstance(o, Exception):
            raise o
        return o
    monkeypatch.setattr(common, "check_reachable", lambda url: None)
    monkeypatch.setattr(common.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(common.time, "sleep", pauses.append)
    try:
        return common.http_get("https://example.org/x"), pauses
    except Exception as e:
        return e, pauses


def test_http_get_retries_a_timeout_with_growing_pauses(monkeypatch):
    assert http(monkeypatch, [TimeoutError(), TimeoutError(), Reply()]) == (b"ok", [15, 45])
    error, pauses = http(monkeypatch, [TimeoutError()] * 3)
    assert isinstance(error, TimeoutError) and pauses == [15, 45]


def test_http_get_does_not_insist_on_a_refusal(monkeypatch):
    refusal = common.urllib.error.HTTPError("https://example.org/x", 403, "Forbidden", {}, None)
    assert http(monkeypatch, [refusal]) == (refusal, [])


def test_unreachable_server_stops_before_the_request(monkeypatch):
    seen = {}

    def connect(address, timeout):
        seen.update(address=address, timeout=timeout)
        raise TimeoutError
    monkeypatch.setattr(common.socket, "create_connection", connect)
    monkeypatch.setattr(common.time, "sleep", lambda s: None)
    monkeypatch.setattr(common.urllib.request, "urlopen", lambda *a, **k: 1 / 0)
    try:
        common.http_get("https://example.org/x")
    except TimeoutError:
        pass
    assert seen == {"address": ("example.org", 443), "timeout": common.CONNECT_TIMEOUT}
