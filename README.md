# Sovereign Rates

[![Tests](https://github.com/julesvntr/sovereign-rates/actions/workflows/tests.yml/badge.svg)](https://github.com/julesvntr/sovereign-rates/actions/workflows/tests.yml)
[![Daily collection](https://github.com/julesvntr/sovereign-rates/actions/workflows/daily.yml/badge.svg)](https://github.com/julesvntr/sovereign-rates/actions/workflows/daily.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230)](https://docs.astral.sh/ruff/)

Government yield curves of the major sovereign issuers, collected every weekday from free official sources, with every method, licence and limit written down.

Site: https://julesvntr.github.io/sovereign-rates/

## What is on the site
- **Curves** ([home](https://julesvntr.github.io/sovereign-rates/)): daily curves of the United States, Germany, the United Kingdom, Japan, Italy, Spain and the euro area (AAA and all issuers) since January 2008. Animated curve with a date slider and comparison dates, latest curve with changes from 1 day to 1 year, history of levels, slopes (2s10s, 3m10y) and spreads to the Bund.
- **Spreads** ([page](https://julesvntr.github.io/sovereign-rates/spreads.html)): OAT-Bund, BTP-Bund and Bonos-Bund monthly since 1999 with annotated episodes; BTP-Bund and Bonos-Bund daily since 2008; the Euro Sovereign Stress Index (ESSI), a monthly composite of spread level and volatility for France, Italy, Spain and the euro area, with its method and robustness checks.
- **Decomposition** ([page](https://julesvntr.github.io/sovereign-rates/decomposition.html)): US real yields (Treasury TIPS curve) and breakevens, 5y5y forward breakevens shown next to the Federal Reserve Board's exact series, UK real yields and implied RPI inflation (Bank of England), and the US term premium from two models, ACM (New York Fed) and Kim-Wright (Federal Reserve Board), since 1990.
- **Central banks** ([page](https://julesvntr.github.io/sovereign-rates/policy.html)): policy rates of the Fed, ECB, Bank of England and Bank of Japan since 2008, the 2027 meeting calendar, the rate path priced by the US and euro area curves, and the policy rates of about forty economies from the BIS.
- **Spread model** ([page](https://julesvntr.github.io/sovereign-rates/model.html)): fair value of the BTP-Bund spread from expected debt and primary balance (AMECO forecast vintages), political uncertainty (EPU), systemic stress (CISS) and ECB holdings, with an out-of-sample backtest whose rules were [pre-registered](research/btp-bund/PREREGISTRATION.md) before any estimation. The result is null (negative out-of-sample R²) and is published as it came out, with a four-page [research note](docs/research/btp-bund-note.pdf).
- **Methodology** ([page](https://julesvntr.github.io/sovereign-rates/methodology.html)): sources, licences, curve bases, definitions, data files and limits.

## Known limits
- **Curves are not on one basis.** Each is kept as its publisher computes it: par yields (US, UK), fitted zero-coupon rates (Germany, euro area), constant-maturity yields (Japan), benchmark bonds (Italy), transaction averages (Spain). Cross-country comparisons flag it.
- **No daily French curve.** No free daily French series can be republished: the licence was requested from the Banque de France, then from Euronext, which answered that republication requires a paid licence. France is covered by the ECB monthly 10-year convergence yield, so OAT-Bund and the stress index are monthly.
- **Publication lags.** Italy is published up to six weeks late, the others within a few business days; the site shows the date of each last observation.
- **Short coverage for some issuers.** The UK par curve has three points (5, 10, 20 years); Italy four (3, 5, 10, 30 years).
- **No euro area real yields.** No free source with republication rights for OATi, BTP€i or inflation-linked Bunds.

## How it works
A GitHub Actions job runs every weekday at 23:45 UTC. Independent collectors (one failing does not stop the others) merge the new observations into `docs/data/`, analysis scripts recompute spreads, the stress index, forwards, decomposition figures and headline numbers, the social card is redrawn, and the site in `docs/` is redeployed to GitHub Pages. The spread model runs weekly. Details: [ARCHITECTURE.md](ARCHITECTURE.md).

```
collectors/   one script per source, sharing common.py (HTTP, curve file format, merge) and policy.py
analysis/     summary, spreads, stress index, implied forwards, decomposition, spread model, social card
research/     pre-registration and research note of the BTP-Bund spread model
docs/         static site (no framework, no tracker) and docs/data/ (JSON and CSV)
tests/        pytest, run with ruff in CI
```

Run locally:
```
pip install -r requirements.txt pytest ruff
python collectors/us_treasury.py && python collectors/bundesbank.py && python analysis/summary.py
ruff check . && pytest -q
python -m http.server -d docs
```
Each collector and analysis script runs on its own; `.github/workflows/daily.yml` lists them in order.

## Data and licences
| Source | Series | Licence |
|---|---|---|
| U.S. Department of the Treasury | Daily par yield curve and par real yield curve | Public domain |
| European Central Bank | Yield curves (YC, AAA and all issuers), convergence yields (IRS), policy rates (FM), PSPP and PEPP purchases, CISS | Free reuse with source acknowledgement |
| Deutsche Bundesbank | Term structure of listed Federal securities (BBSIS, Svensson) | Free reuse, "Source: Deutsche Bundesbank" |
| Banca d'Italia | Benchmark BTP yields (Infostat, BMK0200) | CC BY 4.0 |
| Banco de España | Daily secondary market yields on State debt (ead002) | Free reuse without alteration, "Source: Banco de España" |
| Bank of England | Nominal par yields, nominal and real zero-coupon yields, implied inflation, Bank Rate (IADB) | Open Government Licence v3.0 |
| Ministry of Finance Japan | JGB constant-maturity yields | Public Data License 1.0 |
| Federal Reserve Bank of New York | Federal funds target range and EFFR; ACM term premia | New York Fed terms of use, with attribution |
| Federal Reserve Board | Kim-Wright term premia; TIPS breakevens (Gürkaynak, Sack and Wright) | Public information, source cited |
| Bank for International Settlements | Central bank policy rates (WS_CBPOL) | Free reuse, BIS cited, no charge added |
| European Commission | AMECO forecast vintages | CC BY 4.0 |
| Eurostat | GDP (nama_10_gdp), quarterly government debt (gov_10q_ggdebt) | CC BY 4.0 |
| Baker, Bloom and Davis | Economic Policy Uncertainty indices | Free use with attribution |

The required mention for each series is on the [methodology page](https://julesvntr.github.io/sovereign-rates/methodology.html#sources). Code under the MIT licence. Data remains under the terms of its publishers.

Built by Jules Ventre.
