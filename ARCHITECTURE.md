# Architecture

## Data flow
```
Daily curves (docs/data/curves/<id>.json + .csv)
  home.treasury.gov              --us_treasury.py-->    us
  data-api.ecb.europa.eu (YC)    --ecb_curves.py-->     ea_aaa, ea_all
  api.statistiken.bundesbank.de  --bundesbank.py-->     de
  infostat.bancaditalia.it       --banca_italia.py-->   it
  bde.es (ead002.csv)            --banco_espana.py-->   es
  BoE IADB                       --bank_of_england.py-> uk
  mof.go.jp (jgbcme)             --mof_japan.py-->      jp

curves/*.json --summary.py--> summary.json --og_image.py--> docs/og.png
curves/de, it, es + spreads/irs_monthly.json --spreads.py--> spreads.json
spreads.json + macro/gdp.json + episodes.json --stress_index.py--> stress_index.json
```
Each page reads its files from `docs/data/` in the browser, one script per page in `docs/assets/`. The other pipelines (central banks, decomposition, spread model) are described below.

## Curve file format
Every curve, whatever its source, is stored the same way (`collectors/common.py`):

| Field | Meaning |
|---|---|
| `id`, `name`, `issuer` | Identifier and labels |
| `source`, `source_url`, `license`, `basis` | Provenance and the yield convention |
| `tenors`, `years` | Maturity labels and their length in years |
| `dates` | Sorted, unique ISO dates from 2008-01-01 (`common.START`) |
| `values` | One row per date, one value per tenor, percent, `null` if not published |
| `updated_at` | Time of the last write (UTC) |

A new value replaces an old one; a missing new value never erases an old one (`merge_rows`).

## Collectors
- `us_treasury.py`, `us_real.py`: one CSV per year. Full backfill from 2008 on the first run, then the current and previous year only. The 1.5-month column (from 2025) is skipped.
- `ecb_curves.py`: one request per curve with all tenors (`SR_3M+SR_6M+...`). Full backfill on the first run, then the last 10 days again to pick up revisions.
- `bundesbank.py`, `bank_of_england.py`: full history on the first run, then from a few days before the last stored date, to pick up revisions.
- `banca_italia.py`, `banco_espana.py`: each source is one full file (a ZIP for Italy, a CSV for Spain), downloaded at every run and merged. Italy arrives about six weeks late; Spain is an average of the day's transactions, so a thin day can be missing.
- `mof_japan.py`: the historical file (to the end of the previous month) plus the current-month file; the historical file is re-read in the first days of each month to fill gaps.
- `ecb_irs.py`: monthly 10-year convergence yields of Germany, France, Italy and Spain (`docs/data/spreads/irs_monthly.json`), the only free series with a clear licence that covers France. `eurostat_gdp.py`: annual nominal GDP, the weights of the euro area stress index (`docs/data/macro/gdp.json`).
- Each collector exits with an error only if it produced nothing, and keeps its previous file when a source fails.
- `freshness.py` closes the run: a failed source is a warning while its last successful collection is recent, and fails the run beyond 3 business days (10 for Italy, which publishes once a month). Any other failed step fails the run at once.

## Spreads and stress index (`docs/spreads.html`)
- `spreads.py` keeps two layers apart because they are not on one basis: daily BTP-Bund and Bonos-Bund since 2008 (country yield minus the Bundesbank Svensson 10-year rate), and monthly OAT-, BTP- and Bonos-Bund since 1999 from the ECB convergence yields.
- `stress_index.py` builds the monthly Euro Sovereign Stress Index: for each country the percentile of the spread level (L10) and of its 3-month realised volatility (V3), combined through an exponentially weighted correlation, then weighted by previous-year GDP for the euro area. Recursive: a past value only uses what was known then. It also writes the robustness variants and the episode check against `docs/data/episodes.json`, the annotated chronology edited by hand.

