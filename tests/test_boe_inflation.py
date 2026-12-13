import boe_inflation

SAMPLE = ("DATE,IUDSNZC,IUDMNZC,IUDLNZC,IUDSRZC,IUDMRZC,IUDLRZC,IUDSIZC,IUDMIZC,IUDLIZC\r\n"
          "08 Dec 2026,4.7907,5.106,5.5967,1.5169,2.016,2.4307,3.2738,3.09,3.1659\r\n"
          "09 Dec 2026,4.7876,5.1156,5.6104,1.5035,2.0062,,3.2841,3.1094,\r\n")


def test_parse_splits_series_into_three_files():
    out = boe_inflation.parse_csv(SAMPLE)
    assert set(out) == {"uk_nominal_zc", "uk_real_zc", "uk_implied_inflation"}
    assert out["uk_nominal_zc"]["2026-12-09"] == [4.7876, 5.1156, 5.6104]
    assert out["uk_real_zc"]["2026-12-09"] == [1.5035, 2.0062, None]
    # implied inflation is nominal minus real at the same maturity
    n, r, i = (out[f]["2026-12-08"][1] for f in ("uk_nominal_zc", "uk_real_zc", "uk_implied_inflation"))
    assert abs(n - r - i) < 1e-9


def test_collect_keeps_old_value_when_new_is_missing():
    existing = {"uk_real_zc": {"dates": ["2026-12-09"], "values": [[1.5, 2.0, 2.4]]}}
    curves = boe_inflation.collect(boe_inflation.parse_csv(SAMPLE), existing)
    assert curves["uk_real_zc"]["values"][-1] == [1.5035, 2.0062, 2.4]
    assert curves["uk_implied_inflation"]["license"].startswith("Contains Bank of England data")


def test_url_lists_all_nine_series_from_start():
    u = boe_inflation.url()
    assert "Datefrom=01/Jan/" + boe_inflation.START[:4] in u and u.count("ZC") == 9
