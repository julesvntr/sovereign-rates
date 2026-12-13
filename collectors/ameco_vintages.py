"""Real-time fiscal forecasts from the European Commission's AMECO database, one entry per forecast vintage.

The AMECO archive keeps the full database as it stood at each Commission forecast (spring and autumn since
2011). Each vintage is a ZIP of semicolon-separated text files (AMECO1.TXT to AMECO18.TXT) with one row per
series: CODE;COUNTRY;SUB-CHAPTER;TITLE;UNIT;1960;...;<last year>. Codes look like ITA.1.0.319.0.UDGG
(country, then unit codes, 319 = percentage of GDP, then the variable).

Variables kept (codes checked in the spring 2011 and spring 2026 files):
  UDGG    general government consolidated gross debt, % of GDP
  UBLGIE  net lending (+) / net borrowing (-) excluding interest, general government, EDP definition, % of GDP
  UBLGE   net lending (+) / net borrowing (-), general government, EDP definition, % of GDP

Only spring and autumn vintages are kept (winter interim forecasts do not cover public finances). The archive
page and the current-release page are read to find the files; vintages already stored are not downloaded again.

Source: European Commission, DG ECFIN, AMECO. Reuse: Commission reuse policy, CC BY 4.0.
Writes docs/data/spread_model/inputs/ameco_vintages.json.
"""
import io
import json
import re
import sys
import time
import zipfile
from datetime import UTC, datetime
from html import unescape

from common import DATA, http_get, parse_float

BASE = "https://economy-finance.ec.europa.eu"
ARCHIVE_URL = BASE + "/economic-research-and-databases/economic-databases/ameco-database/ameco-archive_en"
HOME_URL = BASE + "/economic-research-and-databases/economic-databases/ameco-database_en"
CURRENT_URL = BASE + "/economic-research-and-databases/economic-databases/ameco-database/download-annual-data-set-macro-economic-database-ameco_en"
OUT = DATA / "spread_model" / "inputs" / "ameco_vintages.json"
COUNTRIES = ["ITA", "DEU", "FRA", "ESP"]
CODES = ["UDGG", "UBLGIE", "UBLGE"]
FIRST_YEAR = 1995
SEASON_MONTH = {"Spring": 5, "Autumn": 11}  # release month of each forecast round
FILE_RE = re.compile(r'ecl-file__title[^>]*>(?P<title>[^<]+)<.*?href="(?P<href>/document/download/[^"]+)"', re.S)


def vintage_key(season, year):
    return f"{year}-{'S' if season == 'Spring' else 'A'}"


def parse_title(title):
    """'AMECO – Spring 2026' or 'Autumn 2023' -> ('Spring', 2026); None for winter or unknown titles."""
    m = re.search(r"\b(Spring|Autumn)\s+(\d{4})\b", unescape(title))
    return (m.group(1), int(m.group(2))) if m else None


def archive_links(html):
    """Archive page -> {vintage key: (season, year, absolute URL)} for spring and autumn ZIP files."""
    out = {}
    for m in FILE_RE.finditer(html):
        parsed = parse_title(m.group("title"))
        href = unescape(m.group("href"))
        if parsed and ".zip" in href.lower():
            out[vintage_key(*parsed)] = (*parsed, BASE + href)
    return out


def current_vintage(home_html):
    """The AMECO home page says 'Next update: May 2027 (Expected) – Spring 2027 Economic Forecast': the current
    release is the forecast round before the announced one."""
    m = re.search(r"Next update:.*?\b(Spring|Autumn)\s+(\d{4})", unescape(home_html), re.S)
    if not m:
        return None
    season, year = m.group(1), int(m.group(2))
    return ("Autumn", year - 1) if season == "Spring" else ("Spring", year)


def current_link(html):
    """Current-release download page -> URL of 'AMECO - All zipped TXT files'."""
    for m in FILE_RE.finditer(html):
        if "TXT" in m.group("title").upper():
            return BASE + unescape(m.group("href"))
    return None


