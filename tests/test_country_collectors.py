import io
import zipfile

import banca_italia
import banco_espana
import bank_of_england
import bundesbank
import ecb_irs
import eurostat_gdp
import mof_japan

BBK = '''"",BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R01XX.R.A.A._Z._Z.A,BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R01XX.R.A.A._Z._Z.A_FLAGS,BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A,BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A_FLAGS
"",Term structure / residual maturity of 1.0 years / daily data,,Term structure / residual maturity of 10.0 years / daily data,
Decimals,2,,2,
last update,2026-12-11 12:48:47,,2026-12-11 12:48:48,
2026-12-05,.,No value available,.,No value available
2026-12-10,3.01,,3.24,
2026-12-11,2.99,,3.20,
'''


def test_bundesbank_parse_maps_maturities_and_drops_weekends():
    rows = bundesbank.parse_csv(BBK)
    assert sorted(rows) == ["2026-12-10", "2026-12-11"]
    r = rows["2026-12-11"]
    assert r[bundesbank.TENORS.index("1Y")] == 2.99 and r[bundesbank.TENORS.index("10Y")] == 3.20
    assert r[bundesbank.TENORS.index("30Y")] is None
    assert bundesbank.code("5Y") == "R05XX"


BDE = '''"CóDIGO DE LA SERIE",D_X,D_DTES00B7,D_DTES00U7,D_G0B1F0ZN,D_G0B1F0ZO,D_G0B1F0ZP,D_G0B1F0ZQ
"NúMERO SECUENCIAL",1,2,3,4,5,6,7
"ALIAS DE LA SERIE","%A","%TI_1_3.1","%TI_1_3.4, %IT_NA_APP.106",%B,%C,"%IT_NA_APP.111, %TI_1_3.11",%D
"DESCRIPCIóN DE LA SERIE",x,x,x,x,x,x,x
02 ENE 1979,10.63,_,_,_,_,_,_
09 DIC 2026,1,2.68,2.95,3.10,3.31,3.72,3.92
10 DIC 2026,1,_,_,_,_,_,_
'''


def test_banco_espana_parse_uses_series_codes_and_spanish_dates():
    rows = banco_espana.parse_csv(BDE)
    assert list(rows) == ["2026-12-09"]
    assert rows["2026-12-09"] == [2.68, 2.95, 3.10, 3.31, 3.72, 3.92]
    assert banco_espana.parse_date("02 AGO 2024") == "2024-08-02" and banco_espana.parse_date("x") is None


def test_banco_espana_fails_loudly_when_a_series_disappears():
    try:
        banco_espana.parse_csv(BDE.replace("D_G0B1F0ZP", "D_OTHER"))
    except ValueError as e:
        assert "10Y" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_bank_of_england_parse():
    text = "DATE,IUDSNPY,IUDMNPY,IUDLNPY\n08 Dec 2026,4.7801,5.0882,5.4156\n09 Dec 2026,4.7736,,5.4264\n"
    rows = bank_of_england.parse_csv(text)
    assert rows["2026-12-08"] == [4.7801, 5.0882, 5.4156]
    assert rows["2026-12-09"][1] is None
    assert bank_of_england.start_for(None) == "01/Jan/2008"


def test_mof_parse_keeps_negative_yields_and_skips_dashes():
    text = ("Interest Rate,,,,,,,,,,,,,,,(Unit : %)\nDate,1Y,2Y,3Y,4Y,5Y,6Y,7Y,8Y,9Y,10Y,15Y,20Y,25Y,30Y,40Y\n"
            "2015/1/5,-0.017,-0.027,-0.019,-0.005,0.022,0.029,0.093,0.173,0.246,0.326,0.67,1.06,1.194,1.272,1.392\n"
            "1974/9/24,10.327,9.362,8.83,8.515,8.348,8.29,8.24,8.121,8.127,-,-,-,-,-,-\n,,,,\n")
    rows = mof_japan.parse_csv(text)
    assert rows["2015-01-05"][0] == -0.017 and rows["2015-01-05"][-1] == 1.392
    assert rows["1974-09-24"][mof_japan.TENORS.index("10Y")] is None


def zip_of(name, text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, text)
    return buf.getvalue()


def test_banca_italia_wide_format():
    text = ('"DATA_OSS";"MFN_BMK.D.001A.922.0.EUR.9";"MFN_BMK.D.020.922.0.EUR.203";"MFN_BMK.D.020.922.0.EUR.205";'
            '"MFN_BMK.D.020.922.0.EUR.210";"MFN_BMK.D.020.922.0.EUR.230"\n'
            '"2026/10/31";"";"";"";"";""\n"2026/10/30";"";"3.68465";"4.0186";"4.64316";"5.07215"\n')
    members = banca_italia.read_zip(zip_of("x-TIMESERIES-MULTICUBE.csv", text))
    rows = banca_italia.parse_wide(members[0][1])
    assert rows == {"2026-10-30": [3.68465, 4.0186, 4.64316, 5.07215]}


def test_banca_italia_fails_loudly_on_missing_series():
    try:
        banca_italia.parse_wide('"DATA_OSS";"OTHER"\n"2026/10/30";"1"\n')
    except ValueError as e:
        assert "3Y" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_ecb_irs_build():
    text = ("KEY,FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\n"
            "IRS.M.DE.L.L40.CI.0000.EUR.N.Z,M,DE,2011-11,1.87\nIRS.M.IT.L.L40.CI.0000.EUR.N.Z,M,IT,2011-11,7.06\n"
            "IRS.M.DE.L.L40.CI.0000.EUR.N.Z,M,DE,2011-12,1.93\n")
    out = ecb_irs.build(ecb_irs.parse_csv(text))
    assert out["months"] == ["2011-11", "2011-12"]
    assert out["values"]["IT"] == [7.06, None] and out["countries"] == ["DE", "IT"]


def test_eurostat_jsonstat():
    doc = {"id": ["freq", "unit", "na_item", "geo", "time"], "size": [1, 1, 1, 2, 2],
           "dimension": {"freq": {"category": {"index": {"A": 0}}}, "unit": {"category": {"index": {"CP_MEUR": 0}}},
                         "na_item": {"category": {"index": {"B1GQ": 0}}}, "geo": {"category": {"index": {"FR": 0, "IT": 1}}},
                         "time": {"category": {"index": {"2024": 0, "2025": 1}}}},
           "value": {"0": 2900000.0, "1": 2950000.0, "3": 2200000.0}}
    assert eurostat_gdp.parse_jsonstat(doc) == {"FR": {"2024": 2900000.0, "2025": 2950000.0}, "IT": {"2025": 2200000.0}}
