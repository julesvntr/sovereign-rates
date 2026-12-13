import ecb_curves

HEAD = "KEY,FREQ,REF_AREA,CURRENCY,PROVIDER_FM,INSTRUMENT_FM,PROVIDER_FM_ID,DATA_TYPE_FM,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
SAMPLE = HEAD + "\n".join([
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y,B,U2,EUR,4F,G_N_A,SV_C_YM,SR_10Y,2026-12-08,3.2292059518,A",
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y,B,U2,EUR,4F,G_N_A,SV_C_YM,SR_10Y,2026-12-09,3.2101,A",
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M,B,U2,EUR,4F,G_N_A,SV_C_YM,SR_3M,2026-12-08,1.9512,A",
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_9M,B,U2,EUR,4F,G_N_A,SV_C_YM,SR_9M,2026-12-08,1.99,A",
]) + "\n"


def test_parse_pivots_tenors_into_rows():
    rows = ecb_curves.parse_csv(SAMPLE)
    assert sorted(rows) == ["2026-12-08", "2026-12-09"]
    r = rows["2026-12-08"]
    assert r[ecb_curves.TENORS.index("10Y")] == 3.2292059518
    assert r[ecb_curves.TENORS.index("3M")] == 1.9512
    assert rows["2026-12-09"][ecb_curves.TENORS.index("3M")] is None


def test_incremental_start_overlaps_last_days():
    assert ecb_curves.start_for(None) == "2015-01-01"
    assert ecb_curves.start_for({"dates": ["2015-01-02", "2026-12-11"]}) == "2026-12-01"


def test_collect_merges_and_rounds():
    spec = ecb_curves.CURVES[0]
    existing = {"dates": ["2015-01-02"], "values": [[0.1] * len(ecb_curves.TENORS)]}
    curve = ecb_curves.collect(spec, fetcher=lambda key, start: ecb_curves.parse_csv(SAMPLE), existing=existing)
    assert curve["id"] == "ea_aaa" and "key" not in curve
    assert curve["dates"] == ["2015-01-02", "2026-12-08", "2026-12-09"]
    assert curve["values"][1][ecb_curves.TENORS.index("10Y")] == 3.229
    assert "Svensson" in curve["basis"]
