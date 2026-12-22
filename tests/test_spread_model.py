import io
import json
import zipfile

import numpy as np

import ameco_vintages as av
import spread_econ as ec
import spread_inputs as si
import spread_model as sm

# ------------------------------------------------------------------ synthetic inputs


def synthetic_inputs(seed=0, last="2026-11"):
    rng = np.random.default_rng(seed)
    months = sm.month_range("1999-01", last)
    vintages = []
    for year in range(2011, 2027):
        for season in ("Spring", "Autumn"):
            if year == 2026 and season == "Autumn":
                continue
            vals = {}
            for iso, base in [("ITA", 120.0), ("DEU", 70.0), ("FRA", 100.0), ("ESP", 90.0)]:
                yrs = {str(y): base + 0.5 * (y - 2000) + rng.normal(0, 1) for y in range(1995, year + 3)}
                vals[iso] = {"UDGG": yrs, "UBLGIE": {y: v / 100 - 1 for y, v in yrs.items()},
                             "UBLGE": {y: v / 100 - 3 for y, v in yrs.items()}}
            vintages.append(av.entry(season, year, "u", vals))
    t = np.arange(len(months))
    de = 3 + 0.002 * t + rng.normal(0, 0.1, len(t))
    spread = 1.5 + np.sin(t / 30) + rng.normal(0, 0.15, len(t))
    irs = {"months": months, "countries": ["DE", "FR", "IT", "ES"],
           "values": {"DE": list(de), "IT": list(de + spread), "FR": list(de + spread / 3), "ES": list(de + spread / 2)}}
    pur_m = sm.month_range("2015-03", last)
    purchases = {"pspp": {c: {m: 1000.0 for m in pur_m} for c in ("IT", "FR", "DE", "ES")},
                 "pepp": {c: {m: 500.0 for m in pur_m if m >= "2020-03"} for c in ("IT", "FR", "DE", "ES")}}
    quarters = [f"{y}-Q{q}" for y in range(2010, 2027) for q in range(1, 5)]
    debt = {c: {q: 2_000_000.0 + 1000 * i for i, q in enumerate(quarters)} for c in ("IT", "FR", "DE", "ES")}
    epu_m = sm.month_range("1997-01", last)
    epu = {c: {m: float(100 + 20 * np.sin(i / 10) + rng.normal(0, 5)) for i, m in enumerate(epu_m)} for c in ("IT", "FR", "DE", "ES")}
    ciss_m = sm.month_range("1998-01", last)
    ciss = {a: {m: float(0.2 + 0.1 * np.cos(i / 15) + rng.normal(0, 0.02)) for i, m in enumerate(ciss_m)} for a in ("U2", "US")}
    return {"irs": irs, "ameco": {"vintages": vintages}, "purchases": purchases, "debt": {"values": debt},
            "epu": {"values": epu}, "ciss": {"values": ciss}}


# ------------------------------------------------------------------ timing rules


def test_vintage_used_from_month_after_release_and_year_ahead():
    vint = synthetic_inputs()["ameco"]["vintages"]
    spring11 = vint[0]
    assert spring11["use_from"] == "2011-06" and vint[1]["use_from"] == "2011-12"
    # May 2011: still pseudo real-time, outcome 2010 from the earliest vintage
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2011-05") == spring11["values"]["ITA"]["UDGG"]["2010"]
    # June 2011: spring 2011 forecast for 2012
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2011-06") == spring11["values"]["ITA"]["UDGG"]["2012"]
    # December 2011: autumn 2011 forecast for 2012
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2011-12") == vint[1]["values"]["ITA"]["UDGG"]["2012"]
    # pseudo real-time: Y-2 in January to March, Y-1 from April
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2005-03") == spring11["values"]["ITA"]["UDGG"]["2003"]
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2005-04") == spring11["values"]["ITA"]["UDGG"]["2004"]
    # revised data: same target year, latest vintage
    assert sm.fiscal_value(vint, "ITA", "UDGG", "2011-06", "revised") == vint[-1]["values"]["ITA"]["UDGG"]["2012"]


