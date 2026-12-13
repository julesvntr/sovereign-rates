import decomposition


def curve(cid, tenors, rows):
    return {"id": cid, "tenors": tenors, "dates": [d for d, _ in rows], "values": [v for _, v in rows]}


T = ["5Y", "7Y", "10Y", "20Y", "30Y"]
NOM = curve("us", ["2Y", "5Y", "7Y", "10Y", "20Y", "30Y"],
            [("2026-12-10", [3.5, 3.8, 4.0, 4.2, 4.7, 4.8]), ("2026-12-11", [3.5, 3.9, 4.0, 4.1, 4.6, 4.8])])
REAL = curve("us_real", T, [("2026-12-11", [1.6, 1.8, 1.9, None, 2.4]), ("2026-12-12", [1.0] * 5)])


def test_breakeven_is_nominal_minus_real_on_common_dates():
    be = decomposition.breakeven(NOM, REAL)
    assert be["dates"] == ["2026-12-11"]
    assert be["values"][0] == [2.3, 2.2, 2.2, None, 2.4]
    assert be["tenors"] == T


def test_forward_5y5y():
    c = curve("x", ["5Y", "10Y"], [("2026-01-02", [2.0, 2.5])])
    assert decomposition.forward_5y5y(c) == {"2026-01-02": 3.0}


def test_stats_changes_and_percentile():
    s = {"2025-12-01": 1.0, "2026-11-10": 2.0, "2026-12-10": 1.5, "2026-12-11": 1.6}
    out = decomposition.stats(s)
    assert out["value"] == 1.6 and out["date"] == "2026-12-11"
    assert out["changes_bp"] == {"1d": 10.0, "1m": -40.0, "1y": 60.0}
    assert out["percentile"] == 75.0


def test_build_splits_ten_year_yields():
    be = decomposition.breakeven(NOM, REAL)
    tp = curve("us_acm_tp", [f"{n}Y" for n in range(1, 11)], [("2026-12-10", [0.1] * 9 + [0.7])])
    rny = curve("us_acm_rny", tp["tenors"], [("2026-12-10", [3.6] * 10)])
    kw = curve("us_kw_tp", tp["tenors"], [("2026-12-10", [0.1] * 9 + [0.5])])
    out = decomposition.build({"us": NOM, "us_real": REAL, "us_breakeven": be, "us_acm_tp": tp, "us_acm_rny": rny, "us_kw_tp": kw})
    split = {s["key"]: s for s in out["splits"]}
    assert split["us_10y_inflation"]["parts"] == [["Real yield (TIPS)", 1.9], ["Breakeven inflation", 2.2]]
    assert split["us_10y_acm"]["total"][1] == 4.3
    assert out["tp_models_gap_10y"]["bp"] == 20.0
    assert {m["key"] for m in out["measures"]} >= {"us_real_10y", "us_be_10y", "us_be_5y5y", "us_acm_tp_10y", "us_kw_tp_10y"}


def test_compare_gaps_in_bp():
    out = decomposition.compare("k", "l", {"2026-01-02": 2.1, "2026-01-05": 2.0, "2026-01-06": 9}, {"2026-01-02": 2.0, "2026-01-05": 2.05})
    assert out["days"] == 2 and out["mean_bp"] == 2.5 and out["mean_abs_bp"] == 7.5
    assert out["max_abs_bp"] == 10.0 and out["max_abs_date"] == "2026-01-02" and out["latest_bp"] == -5.0
    assert decomposition.compare("k", "l", {}, {"2026-01-02": 1}) is None
