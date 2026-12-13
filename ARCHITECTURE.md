# Architecture

## Data flow
```
home.treasury.gov  --us_treasury.py-->  docs/data/curves/us.json (+ .csv)
data-api.ecb.europa.eu --ecb_curves.py--> docs/data/curves/ea_aaa.json, ea_all.json (+ .csv)
                                   \
                                    summary.py --> docs/data/summary.json --> og_image.py --> docs/og.png
docs/index.html + assets/curves.js read docs/data/ in the browser
```

## Curve file format
Every curve, whatever its source, is stored the same way (`collectors/common.py`):

| Field | Meaning |
|---|---|
| `id`, `name`, `issuer` | Identifier and labels |
| `source`, `source_url`, `license`, `basis` | Provenance and the yield convention |
| `tenors`, `years` | Maturity labels and their length in years |
| `dates` | Sorted, unique ISO dates from 2015-01-01 |
| `values` | One row per date, one value per tenor, percent, `null` if not published |
| `updated_at` | Time of the last write (UTC) |

A new value replaces an old one; a missing new value never erases an old one (`merge_rows`).

## Collectors
- `us_treasury.py`: one CSV per year. Full backfill from 2015 on the first run, then the current and previous year only. The 1.5-month column (from 2025) is skipped.
- `ecb_curves.py`: one request per curve with all tenors (`SR_3M+SR_6M+...`). Full backfill on the first run, then the last 10 days again to pick up revisions.
- Each collector exits with an error only if it produced nothing, and keeps its previous file when a source fails.

## Central banks (`docs/policy.html`)
```
markets.newyorkfed.org, ECB FM, BoE IADB --policy_rates.py--> docs/data/policy/fed.json, ecb.json, boe.json
stats.bis.org (WS_CBPOL) --bis_policy_rates.py--> docs/data/policy/world.json, boj.json
docs/data/curves/us.json, ea_aaa.json --implied_path.py--> docs/data/policy/forwards.json
docs/data/policy/meetings.json: meeting calendar, edited by hand from the central banks' pages
```
- Policy rates are stored as change points (`collectors/policy.py`): `[[effective date, level], ...]`, the first point being the level on the first observed day.
- `policy_rates.py` refetches the full history at each run (a few kilobytes per bank). FRED is never used: its terms forbid storing its content.
- `bis_policy_rates.py` tries the BIS SDMX API v2, then v1, then the flat bulk file. Japan comes from the BIS series because the Bank of Japan sets its target in statements, not as a data series.
- `implied_path.py` turns each curve into discount factors (bootstrap for the US par curve, direct for ECB spot rates), interpolates zero rates with a monotone cubic and computes 3-month forwards starting every quarter up to two years. History is daily over the last 400 days and weekly before. UK and Japanese curves start at 5 and 1 years, too far out for a policy path, so they are not used.

## Workflows
| File | Trigger | Role |
|---|---|---|
| `tests.yml` | push, pull request | ruff and pytest with coverage |
| `daily.yml` | weekdays 23:45 UTC, manual | collect, summarise, draw the card, commit `docs/data` and `docs/og.png` |
| `pages.yml` | push to `docs/`, end of `daily.yml`, manual | deploy `docs/` to GitHub Pages |

Data commits are made by `sovereign-rates-bot` with the workflow token, which does not trigger push events: `pages.yml` therefore also listens to the end of the collection run.

## Conventions
- Python 3.12, standard library for collection, Pillow for the social card only.
- Small, independent collectors sharing `common.py`; a new country is one new collector writing the same format.
- The site has no build step and no external library: plain HTML, CSS and SVG drawn by `docs/assets/curves.js`.
