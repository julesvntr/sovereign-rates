"""Helpers shared by the policy-rate collectors: daily series to change points, and the policy file layout.

A policy rate moves a few times a year, so it is stored as change points rather than one value per day:

    "steps": [["2015-01-01", 0.05], ["2016-03-16", 0.0], ...]

The first point is the level in force on the first observed day (from common.START, January 2008); every following point is the
first day a new level applies (the effective date, which can be a few days after the announcement).
Each central bank has its own file docs/data/policy/<id>.json:

    {"id", "name", "bank", "country", "source", "source_url", "license", "attribution",
     "series": {"<name>": {"label", "steps", "last_obs"}}, "updated_at"}
"""
import json
from datetime import UTC, date, datetime, timedelta

from common import DATA, START

POLICY = DATA / "policy"


def to_steps(daily, decimals=3, gap_days=None):
    """{date: value} or [(date, value)] -> [[date, value], ...] keeping the first day and every change; nulls skipped.

    With gap_days, a longer stretch without any value is kept as a hole: a [first missing day, null] step, then the
    next value. Without it the last level would be carried over years in which there was no policy rate.
    """
    items = sorted(daily.items() if isinstance(daily, dict) else daily)
    out, prev = [], None
    for d, v in items:
        if v is None or d < START:
            continue
        v = round(v, decimals)
        if gap_days and prev and (date.fromisoformat(d) - date.fromisoformat(prev)).days > gap_days:
            out.append([(date.fromisoformat(prev) + timedelta(days=1)).isoformat(), None])
        if not out or out[-1][1] is None or abs(out[-1][1] - v) > 1e-9:
            out.append([d, v])
        prev = d
    return out


def last_obs(daily):
    """Latest date with a value, or None."""
    items = daily.items() if isinstance(daily, dict) else daily
    dates = [d for d, v in items if v is not None]
    return max(dates) if dates else None


def level_on(steps, iso):
    """Level in force on a date, from change points; None before the first point and inside a hole."""
    out = None
    for d, v in steps:
        if d > iso:
            break
        out = v
    return out


def series_entry(label, daily, decimals=3, gap_days=None):
    return {"label": label, "steps": to_steps(daily, decimals, gap_days), "last_obs": last_obs(daily)}


def write_policy(doc, name=None):
    POLICY.mkdir(parents=True, exist_ok=True)
    doc = {**doc, "updated_at": datetime.now(UTC).isoformat(timespec="seconds")}
    path = POLICY / f"{name or doc['id']}.json"
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def load_policy(name):
    path = POLICY / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def compare_steps(ref, other, dates, timing_days=5):
    """Compare two step series on the given dates (differences above 1 bp).

    Returns {"days", "agree", "timing", "differ", "examples"}: a difference within timing_days of a change in
    either series counts as timing (effective date versus announcement date), the rest as a real difference.
    """
    changes = sorted({d for d, _ in ref[1:]} | {d for d, _ in other[1:]})
    near = lambda iso: any(abs((date.fromisoformat(iso) - date.fromisoformat(c)).days) <= timing_days for c in changes)
    out = {"days": 0, "agree": 0, "timing": 0, "differ": 0, "examples": []}
    for iso in dates:
        a, b = level_on(ref, iso), level_on(other, iso)
        if a is None or b is None:
            continue
        out["days"] += 1
        if abs(a - b) <= 0.011:
            out["agree"] += 1
        elif near(iso):
            out["timing"] += 1
        else:
            out["differ"] += 1
            if len(out["examples"]) < 5:
                out["examples"].append([iso, b, a])
    return out
