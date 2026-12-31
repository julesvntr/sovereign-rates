import json
import re
from datetime import date

import common
import freshness

TODAY = date(2026, 12, 31)  # a Thursday


def run(outcomes, ages=None, default=TODAY):
    return freshness.check(outcomes, TODAY, collected=lambda name: (ages or {}).get(name, default))


def test_business_days_skip_the_weekend():
    assert freshness.business_days(date(2026, 12, 25), date(2026, 12, 28)) == 1
    assert freshness.business_days(TODAY, TODAY) == 0


def test_recent_failure_is_a_warning():
    errors, warnings = run({"it": "failure"}, {"curves/it": date(2026, 12, 29)})
    assert errors == []
    assert len(warnings) == 1 and "2026-12-29" in warnings[0]


def test_failure_beyond_the_limit_is_an_error():
    assert run({"de": "failure"}, {"curves/de": date(2026, 12, 28)})[0] == []
    assert run({"de": "failure"}, {"curves/de": date(2026, 12, 25)})[0]
    assert run({"it": "failure"}, {"curves/it": date(2026, 12, 17)})[0] == []
    assert run({"it": "failure"}, {"curves/it": date(2026, 12, 16)})[0]


def test_old_file_is_an_error_even_when_the_step_succeeded():
    errors, _ = run({"policy": "success"}, {"policy/boe": date(2026, 12, 21)})
    assert errors and "policy/boe" in errors[0]


def test_failed_analysis_and_missing_file_are_errors():
    assert run({"summary": "failure"})[0] == ["summary: step failed"]
    assert freshness.check({}, TODAY, collected=lambda name: None)[0]


def test_all_collected_is_silent():
    assert run({"it": "success", "summary": "success"}) == ([], [])


def test_collected_on_reads_both_stamps(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"updated_at": "2026-12-29T05:00:24+00:00"}))
    (tmp_path / "b.json").write_text(json.dumps({"generated_at": "2026-12-30T05:00:24+00:00"}))
    assert freshness.collected_on("a", tmp_path) == date(2026, 12, 29)
    assert freshness.collected_on("b", tmp_path) == date(2026, 12, 30)
    assert freshness.collected_on("c", tmp_path) is None


def test_every_collector_step_of_the_workflow_is_listed():
    text = (common.ROOT / ".github" / "workflows" / "daily.yml").read_text(encoding="utf-8")
    steps = re.findall(r"id: (\w+)\n\s+continue-on-error: true\n\s+run: python collectors/", text)
    assert set(steps) == set(freshness.FILES)
    assert all(freshness.collected_on(n) for names in freshness.FILES.values() for n in names)
