import math
import random

import spreads
import stress_index as si


def test_spread_series_uses_common_dates_only():
    it = {"2026-01-02": 4.0, "2026-01-05": 4.1, "2026-01-06": 4.2}
    de = {"2026-01-02": 2.5, "2026-01-06": 2.6}
    assert spreads.spread_series(it, de) == [("2026-01-02", 150.0), ("2026-01-06", 160.0)]


def test_stats_changes_and_percentile():
    pts = [("2025-12-01", 100.0), ("2026-11-01", 120.0), ("2026-11-28", 130.0), ("2026-12-05", 125.0)]
    s = spreads.stats(pts)
    assert s["bp"] == 125.0 and s["changes"]["1w"] == -5.0 and s["changes"]["1y"] == 25.0
    assert s["max"] == ["2026-11-28", 130.0] and s["percentile"] == 75.0


def test_monthly_spreads_against_germany():
    irs = {"months": ["2011-11", "2011-12"], "source": "s", "basis": "b",
           "values": {"DE": [1.87, 1.93], "IT": [7.06, None], "FR": [3.41, 3.16]}}
    m = spreads.monthly_spreads(irs)
    assert m["bp"]["IT"] == [519.0, None] and m["bp"]["FR"] == [154.0, 123.0]


def synthetic(n=150, seed=1):
    rnd = random.Random(seed)
    months = [f"{2000 + i // 12}-{i % 12 + 1:02d}" for i in range(n)]
    bp = {}
    for c, base in (("FR", 40), ("IT", 120), ("ES", 90)):
        x, vals = base, []
        for _ in range(n):
            x = max(0, x + rnd.gauss(0, 12))
            vals.append(round(x, 1))
        bp[c] = vals
    bp["ES"][5] = None
    return months, bp


def test_index_bounds_and_exact_contributions():
    months, bp = synthetic()
    series = si.compute(months, bp, burn_in=24)
    for c in ("FR", "IT", "ES"):
        for p in series[c]:
            assert 0 <= p["essi"] <= 1
            assert all(0 < z <= 1 for z in p["z"].values())
            assert math.isclose(sum(p["contrib"].values()), p["essi"], abs_tol=2e-4)  # rounding to 4 decimals
    assert all(0 <= p["essi"] <= 1 for p in series["EA"])


def test_no_look_ahead_after_burn_in():
    months, bp = synthetic()
    full = si.compute(months, bp, burn_in=24)
    cut = 100
    trunc = si.compute(months[:cut], {c: v[:cut] for c, v in bp.items()}, burn_in=24)
    for c in ("FR", "IT", "ES", "EA"):
        a = {p["month"]: p["essi"] for p in full[c] if not p["ex_post"]}
        b = {p["month"]: p["essi"] for p in trunc[c] if not p["ex_post"]}
        assert b and all(math.isclose(a[m], b[m], abs_tol=1e-9) for m in b)


def test_perfectly_correlated_inputs_give_p_squared():
    z = [[0.8, 0.8]] * 200
    essi, contrib = si.country_index(z)
    assert math.isclose(essi[-1], 0.64, rel_tol=1e-3)  # (w.z)^2 with w = 1/2, z = 0.8: (0.4 + 0.4)^2
    assert math.isclose(sum(contrib[-1]), essi[-1], rel_tol=1e-12)


def test_recursive_ranks_pool_countries_and_flag_burn_in():
    months = ["2000-01", "2000-02", "2000-03"]
    ranks, ex_post = si.recursive_ranks({"A": [1, 3, 2], "B": [2, None, 4]}, months, burn_in=1)
    assert ex_post == [True, False, False]
    assert ranks["A"][1] == 1.0  # 3 is the largest of {1, 2, 3}
    assert ranks["B"][1] is None
    assert math.isclose(ranks["A"][2], 3 / 5) and ranks["B"][2] == 1.0


def test_gdp_weights_use_previous_year_and_fall_back_to_equal():
    gdp = {"FR": {"2024": 300.0}, "IT": {"2024": 200.0}, "ES": {"2023": 100.0, "2024": 500.0}}
    w = si.gdp_weights(gdp, "2025-03", ["FR", "IT", "ES"])
    assert math.isclose(w["FR"], 0.3) and math.isclose(w["ES"], 0.5)
    assert si.gdp_weights(gdp, "2024-03", ["FR", "IT", "ES"]) == {c: 1 / 3 for c in ("FR", "IT", "ES")}


def test_episode_check_reads_landmarks_only():
    series = {"IT": [{"month": "2011-10", "essi": 0.5, "ex_post": False}, {"month": "2011-11", "essi": 0.9, "ex_post": False},
                     {"month": "2011-12", "essi": 0.7, "ex_post": False}]}
    eps = [{"id": "a", "title": "t", "date": "2011-11-09", "countries": ["IT"], "importance": 3},
           {"id": "b", "title": "u", "date": "2011-11-09", "countries": ["IT"], "importance": 2}]
    out = si.episode_check(series, eps)
    assert len(out) == 1 and out[0]["peak_pm1"] == 0.9 and out[0]["percentile"] == 100.0


def test_v3_is_rms_of_last_three_monthly_changes():
    months = ["2020-01", "2020-02", "2020-03", "2020-04", "2020-05"]
    ind = si.indicators(months, {"FR": [50.0, 53.0, 49.0, 49.0, None]})["FR"]
    assert ind["V3"][:3] == [None, None, None]
    assert math.isclose(ind["V3"][3], math.sqrt((9 + 16 + 0) / 3))
    assert ind["V3"][4] is None
    d10 = si.indicators(months, {"FR": [50.0, 53.0, 49.0, 49.0, None]}, vol="D10")["FR"]["V3"]
    assert d10 == [None, 3.0, 4.0, 0.0, None]


def test_episode_check_maps_each_episode_to_one_series():
    pts = [{"month": "2012-06", "essi": 0.5, "ex_post": False}, {"month": "2012-07", "essi": 0.9, "ex_post": False}]
    series = {"IT": pts, "ES": pts, "EA": pts}
    eps = [{"id": "es", "title": "Bonos-Bund record", "date": "2012-07-24", "countries": ["ES", "IT"], "importance": 3},
           {"id": "tpi", "title": "TPI", "date": "2012-07-21", "countries": ["IT", "EA"], "importance": 3}]
    out = si.episode_check(series, eps)
    assert [(o["id"], o["series"]) for o in out] == [("es", "ES"), ("tpi", "EA")]
