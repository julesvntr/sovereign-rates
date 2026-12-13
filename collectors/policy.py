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
from datetime import UTC, datetime

from common import DATA, START

POLICY = DATA / "policy"


def to_steps(daily, decimals=3):
    """{date: value} or [(date, value)] -> [[date, value], ...] keeping the first day and every change; nulls skipped."""
    items = sorted(daily.items() if isinstance(daily, dict) else daily)
    out = []
    for d, v in items:
        if v is None or d < START:
            continue
        v = round(v, decimals)
        if not out or abs(out[-1][1] - v) > 1e-9:
            out.append([d, v])
    return out


def last_obs(daily):
    """Latest date with a value, or None."""
    items = daily.items() if isinstance(daily, dict) else daily
    dates = [d for d, v in items if v is not None]
    return max(dates) if dates else None


def level_on(steps, iso):
    """Level in force on a date, from change points; None before the first point."""
    out = None
    for d, v in steps:
        if d > iso:
            break
        out = v
    return out


def series_entry(label, daily, decimals=3):
    return {"label": label, "steps": to_steps(daily, decimals), "last_obs": last_obs(daily)}


def write_policy(doc, name=None):
    POLICY.mkdir(parents=True, exist_ok=True)
    doc = {**doc, "updated_at": datetime.now(UTC).isoformat(timespec="seconds")}
    path = POLICY / f"{name or doc['id']}.json"
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def load_policy(name):
    path = POLICY / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
