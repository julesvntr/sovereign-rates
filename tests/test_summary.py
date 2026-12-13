import summary


def curve(cid, basis, rows):
    dates = sorted(rows)
    return {"id": cid, "name": cid, "basis": basis, "tenors": ["3M", "2Y", "5Y", "10Y", "30Y"],
            "years": [0.25, 2, 5, 10, 30], "dates": dates, "values": [rows[d] for d in dates]}


US = curve("us", "par", {
    "2025-12-31": [3.6, 3.5, 3.7, 4.2, 4.8],
    "2026-11-10": [3.9, 3.6, 3.8, 4.3, 4.9],
    "2026-12-04": [3.8, 3.5, 3.7, 4.1, 4.7],
    "2026-12-10": [3.7, 3.4, 3.6, 4.0, 4.6],
    "2026-12-11": [3.7, 3.45, 3.65, 4.05, 4.65],
})
EA = curve("ea_aaa", "spot", {"2026-12-10": [1.9, 2.0, 2.3, 2.8, 3.2], "2026-12-11": [1.9, 2.0, 2.3, 2.85, 3.2]})


def test_window_uses_last_observation_on_or_before_target():
    s = summary.summarize(US)
    assert s["date"] == "2026-12-11"
    assert s["ref_dates"] == {"1d": "2026-12-10", "1w": "2026-12-04", "1m": "2026-11-10", "1y": None, "ytd": "2025-12-31"}
    k = US["tenors"].index("10Y")
    assert s["changes_bp"]["1d"][k] == 5.0
    assert s["changes_bp"]["ytd"][k] == -15.0
    assert s["changes_bp"]["1y"][k] is None


def test_slopes_and_their_changes():
    s = summary.summarize(US)
    assert s["slopes"]["2Y-10Y"]["bp"] == 60.0
    assert s["slopes"]["2Y-10Y"]["change"]["1w"] == 0.0
    assert s["slopes"]["3M-10Y"]["change"]["ytd"] == -25.0


def test_percentile_of_ten_year():
    s = summary.summarize(US)
    assert s["ten_year"]["percentile_since_start"] == 40.0
    assert s["ten_year"]["min"] == 4.0 and s["ten_year"]["max"] == 4.3


def test_cross_spread_flags_basis_and_uses_common_date():
    x = summary.cross_spread(US, EA, "10Y")
    assert x["date"] == "2026-12-11" and x["bp"] == 120.0 and x["same_basis"] is False


def test_build_skips_missing_curves():
    out = summary.build([US, None, EA])
    assert [c["id"] for c in out["curves"]] == ["us", "ea_aaa"]
    assert len(out["cross"]) == 0
