"""Helpers shared by the collectors: paths, HTTP, and reading, merging and writing curve files.

Every curve lives in docs/data/curves/<id>.json with one layout, whatever the source:

    {"id", "name", "source", "source_url", "license", "basis",
     "tenors": ["3M", "1Y", ...], "years": [0.25, 1.0, ...],
     "dates": ["2015-01-02", ...], "values": [[y_3m, y_1y, ...], ...], "updated_at"}

Yields are in percent; a missing point is null. Dates are sorted and unique.
A CSV copy (<id>.csv) is written next to it for readers who want the raw table.
"""
import csv
import json
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
CURVES = DATA / "curves"
DECOMP = DATA / "decomposition"  # real yields, breakevens and term premia (module 3)
UA = {"User-Agent": "sovereign-rates-collector (github.com/julesvntr/sovereign-rates)"}
CONNECT_TIMEOUT = 20  # seconds: a server that answers at all accepts the connection well before
PAUSES = (15, 45)  # seconds before the second and the third attempt
START = "2008-01-01"  # first date kept for every daily curve: covers the 2008 crisis and the euro area crisis


def check_reachable(url):
    """Raise quickly if the server does not accept a connection: urllib has one timeout for connecting and reading."""
    parts = urlsplit(url)
    socket.create_connection((parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)), timeout=CONNECT_TIMEOUT).close()


def http_get(url, timeout=60, headers=None, retries=3):
    """GET url with the collector's User-Agent and return the body as bytes, retrying transient errors.

    A refusal (401, 403) is not transient: it is raised at once.
    """
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    for attempt in range(retries):
        try:
            check_reachable(url)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            refused = isinstance(e, urllib.error.HTTPError) and e.code in (401, 403)
            if refused or attempt == retries - 1:
                raise
            print(f"[http] {urlsplit(url).hostname}: {e}, new attempt", file=sys.stderr)
            time.sleep(PAUSES[min(attempt, len(PAUSES) - 1)])
    raise RuntimeError("unreachable")


def tenor_years(tenor):
    """'3M' -> 0.25, '10Y' -> 10.0."""
    n, unit = float(tenor[:-1]), tenor[-1].upper()
    if unit == "M":
        return round(n / 12, 4)
    if unit == "Y":
        return n
    raise ValueError(f"unknown tenor unit: {tenor}")


def needs_backfill(existing, slack_days=10):
    """True when a curve file is missing or starts later than START (plus a few days of holidays)."""
    if not existing or not existing.get("dates"):
        return True
    return existing["dates"][0] > (date.fromisoformat(START) + timedelta(days=slack_days)).isoformat()


def load_curve(curve_id, folder=None):
    """Read docs/data/curves/<id>.json (or <folder>/<id>.json), None if absent."""
    path = (folder or CURVES) / f"{curve_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def merge_rows(old, new):
    """Merge two {date: [values]} maps; a new non-null value wins over an old one, an old value survives a new null."""
    out = dict(old)
    for d, vals in new.items():
        prev = out.get(d)
        if prev is None:
            out[d] = list(vals)
        else:
            out[d] = [n if n is not None else p for n, p in zip(vals, prev)]
    return out


def rows_of(curve):
    """Curve dict -> {date: [values]}."""
    if not curve:
        return {}
    return dict(zip(curve["dates"], curve["values"]))


def build_curve(meta, tenors, rows, decimals=3, start=START):
    """Assemble a curve dict from metadata, tenor labels and {date: [values]}; drops rows with no value at all."""
    dates = sorted(d for d, v in rows.items() if d >= start and any(x is not None for x in v))
    values = [[None if x is None else round(x, decimals) for x in rows[d]] for d in dates]
    return {**meta, "tenors": list(tenors), "years": [tenor_years(t) for t in tenors],
            "dates": dates, "values": values, "updated_at": datetime.now(UTC).isoformat(timespec="seconds")}


def write_curve(curve, folder=None):
    """Write <id>.json and <id>.csv to docs/data/curves (or folder)."""
    folder = folder or CURVES
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{curve['id']}.json").write_text(json.dumps(curve, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with (folder / f"{curve['id']}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", *curve["tenors"]])
        for d, vals in zip(curve["dates"], curve["values"]):
            w.writerow([d, *("" if v is None else v for v in vals)])


def parse_float(text):
    text = (text or "").strip()
    if text in ("", ".", "-", "_", "NaN", "N/A", "NA"):
        return None
    try:
        return float(text)
    except ValueError:
        return None