def test_qe_share_uses_purchases_to_t_minus_1_and_lagged_debt():
    inp = synthetic_inputs()
    pur = inp["purchases"]; debt = inp["debt"]["values"]
    assert sm.qe_share(pur, debt, "IT", "2015-03") == 0.0
    assert sm.qe_share(pur, debt, "IT", "2015-04") == 100 * 1000.0 / debt["IT"]["2014-Q3"]
    # June 2016: debt of the quarter ending January 2016 at the latest -> 2015-Q4
    cum = 1000.0 * len(sm.month_range("2015-03", "2016-05"))
    assert abs(sm.qe_share(pur, debt, "IT", "2016-06") - 100 * cum / debt["IT"]["2015-Q4"]) < 1e-9


def test_panel_lags_epu_by_one_month_and_sets_dummies():
    inp = synthetic_inputs()
    p = sm.build_panel(inp)
    i = p["months"].index("2012-09")
    assert abs(p["EPU"][i] - np.log(inp["epu"]["values"]["IT"]["2012-08"])) < 1e-12
    assert p["OMT"][i] == 1 and p["SMP"][i] == 0 and p["SMP"][i - 1] == 1 and p["TPI"][i] == 0
    assert np.isnan(p["s"][0])  # 1998: before the first spread


# ------------------------------------------------------------------ real-time discipline


def test_forecast_at_t_ignores_every_value_after_t():
    inp = synthetic_inputs()
    p = sm.build_panel(inp)
    t = p["months"].index("2016-06")
    ref = sm.forecast_at(p, t, 3)
    q = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in p.items()}
    for k in ["s", *sm.CONT]:
        q[k][t + 1:] = q[k][t + 1:] * 3 + 50
    alt = sm.forecast_at(q, t, 3)
    assert ref["forecast"] == alt["forecast"] and ref["gap"] == alt["gap"] and ref["k"] == alt["k"]
    assert sm.ar1_forecast(p["s"], t, 3) == sm.ar1_forecast(q["s"], t, 3)


def test_backtest_runs_and_reports_every_horizon():
    inp = synthetic_inputs(last="2016-12")
    p = sm.build_panel(inp)
    bt = sm.backtest(p, "2014-12")
    assert set(bt["stats"]) == {"1", "3", "6"}
    assert bt["stats"]["1"]["n"] == len(bt["rows"]) - 1
    assert bt["strategy"]["always_long"]["all"]["time_in_market"] == 1.0
    v = sm.verdict({"B": bt})
    assert isinstance(v["predictive_value"], bool)


def test_full_run_writes_json_safe_output():
    inp = synthetic_inputs(last="2026-11")
    _, res = sm.run(inp)
    text = json.dumps(res)
    assert "NaN" not in text and res["full_sample"]["n"] > 300
    assert set(res["variants"]) == {"overall_balance", "us_ciss", "interaction", "rolling_120", "revised_fiscal"}
    assert res["france"]["coef_from"] == "2024-05"


# ------------------------------------------------------------------ econometrics


def test_ols_recovers_coefficients():
    rng = np.random.default_rng(1)
    x = rng.normal(size=500)
    y = 1 + 2 * x + rng.normal(0, 0.1, 500)
    fit = ec.ols(y, np.column_stack([np.ones(500), x]))
    assert abs(fit["beta"][1] - 2) < 0.05 and fit["se"][1] > 0 and fit["r2"] > 0.99


def test_bai_perron_finds_a_known_break():
    rng = np.random.default_rng(2)
    n = 200
    x = rng.normal(size=n)
    y = np.where(np.arange(n) < 120, 1 + x, 4 - x) + rng.normal(0, 0.2, n)
    bp = ec.bai_perron(y, np.column_stack([np.ones(n), x]), max_breaks=3)
    assert len(bp["breaks"]) == 1 and abs(bp["breaks"][0] - 119) <= 2


