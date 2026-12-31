"""Last check of the daily run: decide which failures need attention.

A source can be unreachable for a night without any loss: its previous file stays in place, the site shows the
date of its last observation, and the next run fills the gap. This check reads the outcome of every step and
the time each file was last collected, then
- reports a failed source as a warning while its last successful collection is recent;
- fails the run once a file has not been collected for more than its limit in business days, even if the step
  itself reported a success (some collectors keep going when one of their files fails);
- fails the run at once for any other failed step (analysis, card).

Usage, from the workflow: STEPS='${{ toJSON(steps) }}' python collectors/freshness.py
"""
import json
import os
import sys
from datetime import UTC, datetime, timedelta

from common import DATA

LIMIT = 3  # business days without a successful collection
# The Banca d'Italia adds one month of data at a time, around the middle of the next month.
LIMITS = {"it": 10}
# Step id in daily.yml -> files it writes, under docs/data.
FILES = {
    "us": ["curves/us"], "ecb": ["curves/ea_aaa", "curves/ea_all"], "de": ["curves/de"], "es": ["curves/es"],
    "it": ["curves/it"], "uk": ["curves/uk"], "jp": ["curves/jp"], "irs": ["spreads/irs_monthly"], "gdp": ["macro/gdp"],
    "us_real": ["decomposition/us_real"],
    "boe_inflation": ["decomposition/uk_nominal_zc", "decomposition/uk_real_zc", "decomposition/uk_implied_inflation"],
    "gsw_tips": ["decomposition/us_gsw_breakeven", "decomposition/us_gsw_be5f5"],
    "acm": ["decomposition/us_acm_tp", "decomposition/us_acm_rny"], "kim_wright": ["decomposition/us_kw_tp"],
    "policy": ["policy/fed", "policy/ecb", "policy/boe"], "bis": ["policy/world", "policy/boj"],
}


def business_days(start, end):
    """Weekdays after start, up to and including end."""
    return sum((start + timedelta(days=i)).weekday() < 5 for i in range(1, (end - start).days + 1))


def collected_on(name, data=DATA):
    """Date of the last successful collection of a file, None if the file is missing or carries no time."""
    path = data / f"{name}.json"
    if not path.exists():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    stamp = doc.get("updated_at") or doc.get("generated_at")
    return datetime.fromisoformat(stamp).date() if stamp else None


def check(outcomes, today, collected=collected_on):
    """{step: outcome} -> (errors, warnings), two lists of sentences."""
    errors, warnings = [], []
    for step, names in FILES.items():
        limit, failed = LIMITS.get(step, LIMIT), outcomes.get(step) == "failure"
        for name in names:
            last = collected(name)
            if last is None:
                errors.append(f"{step}: {name} has never been collected")
                continue
            age = business_days(last, today)
            if age > limit:
                errors.append(f"{step}: {name} last collected on {last}, {age} business days ago (limit {limit})")
            elif failed:
                warnings.append(f"{step}: collection failed, {name} kept as collected on {last} ({age} of {limit} business days)")
    errors += [f"{step}: step failed" for step, outcome in outcomes.items() if outcome == "failure" and step not in FILES]
    return errors, warnings


def main():
    steps = json.loads(os.environ["STEPS"])
    errors, warnings = check({k: v.get("outcome") for k, v in steps.items()}, datetime.now(UTC).date())
    for level, lines in (("error", errors), ("warning", warnings)):
        for line in lines:
            print(f"::{level} title=Daily collection::{line}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and errors + warnings:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("".join(f"- {line}\n" for line in errors + warnings))
    if not errors + warnings:
        print("[freshness] every source collected")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
