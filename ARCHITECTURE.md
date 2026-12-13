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
- `bis_policy_rates.py` tries the BIS SDMX API v1, then v2, then the flat bulk file. Japan comes from the BIS series because the Bank of Japan sets its target in statements, not as a data series.
- `implied_path.py` turns each curve into discount factors (bootstrap for the US par curve, direct for ECB spot rates), interpolates zero rates with a monotone cubic and computes 3-month forwards starting every quarter up to two years. History is daily over the last 400 days and weekly before. UK and Japanese curves start at 5 and 1 years, too far out for a policy path, so they are not used.

## Decomposition (`docs/decomposition.html`)
```
home.treasury.gov (real curve) --us_real.py--> docs/data/decomposition/us_real.json
BoE IADB (9 zero-coupon series) --boe_inflation.py--> uk_nominal_zc.json, uk_real_zc.json, uk_implied_inflation.json
newyorkfed.org ACMTermPremium.xls --nyfed_acm.py--> us_acm_tp.json, us_acm_rny.json (from 1990)
federalreserve.gov feds200533.csv --fed_kim_wright.py--> us_kw_tp.json (from 1990)
curves/us.json + us_real.json --decomposition.py--> us_breakeven.json, decomposition/summary.json
```
- Same file format as the curves, written with `write_curve(curve, DECOMP)`; term premia keep `start=1990-01-01`.
- Breakeven = nominal par minus real par, same day and maturity (both Treasury curves, same basis). 5y5y forwards = 2 x 10Y minus 5Y, computed in the browser and in the summary.
- `nyfed_acm.py` reads the xls with `xlrd` and checks fitted = risk-neutral + term premium on every row.
- No euro area real yields: no free source with republication rights (OATi, BTP€i, inflation-linked Bunds).

## Spread model (`docs/model.html`)
```
AMECO archive and current release --ameco_vintages.py--> docs/data/spread_model/inputs/ameco_vintages.json
ECB PSPP/PEPP CSV, Eurostat gov_10q_ggdebt, policyuncertainty.com EPU workbook, ECB CISS
                                  --spread_inputs.py--> inputs/ecb_purchases.json, gov_debt.json, epu.json, ciss.json
inputs + spreads/irs_monthly.json --spread_model.py (+ spread_econ.py)--> spread_model/results.json, panel_it.csv
```
- Rules fixed in `research/btp-bund/PREREGISTRATION.md`, committed before any estimation. Changing them means a new commit and reporting every version.
- `ameco_vintages.py` keeps one entry per spring and autumn vintage (debt `UDGG`, primary balance `UBLGIE`, overall balance `UBLGE`, IT, DE, FR, ES) and downloads only the vintages it does not have yet.
- `spread_model.py` builds the monthly panel with real-time timing (vintage from the month after release, EPU and purchases at t-1, debt with a 5-month lag), estimates dynamic OLS, runs the recursive backtest for both splits and every allowed variant, and writes everything the page shows. A test checks that data after t never changes the forecast made at t.
- `spread-model.yml` runs weekly (Monday 05:30 UTC) and on demand; the input `inputs_only` refreshes the data without running the model.

## Workflows
| File | Trigger | Role |
|---|---|---|
| `tests.yml` | push, pull request | ruff and pytest with coverage |
| `daily.yml` | weekdays 23:45 UTC, manual | collect, summarise, draw the card, commit `docs/data` and `docs/og.png` |
| `spread-model.yml` | Mondays 05:30 UTC, manual | refresh the spread model inputs, estimate, backtest, commit `docs/data/spread_model` |
| `pages.yml` | push to `docs/`, end of `daily.yml` or `spread-model.yml`, manual | deploy `docs/` to GitHub Pages |

Data commits are made by `sovereign-rates-bot` with the workflow token, which does not trigger push events: `pages.yml` therefore also listens to the end of the collection run.

## Conventions
- Python 3.12, standard library for collection except `xlrd` for the ACM workbook, Pillow for the social card only.
- Small, independent collectors sharing `common.py`; a new country is one new collector writing the same format.
- The site has no build step and no external library: plain HTML, CSS and SVG drawn by `docs/assets/curves.js`.
