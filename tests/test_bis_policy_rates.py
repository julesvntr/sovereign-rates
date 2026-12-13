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
