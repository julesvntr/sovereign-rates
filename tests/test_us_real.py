from datetime import date

import us_real

SAMPLE = '''Date,"5 YR","7 YR","10 YR","20 YR","30 YR"
12/11/2026,2.64,2.71,2.79,3.03,3.17
12/10/2026,2.64,2.71,2.80,,3.18
'''


def test_parse_maps_columns():
    rows = us_real.parse_csv(SAMPLE)
    assert sorted(rows) == ["2026-12-10", "2026-12-11"]
    assert rows["2026-12-11"] == [2.64, 2.71, 2.79, 3.03, 3.17]
    assert rows["2026-12-10"][3] is None


def test_collect_writes_real_curve_metadata_and_survives_a_failed_year():
    def fetch(year):
        if year == 2025:
            raise OSError("timeout")
        return us_real.parse_csv(SAMPLE.replace("2026", str(year)))
    curve, failures = us_real.collect(fetch=fetch, existing={"dates": ["2015-01-02"], "values": [[0.1] * 5]}, today=date(2026, 12, 13))
    assert failures == [2025]
    assert curve["id"] == "us_real" and curve["tenors"] == ["5Y", "7Y", "10Y", "20Y", "30Y"]
    assert curve["dates"][-1] == "2026-12-11"