def test_forecast_stats_rewards_a_good_forecast():
    rng = np.random.default_rng(3)
    a = rng.normal(size=300)
    good = a + rng.normal(0, 0.3, 300)
    st = ec.forecast_stats(a, good, np.zeros(300), 1)
    assert st["oos_r2"] > 0.5 and st["cw_p"] < 0.01 and st["dm_stat"] < 0
    bad = ec.forecast_stats(a, rng.normal(size=300), np.zeros(300), 1)
    assert bad["oos_r2"] < 0


def test_strategy_charges_costs_on_turnover():
    rows = [{"month": f"2020-0{i + 1}", "s": 100.0, "y": 0.04, "gap": g, "k": 1.0} for i, g in enumerate([2, -2, 0, 0])]
    out = sm.strategy(rows, carry=sm.registered_carry)
    # flat spread: P&L = carry pos x 100/12 minus 2 bp per unit of turnover
    assert out["signal"]["pnl"] == [round(100 / 12 - 2, 3), round(-100 / 12 - 4, 3), -2.0]
    assert out["always_long"]["pnl"][0] == round(100 / 12 - 2, 3) and out["always_long"]["pnl"][1] == round(100 / 12, 3)


def test_carry_matches_a_full_repricing_of_both_bonds():
    # Long a par BTP, short a par Bund in equal DV01, one month with both yields unchanged: the profit per unit of
    # DV01 is the carry in bp of spread. A 120 bp spread earns about 1.3 bp a month, not 10.
    def one_month(y, n=10):
        t = np.arange(1, n + 1) - 1 / 12
        price = 100 * y * sum((1 + y) ** -t) + 100 * (1 + y) ** -t[-1]
        return 100 * (price - 100) / sm.par_duration(y)
    btp, bund = 0.044, 0.032
    exact = one_month(btp) - one_month(bund)
    model = sm.carry_bp({"s": 1e4 * (btp - bund), "y": btp})
    assert abs(model - exact) < 0.2
    assert sm.registered_carry({"s": 120.0}) > 7 * exact


def test_always_long_earns_carry_net_of_duration():
    rows = [{"month": f"{2015 + i // 12}-{i % 12 + 1:02d}", "s": 150.0, "y": 0.03, "gap": 0.0, "k": 1.0} for i in range(25)]
    year = sum(sm.strategy(rows)["always_long"]["pnl"][1:13])
    assert abs(year - 150 / sm.par_duration(0.03)) < 0.01 and year < 20


def test_verdict_needs_both_carry_conventions():
    good = {"signal": {"all": {"sharpe": 1.0}}, "always_long": {"all": {"sharpe": 0.3}}}
    bad = {"signal": {"all": {"sharpe": 0.2}}, "always_long": {"all": {"sharpe": 2.0}}}
    res = {"stats": {"3": {"oos_r2": 0.1, "cw_p": 0.01}}, "strategy": good, "strategy_registered": bad}
    assert not sm.verdict({"A": res})["predictive_value"]
    assert sm.verdict({"A": {**res, "strategy_registered": good}})["predictive_value"]


# ------------------------------------------------------------------ parsers


