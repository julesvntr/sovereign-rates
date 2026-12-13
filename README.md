# Sovereign Rates

[![Tests](https://github.com/julesvntr/sovereign-rates/actions/workflows/tests.yml/badge.svg)](https://github.com/julesvntr/sovereign-rates/actions/workflows/tests.yml)
[![Daily collection](https://github.com/julesvntr/sovereign-rates/actions/workflows/daily.yml/badge.svg)](https://github.com/julesvntr/sovereign-rates/actions/workflows/daily.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230)](https://docs.astral.sh/ruff/)

Daily government yield curves of the major sovereign issuers, built only from free official data, with every method and limit written down.

Site: https://julesvntr.github.io/sovereign-rates/

## What is live
- **US Treasury par curve**, 1 month to 30 years, every business day since January 2015 (U.S. Department of the Treasury, public domain).
- **Euro area government curves** of the ECB, 3 months to 30 years since January 2015: the AAA curve and the all-issuer curve (Svensson spot rates, ECB Data Portal, reuse with acknowledgement).
- **Site**: animated curve with a date slider and comparison dates, latest curve with 1-day to 1-year changes, history of levels, slopes (2s10s, 3m10y) and spreads, CSV downloads.
- **Decomposition** ([page](https://julesvntr.github.io/sovereign-rates/decomposition.html)): US real yields (Treasury TIPS curve) and breakevens computed from the nominal curve, 5y5y forward breakevens, UK real yields and implied RPI inflation (Bank of England), US term premium from two models, ACM (New York Fed) and Kim-Wright (Federal Reserve Board), since 1990. Euro area linkers are left out: no free source with republication rights.
- **Spread model** ([page](https://julesvntr.github.io/sovereign-rates/model.html)): fair value of the BTP-Bund spread from expected debt and primary balance (AMECO forecast vintages), political uncertainty (EPU), systemic stress (CISS) and ECB holdings, with an out-of-sample backtest whose rules were [pre-registered](research/btp-bund/PREREGISTRATION.md) before any estimation. Published as it came out, null or not.
- **Methodology**: sources, licences, par against zero-coupon basis, definitions and limits ([page](https://julesvntr.github.io/sovereign-rates/methodology.html)).

## Roadmap
1. Country curves: Germany, France, Italy, Spain, United Kingdom, Japan, from sources whose licence allows republication.
2. European sovereign spreads (OAT-Bund, BTP-Bund, Bonos-Bund) with annotated episodes and a transparent composite stress index.
3. Decomposition: done for the US and the UK; euro area linkers if a free licensed source appears.
4. Central banks: policy rates, meeting calendar, forwards implied by the curves.
5. A simple spread model with an honest backtest (live), and a short desk-style research note.

## How it works
A GitHub Actions job runs every weekday at 23:45 UTC. Independent collectors (one failing does not stop the other) merge the new closes into `docs/data/curves/`, a summary step recomputes the headline figures and the social card, and the site in `docs/` is redeployed to GitHub Pages. Details: [ARCHITECTURE.md](ARCHITECTURE.md).

```
collectors/   common.py (HTTP, curve file format, merge), us_treasury.py, ecb_curves.py
analysis/     summary.py (levels, changes, slopes, spreads), og_image.py (social card)
docs/         static site (no framework, no tracker) and docs/data/ (JSON and CSV)
tests/        pytest, run with ruff in CI
```

Run locally:
```
pip install -r requirements.txt pytest ruff
python collectors/us_treasury.py && python collectors/ecb_curves.py && python analysis/summary.py
ruff check . && pytest -q
python -m http.server -d docs
```

## Data and licences
| Source | Series | Licence |
|---|---|---|
| U.S. Department of the Treasury | Daily Treasury Par Yield Curve Rates | Public domain |
| Federal Reserve Bank of New York | ACM Treasury term premia | Content from the New York Fed subject to the Terms of Use at newyorkfed.org |
| Federal Reserve Board | Kim-Wright three-factor model term premia | Public information, source cited |
| Bank of England | Nominal and real zero-coupon gilt yields, implied inflation (IADB) | Open Government Licence v3.0 |
| European Central Bank | YC dataset, AAA (`G_N_A`) and all-issuer (`G_N_C`) spot rates | Free reuse with source acknowledgement |

Code under the MIT licence. Data remains under the terms of its publishers.

Built by Jules Ventre.
