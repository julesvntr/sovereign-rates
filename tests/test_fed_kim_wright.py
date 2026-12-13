import pytest

import fed_kim_wright

COLS = ([f"THREEFF{n:02d}00.B" for n in range(1, 11)] + [f"THREEFFTP{n:02d}00.B" for n in range(1, 11)]
        + [f"THREEFY{n:02d}00.B" for n in range(1, 11)] + [f"THREEFYTP{n:02d}00.B" for n in range(1, 11)])


def line(d, tp10):
    return d + "," + ",".join(["4.0"] * 30 + ["0.1"] * 9 + [str(tp10)])


SAMPLE = "\n".join(['"Data on the nominal term structure model"', "Mnemonics,,", "", "Date," + ",".join(COLS),
                    line("1989-12-29", 1.5), line("2026-12-04", 0.62), "2026-12-05," + "," * 39, ""])


def test_parse_keeps_term_premium_columns_from_1990():
    rows = fed_kim_wright.parse_csv(SAMPLE)
    assert list(rows) == ["2026-12-04", "2026-12-05"]
    assert rows["2026-12-04"][-1] == 0.62 and rows["2026-12-04"][0] == 0.1
    assert rows["2026-12-05"] == [None] * 10


def test_parse_without_header_fails():
    with pytest.raises(ValueError):
        fed_kim_wright.parse_csv("nothing here\n")
