import math

import implied_path as ip


def test_pchip_passes_through_nodes_and_stays_monotone():
    f = ip.pchip([0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 2.0, 5.0])
    assert f(1.0) == 2.0 and f(3.0) == 5.0
    assert all(abs(f(1 + k / 10) - 2.0) < 1e-12 for k in range(11))  # flat segment stays flat, no overshoot
    assert f(-1) == 1.0 and f(9) == 5.0


def test_flat_spot_curve_gives_flat_forwards():
    years = [0.25, 0.5, 1, 2, 3, 5]
    nodes = ip.zero_nodes_spot(years, [3.0] * len(years))
    fwd = ip.forwards(ip.discount(nodes))
    simple = (math.exp(0.03 * 0.25) - 1) / 0.25 * 100
    assert all(abs(v - simple) < 0.01 for v in fwd)


def test_flat_par_curve_bootstraps_to_flat_zero_curve():
    years = [1 / 12, 0.25, 0.5, 1, 2, 3, 5, 7, 10]
    nodes = ip.zero_nodes_par(years, [4.0] * len(years))
    semi = 2 * math.log(1.02)  # 4% semi-annual = 3.96% continuous
    assert all(abs(z - semi) < 1e-9 for t, z in nodes if t >= 0.5)


def test_upward_spot_curve_prices_higher_forwards():
    years = [0.25, 0.5, 1, 2, 3]
    fwd = ip.forwards(ip.discount(ip.zero_nodes_spot(years, [2.0, 2.2, 2.5, 3.0, 3.2])))
    assert fwd[0] < fwd[4] and fwd[4] > 2.5


def test_build_skips_missing_curves_and_thins_history():
    years = [0.25, 0.5, 1, 2, 3, 5]
    dates = [f"2026-{m:02d}-{d:02d}" for m in range(1, 13) for d in (5, 6, 7)]
    curve = {"name": "Test", "basis": "spot", "source": "test", "tenors": [], "years": years,
             "dates": dates, "values": [[2.0, 2.1, 2.2, 2.4, 2.5, 2.7]] * len(dates)}
    out = ip.build({"ea_aaa": curve})
    assert list(out["curves"]) == ["ea_aaa"]
    c = out["curves"]["ea_aaa"]
    assert c["bank"] == "ecb" and len(c["values"][0]) == len(ip.STARTS)
    d, _ = ip.thin(dates, [[0]] * len(dates), daily_days=30)
    assert d[-1] == dates[-1] and len(d) < len(dates)
