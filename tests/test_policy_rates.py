import policy
import policy_rates


def test_to_steps_keeps_first_day_and_changes_only():
    daily = {"2007-12-31": 1.0, "2015-01-02": 0.5, "2015-01-05": 0.5, "2015-01-06": None, "2015-03-01": 0.25, "2015-03-02": 0.25}
    assert policy.to_steps(daily) == [["2015-01-02", 0.5], ["2015-03-01", 0.25]]
    assert policy.last_obs(daily) == "2015-03-02"
    assert policy.level_on([["2015-01-02", 0.5], ["2015-03-01", 0.25]], "2015-02-15") == 0.5
    assert policy.level_on([["2015-01-02", 0.5]], "2014-06-01") is None


def test_nyfed_parse_and_build():
    payload = {"refRates": [
        {"effectiveDate": "2015-12-16", "type": "EFFR", "percentRate": 0.24, "targetRateFrom": 0.0, "targetRateTo": 0.25},
        {"effectiveDate": "2015-12-17", "type": "EFFR", "percentRate": 0.37, "targetRateFrom": 0.25, "targetRateTo": 0.5},
        {"effectiveDate": "2015-12-18", "type": "EFFR", "percentRate": 0.36, "targetRateFrom": 0.25, "targetRateTo": 0.5},
    ]}
    rows = policy_rates.parse_nyfed(payload)
    assert rows["2015-12-17"] == (0.37, 0.25, 0.5)
    doc = policy_rates.build_fed(rows)
    assert doc["series"]["upper"]["steps"] == [["2015-12-16", 0.25], ["2015-12-17", 0.5]]
    assert doc["series"]["effr"]["last_obs"] == "2015-12-18"
    assert "New York Fed" in doc["attribution"]
    single = policy_rates.build_fed({"2008-01-02": (4.11, 4.25, None)})
    assert single["series"]["upper"]["steps"] == [["2008-01-02", 4.25]]


def test_ecb_parse_and_build():
    head = "KEY,FREQ,REF_AREA,CURRENCY,PROVIDER_FM,INSTRUMENT_FM,PROVIDER_FM_ID,DATA_TYPE_FM,TIME_PERIOD,OBS_VALUE\n"
    rows = [
        "FM.D.U2.EUR.4F.KR.DFR.LEV,D,U2,EUR,4F,KR,DFR,LEV,2024-06-11,4.0",
        "FM.D.U2.EUR.4F.KR.DFR.LEV,D,U2,EUR,4F,KR,DFR,LEV,2024-06-12,3.75",
        "FM.D.U2.EUR.4F.KR.MRR_FR.LEV,D,U2,EUR,4F,KR,MRR_FR,LEV,2024-06-12,4.25",
        "FM.D.U2.EUR.4F.KR.OTHER.LEV,D,U2,EUR,4F,KR,OTHER,LEV,2024-06-12,9",
    ]
    by_code = policy_rates.parse_ecb(head + "\n".join(rows))
    assert set(by_code) == {"DFR", "MRR_FR"}
    doc = policy_rates.build_ecb(by_code)
    assert doc["series"]["dfr"]["steps"] == [["2024-06-11", 4.0], ["2024-06-12", 3.75]]
    assert "mro" in doc["series"] and "mlf" not in doc["series"]


def test_boe_parse():
    text = "DATE,IUDBEDR\n02 Jan 2015,0.5\n05 Jan 2015,0.5\n02 Aug 2018,0.75\nbad row\n"
    daily = policy_rates.parse_boe(text)
    assert daily == {"2015-01-02": 0.5, "2015-01-05": 0.5, "2018-08-02": 0.75}
    assert policy_rates.build_boe(daily)["series"]["bank_rate"]["steps"][-1] == ["2018-08-02", 0.75]


def test_boe_rejects_an_html_page():
    try:
        policy_rates.parse_boe("<html>blocked</html>")
    except ValueError:
        return
    raise AssertionError("an HTML answer must not be read as data")
