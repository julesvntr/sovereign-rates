import pytest

import fed_gsw_tips

HEAD = "Date,BETA0,BKEVEN05,BKEVEN10,BKEVEN20,BKEVEN5F05,TIPSY10"
SAMPLE = "\n".join(['"Note: staff research product"', "Series,Compounding Convention,Mnemonic(s)", "", HEAD,
                    "2007-12-31,1,2.3,2.4,2.5,2.5,1.8", "2026-12-04,1,2.0656,2.0558,2.1,2.046,1.9", "2026-12-05,1,NA,NA,NA,NA,NA", ""])


def test_parse_splits_breakevens_and_forward():
    out = fed_gsw_tips.parse_csv(SAMPLE)
    assert out["us_gsw_breakeven"]["2026-12-04"] == [2.0656, 2.0558, 2.1]
    assert out["us_gsw_be5f5"]["2026-12-04"] == [2.046]
    assert "2026-12-05" not in out["us_gsw_breakeven"]


def test_collect_drops_dates_before_start():
    curves = fed_gsw_tips.collect(fed_gsw_tips.parse_csv(SAMPLE), {})
    assert curves["us_gsw_breakeven"]["dates"] == ["2026-12-04"]
    assert curves["us_gsw_be5f5"]["tenors"] == ["10Y"]


def test_parse_without_header_fails():
    with pytest.raises(ValueError):
        fed_gsw_tips.parse_csv("nothing")