def parse_zip(raw, depth=0):
    """AMECO ZIP bytes -> {country: {code: {year: value}}} for the kept countries and codes. Some vintages (autumn
    2020 and 2021) wrap one ZIP per chapter inside the archive: nested ZIPs are opened too."""
    wanted = {f"{c}.1.0.319.0.{v}": (c, v) for c in COUNTRIES for v in CODES}
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in z.namelist():
            if name.upper().endswith(".ZIP") and depth < 2:
                for c, series in parse_zip(z.read(name), depth + 1).items():
                    out.setdefault(c, {}).update(series)
                continue
            if not name.upper().endswith(".TXT"):
                continue
            text = z.read(name).decode("latin-1")
            header = None
            for line in text.splitlines():
                cells = [c.strip() for c in line.split(";")]
                if header is None:
                    header = cells
                    continue
                key = wanted.get(cells[0])
                if not key:
                    continue
                series = {}
                for label, cell in zip(header[5:], cells[5:]):
                    if label.isdigit() and int(label) >= FIRST_YEAR:
                        v = parse_float(cell)
                        if v is not None:
                            series[label] = round(v, 4)
                out.setdefault(key[0], {})[key[1]] = series
    return out


def download(url, pause=15, waits=(60, 180, 420)):
    """The Commission site answers 429 to bursts: space the downloads and back off before giving up."""
    for wait in (*waits, None):
        time.sleep(pause)
        try:
            return http_get(url, timeout=300, retries=1)
        except Exception as e:
            if wait is None:
                raise
            print(f"[ameco] {e}, retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def entry(season, year, url, values):
    month = SEASON_MONTH[season]
    use_y, use_m = (year, month + 1) if month < 12 else (year + 1, 1)
    return {"key": vintage_key(season, year), "season": season, "year": year, "release_month": f"{year}-{month:02d}",
            "use_from": f"{use_y}-{use_m:02d}", "url": url, "values": values}


def complete(values):
    return all(values.get(c, {}).get(v) for c in COUNTRIES for v in CODES)


def main():
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"vintages": []}
    stored = {v["key"]: v for v in old.get("vintages", [])}
    targets = archive_links(http_get(ARCHIVE_URL, timeout=120).decode("utf-8", "replace"))
    try:
        cur = current_vintage(http_get(HOME_URL, timeout=120).decode("utf-8", "replace"))
        if cur and vintage_key(*cur) not in targets:
            link = current_link(http_get(CURRENT_URL, timeout=120).decode("utf-8", "replace"))
            if link:
                targets[vintage_key(*cur)] = (*cur, link)
    except Exception as e:  # the archive alone is enough to run the model
        print(f"[ameco] current release skipped: {e}", file=sys.stderr)
    fetched = 0
    for key, (season, year, url) in sorted(targets.items()):
        if key in stored and complete(stored[key]["values"]):
            continue
        try:
            values = parse_zip(download(url))
        except Exception as e:
            print(f"[ameco] {key}: {e}", file=sys.stderr)
            continue
        if not complete(values):
            print(f"[ameco] {key}: missing series, kept out", file=sys.stderr)
            continue
        stored[key] = entry(season, year, url, values)
        fetched += 1
        print(f"[ameco] {key}: stored")
    if not stored:
        print("[ameco] no vintage stored", file=sys.stderr)
        sys.exit(1)
    out = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "source": "European Commission, DG ECFIN, AMECO database, archived forecast vintages",
           "source_url": ARCHIVE_URL, "license": "CC BY 4.0 (Commission reuse policy), Source: European Commission, AMECO",
           "codes": {"UDGG": "General government consolidated gross debt, % of GDP",
                     "UBLGIE": "Net lending/borrowing excluding interest, general government, EDP, % of GDP",
                     "UBLGE": "Net lending/borrowing, general government, EDP, % of GDP"},
           "vintages": sorted(stored.values(), key=lambda v: v["use_from"])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"[ameco] {len(stored)} vintages ({fetched} new), {out['vintages'][0]['key']} to {out['vintages'][-1]['key']}")


if __name__ == "__main__":
    main()
