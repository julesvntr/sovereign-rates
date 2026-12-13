from datetime import date

import us_treasury

SAMPLE = '''Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
12/31/2025,3.74,3.75,3.67,3.67,3.63,3.59,3.48,3.47,3.55,3.73,3.94,4.18,4.79,4.84
01/02/2025,4.45,,4.36,4.36,4.31,4.25,4.17,4.25,4.29,4.38,4.47,4.57,4.86,4.79
'''
OLD_STYLE = '''Date,"1 Mo","2 Mo","3 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
01/02/2015,0.02,,0.02,0.10,0.25,0.66,1.07,1.61,1.92,2.12,2.41,2.69
'''


def test_parse_maps_columns_and_skips_one_and_a_half_month():
    rows = us_treasury.parse_csv(SAMPLE)
    assert sorted(rows) == ["2025-01-02", "2025-12-31"]
    last = rows["2025-12-31"]
    assert len(last) == len(us_treasury.TENORS)
    assert last[us_treasury.TENORS.index("1M")] == 3.74
    assert last[us_treasury.TENORS.index("10Y")] == 4.18
    assert 3.75 not in last


def test_parse_older_files_without_some_columns():
    row = us_treasury.parse_csv(OLD_STYLE)["2015-01-02"]
    assert row[us_treasury.TENORS.index("2M")] is None
    assert row[us_treasury.TENORS.index("4M")] is None
    assert row[us_treasury.TENORS.index("30Y")] == 2.69


def test_first_run_backfills_from_2015_then_refreshes_two_years():
    today = date(2026, 12, 13)
    assert us_treasury.years_to_fetch(None, today) == list(range(2015, 2027))
    existing = {"dates": ["2015-01-02", "2026-12-11"]}
    assert us_treasury.years_to_fetch(existing, today) == [2025, 2026]


def test_collect_keeps_other_years_when_one_fails():
    def fetch(year):
        if year == 2025:
            raise OSError("timeout")
        return us_treasury.parse_csv(SAMPLE.replace("2025", str(year)))
    existing = {"dates": ["2015-01-02"], "values": [[0.02] + [None] * 12]}
    curve, failures = us_treasury.collect(fetch=fetch, existing=existing, today=date(2026, 6, 1))
    assert failures == [2025]
    assert curve["dates"] == ["2015-01-02", "2026-01-02", "2026-12-31"]
    assert curve["tenors"][0] == "1M" and curve["years"][-1] == 30.0
