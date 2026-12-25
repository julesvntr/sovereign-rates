import og_image


def test_as_of_single_date():
    assert og_image.as_of(["2026-12-24", "2026-12-24"]) == "As of 2026-12-24"


def test_as_of_states_the_range_when_curves_close_on_different_days():
    assert og_image.as_of(["2026-12-24", "2026-12-23", "2026-12-17"]) == "Closes 2026-12-17 to 2026-12-24"