## Central banks (`docs/policy.html`)
```
markets.newyorkfed.org, ECB FM, BoE IADB --policy_rates.py--> docs/data/policy/fed.json, ecb.json, boe.json
stats.bis.org (WS_CBPOL) --bis_policy_rates.py--> docs/data/policy/world.json, boj.json
docs/data/curves/us.json, ea_aaa.json --implied_path.py--> docs/data/policy/forwards.json
docs/data/policy/meetings.json: meeting calendar, edited by hand from the central banks' pages
```
- Policy rates are stored as change points (`collectors/policy.py`): `[[effective date, level], ...]`, the first point being the level on the first observed day.
- `policy_rates.py` refetches the full history at each run (a few kilobytes per bank). FRED is never used: its terms forbid storing its content.
- `bis_policy_rates.py` tries the BIS SDMX API v1, then v2, then the flat bulk file. Japan comes from the BIS series because the Bank of Japan sets its target in statements, not as a data series. A stretch of more than 60 days without a value is stored as a `null` step (Japan, 2013 to 2016). `docs/data/policy/decisions.json` holds decisions entered by hand from central bank statements; the page uses one only until the source file reaches its effective date.
- `implied_path.py` turns each curve into discount factors (bootstrap for the US par curve, direct for ECB spot rates), interpolates zero rates with a monotone cubic and computes 3-month forwards starting every quarter up to two years. History is daily over the last 400 days and weekly before. UK and Japanese curves start at 5 and 1 years, too far out for a policy path, so they are not used.

## Decomposition (`docs/decomposition.html`)
```
home.treasury.gov (real curve) --us_real.py--> docs/data/decomposition/us_real.json
BoE IADB (9 zero-coupon series) --boe_inflation.py--> uk_nominal_zc.json, uk_real_zc.json, uk_implied_inflation.json
newyorkfed.org ACMTermPremium.xls --nyfed_acm.py--> us_acm_tp.json, us_acm_rny.json (from 1990)
federalreserve.gov feds200533.csv --fed_kim_wright.py--> us_kw_tp.json (from 1990)
federalreserve.gov feds200805.csv --fed_gsw_tips.py--> us_gsw_breakeven.json, us_gsw_be5f5.json (independent check)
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
- The research note: `research/btp-bund/note/build_note.py` writes `note.html` from `results.json` (every number is read from it; needs matplotlib, not in `requirements.txt`), then `node research/btp-bund/note/print_pdf.js` prints `docs/research/btp-bund-note.pdf` with Playwright. Rerun both when `results.json` changes.
- `spread-model.yml` runs weekly (Monday 05:30 UTC) and on demand; the input `inputs_only` refreshes the data without running the model.

## Workflows
| File | Trigger | Role |
|---|---|---|
| `tests.yml` | push, pull request | ruff and pytest with coverage |
| `daily.yml` | weekdays 23:45 UTC, manual | collect, compute forwards, summary, decomposition, spreads and stress index, draw the card, commit `docs/data` and `docs/og.png` |
| `spread-model.yml` | Mondays 05:30 UTC, manual | refresh the spread model inputs, estimate, backtest, commit `docs/data/spread_model` |
| `pages.yml` | push to `docs/`, end of `daily.yml` or `spread-model.yml`, manual | deploy `docs/` to GitHub Pages |

Data commits are made by `sovereign-rates-bot` with the workflow token, which does not trigger push events: `pages.yml` therefore also listens to the end of the collection run. Every step of `daily.yml` has `continue-on-error`, so a green run does not prove that every series moved (warnings are listed in the run summary): the last date of each series is shown on the site.

Third-party actions are pinned to commit SHAs (version in a comment) and updated by Dependabot (`.github/dependabot.yml`, weekly). `main` is protected against force pushes and deletion; no pull request is required, so the bot can commit data directly.

## Conventions
- Python 3.12. Collection uses the standard library, plus `xlrd` for the ACM workbook and `openpyxl` for the EPU workbook; `numpy` and `statsmodels` for the spread model; Pillow for the social card.
- Small, independent collectors sharing `common.py`; a new country is one new collector writing the same format.
- The site has no build step and no external library: plain HTML, CSS and SVG drawn by one script per page (`docs/assets/*.js`), with `site.css`, `site.js` and `plot.js` (dates, number formats, one plot style and its tooltip) shared. Every page opens on a dark band (menu, title, who and when); on the front page `relief.js` draws the US Treasury curves since 2008 as a WebGL surface and `opening.js` feeds it from `docs/data/curves/us.json`, with a plain panel when WebGL is missing. Fonts (Bricolage Grotesque, IBM Plex Sans and IBM Plex Serif, SIL Open Font License) are served from `docs/assets/fonts/`. Every page carries a Content Security Policy that allows only the site's own scripts, styles, fonts and data.
- `docs/sitemap.xml` lists the pages for search engines; `docs/404.html` links back to them.