def test_ameco_parse_zip_and_titles():
    header = "CODE;COUNTRY;SUB-CHAPTER;TITLE;UNIT;1994;1995;2012;"
    lines = [header] + [f"{c}.1.0.319.0.{v};x;x;x;x;1;2;{3 + i};" for i, (c, v) in
                        enumerate((c, v) for c in av.COUNTRIES for v in av.CODES)]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("AMECO16.TXT", "\r\n".join(lines))
    vals = av.parse_zip(buf.getvalue())
    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as z:
        z.writestr("ameco16.zip", buf.getvalue())
    assert av.parse_zip(outer.getvalue()) == vals
    assert av.complete(vals) and vals["ITA"]["UDGG"] == {"1995": 2.0, "2012": 3.0} and "1994" not in vals["ITA"]["UDGG"]
    assert av.parse_title("AMECO &ndash; Spring 2026") == ("Spring", 2026)
    assert av.parse_title("Winter 2017") is None
    assert av.current_vintage("Next update: May 2027 (Expected) &ndash; Spring 2027 Economic Forecast") == ("Autumn", 2026)
    assert av.current_vintage("Next update: November 2027 - Autumn 2027") == ("Spring", 2027)
    html = ('<div class="ecl-file__title" id="x">AMECO - Autumn 2025</div><a href="/document/download/abc_en?filename=a.zip">'
            '<div class="ecl-file__title">Winter 2017</div><a href="/document/download/w_en?filename=w.zip">')
    links = av.archive_links(html)
    assert list(links) == ["2025-A"] and links["2025-A"][2].endswith("filename=a.zip")


def test_purchases_parser_reads_first_table_and_thousands():
    text = ('Breakdown,,,,\nMonthly net purchases,,,,\n,31/03/2015,30/04/2015,cumulative net purchases\n'
            'Germany,11070,"1,148","12,218"\nItaly,7609,7585,"15,194"\nthe Netherlands,1,2,3\nTotal,1,1,1\n,,,\n'
            'WAM,,,\n,31/03/2015,,\nItaly,9.06,,\n')
    out = si.parse_purchases(text)
    assert out["IT"] == {"2015-03": 7609.0, "2015-04": 7585.0} and out["DE"]["2015-04"] == 1148.0
    pepp = si.parse_purchases(',,,\nNet purchases,,,\n,Mar-20,Apr-20,Cumulative\nItaly,2118,14935,17053\n')
    assert pepp["IT"] == {"2020-03": 2118.0, "2020-04": 14935.0}


def test_ciss_monthly_mean_and_jsonstat():
    text = "REF_AREA,TIME_PERIOD,OBS_VALUE\nU2,2026-01-02,0.1\nU2,2026-01-05,0.3\nUS,2026-01-02,0.5\n"
    assert si.parse_ciss(text) == {"U2": {"2026-01": 0.2}, "US": {"2026-01": 0.5}}
    doc = {"id": ["freq", "geo", "time"], "size": [1, 2, 2], "value": {"0": 1.0, "1": 2.0, "3": 4.0},
           "dimension": {"freq": {"category": {"index": {"Q": 0}}}, "geo": {"category": {"index": {"DE": 0, "IT": 1}}},
                         "time": {"category": {"index": {"2026-Q1": 0, "2026-Q2": 1}}}}}
    assert si.parse_jsonstat_quarterly(doc) == {"DE": {"2026-Q1": 1.0, "2026-Q2": 2.0}, "IT": {"2026-Q2": 4.0}}


def test_epu_parser_reads_header_by_name():
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Year", "Month", "European_News_Index", "Germany_News_Index", "Italy_News_Index", "UK_News_Index",
               "France_News_Index", "Spain_News_Index"])
    ws.append(["1997", 1, 100, 90, 110, 80, 95, 105])
    ws.append(["Source: x"])
    buf = io.BytesIO(); wb.save(buf)
    out = si.parse_epu(buf.getvalue())
    assert out["IT"] == {"1997-01": 110.0} and out["FR"] == {"1997-01": 95.0}


def test_missing_vintages_detects_a_gap():
    vint = [{"key": k} for k in ["2011-S", "2011-A", "2012-A", "2013-S"]]
    assert sm.missing_vintages(vint) == ["2012-S"]
    assert sm.missing_vintages(vint[:2]) == []
    assert sm.missing_vintages([{"key": "2011-A"}, {"key": "2011-S"}, {"key": "2012-A"}]) == ["2012-S"]
