import bis_policy_rates as bis

API = "STRUCTURE,STRUCTURE_ID,ACTION,FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\n" + "\n".join([
    "dataflow,BIS:WS_CBPOL(1.0),I,D,JP,2007-12-31,0.1",
    "dataflow,BIS:WS_CBPOL(1.0),I,D,JP,2024-07-31,0.1",
    "dataflow,BIS:WS_CBPOL(1.0),I,D,JP,2024-08-01,0.25",
    "dataflow,BIS:WS_CBPOL(1.0),I,M,JP,2024-08,0.25",
    "dataflow,BIS:WS_CBPOL(1.0),I,D,SE,2026-01-02,1.75",
    "dataflow,BIS:WS_CBPOL(1.0),I,D,DE,1998-12-31,3.0",
])
FLAT = '"FREQ:Frequency","REF_AREA:Reference area","TIME_PERIOD:Time period or range","OBS_VALUE:Observation Value"\n' + \
    '"D:Daily","IN:India","2026-01-05","5.25"\n"D:Daily","IN:India","2026-02-06","5.0"\n'


def test_parse_api_csv_keeps_daily_series_from_start():
    data = bis.parse_csv(API)
    assert set(data) == {"JP", "SE"}
    assert data["JP"] == {"2024-07-31": 0.1, "2024-08-01": 0.25}


def test_parse_flat_bulk_csv():
    assert bis.parse_csv(FLAT) == {"IN": {"2026-01-05": 5.25, "2026-02-06": 5.0}}


def test_build_world_and_boj():
    data = bis.parse_csv(API)
    world = bis.build_world(data, "test")
    codes = [e["code"] for e in world["economies"]]
    assert codes == ["JP", "SE"]  # display order follows ECONOMIES
    jp = world["economies"][0]
    assert jp["latest"] == 0.25 and jp["last_change"] == "2024-08-01" and jp["last_obs"] == "2024-08-01"
    assert "US" in world["missing"]
    assert world["economies"][1]["last_change"] is None
    boj = bis.build_boj(data["JP"])
    assert boj["series"]["policy_rate"]["steps"][-1] == ["2024-08-01", 0.25]
    assert "BIS" in boj["attribution"]


def test_economy_list_has_no_duplicates_and_covers_big_economies():
    codes = [e[0] for e in bis.ECONOMIES]
    assert len(codes) == len(set(codes))
    for c in ("US", "XM", "GB", "JP", "CN", "IN", "RU", "BR", "CA", "SE", "CH", "KR"):
        assert c in codes


def test_compare_steps_separates_timing_from_real_differences():
    from policy import compare_steps
    ref = [["2015-01-01", 0.5], ["2016-03-16", 0.25]]
    other = [["2015-01-01", 0.5], ["2016-03-14", 0.25], ["2016-06-01", 1.0]]
    dates = ["2015-06-01", "2016-03-14", "2016-03-15", "2016-04-01", "2016-06-01", "2016-07-01"]
    res = compare_steps(ref, other, dates)
    assert res["days"] == 6 and res["agree"] == 2 and res["timing"] == 3 and res["differ"] == 1


def test_cross_check_uses_bis_definitions():
    origin = {
        "fed": {"series": {"lower": {"steps": [["2015-01-01", 0.0], ["2015-12-17", 0.25]]},
                           "upper": {"steps": [["2015-01-01", 0.25], ["2015-12-17", 0.5]]}}},
        "ecb": {"series": {"mro": {"steps": [["2015-01-01", 0.05], ["2016-03-16", 0.0]]},
                           "dfr": {"steps": [["2015-01-01", -0.2], ["2024-09-18", 3.5]]}}},
    }
    bis_data = {"US": {"2015-06-01": 0.125, "2016-01-04": 0.375},
                "XM": {"2015-06-01": 0.05, "2016-06-01": 0.0, "2024-10-01": 3.5}}
    checks = {c["code"]: c for c in bis.cross_check(bis_data, origin)}
    assert checks["US"]["agree"] == 2 and checks["US"]["differ"] == 0
    assert checks["XM"]["agree"] == 3 and checks["XM"]["differ"] == 0
    assert "GB" not in checks


def test_long_stretch_without_a_rate_is_a_hole_not_a_flat_line():
    from policy import level_on, to_steps
    daily = {"2013-04-02": 0.05, "2013-04-03": 0.05, "2013-04-04": None, "2016-09-20": None, "2016-09-21": -0.1, "2016-10-10": -0.1}
    steps = to_steps(daily, gap_days=bis.GAP_DAYS)
    assert steps == [["2013-04-02", 0.05], ["2013-04-04", None], ["2016-09-21", -0.1]]
    assert level_on(steps, "2015-08-04") is None and level_on(steps, "2016-10-01") == -0.1
    assert to_steps({"2013-04-02": 0.05, "2013-05-10": 0.05}, gap_days=bis.GAP_DAYS) == [["2013-04-02", 0.05]]


def test_published_japan_series_has_the_documented_hole():
    from policy import level_on, load_policy
    steps = load_policy("boj")["series"]["policy_rate"]["steps"]
    assert ["2013-04-04", None] in steps and level_on(steps, "2016-09-20") is None and level_on(steps, "2016-09-21") == -0.1


def test_hand_entered_decisions_are_dated_and_sourced():
    from policy import load_policy
    for d in load_policy("decisions")["decisions"]:
        assert d["code"] in {e[0] for e in bis.ECONOMIES}
        assert d["decided"] <= d["effective"] and -1 < d["rate"] < 100
        assert d["source_url"].startswith("https://")
