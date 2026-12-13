import pytest

import nyfed_acm

HEADER = (["DATE"] + [f"ACMY{n:02d}" for n in range(1, 11)] + [f"ACMTP{n:02d}" for n in range(1, 11)]
          + [f"ACMRNY{n:02d}" for n in range(1, 11)])


def row(d, base):
    tp = [round(0.1 * n, 3) for n in range(1, 11)]
    rny = [base] * 10
    return [d] + [round(a + b, 3) for a, b in zip(tp, rny)] + tp + rny


def test_parse_rows_reads_text_dates_and_checks_identity():
    rows = [["notes"], HEADER, row("31-Dec-1989", 7.0), row("02-Jan-1990", 7.5), row("10-Dec-2026", 3.6), []]
    out, worst = nyfed_acm.parse_rows(rows)
    assert sorted(out["us_acm_tp"]) == ["1990-01-02", "2026-12-10"]  # 1989 dropped
    assert out["us_acm_tp"]["2026-12-10"][-1] == 1.0
    assert out["us_acm_rny"]["2026-12-10"][0] == 3.6
    assert worst < 1e-9


def test_parse_rows_without_header_fails():
    with pytest.raises(ValueError):
        nyfed_acm.parse_rows([["x"], ["y"]])


def test_collect_starts_in_1990():
    out, _ = nyfed_acm.parse_rows([HEADER, row("02-Jan-1990", 7.5)])
    curves = nyfed_acm.collect(out, {})
    assert curves["us_acm_tp"]["dates"] == ["1990-01-02"]
    assert curves["us_acm_tp"]["years"][-1] == 10.0
