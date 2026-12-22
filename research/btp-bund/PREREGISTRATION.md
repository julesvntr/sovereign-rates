# Pre-registration: BTP-Bund spread model

Status: **frozen**. This file was committed before any estimation or out-of-sample result was computed, and before any of the model inputs (except the 10-year yields already published on the site) was stored in this repository. The commit that adds this file, its hash and its date, is the reference. Any later change is a new, visible commit; results are then reported under every version that was run, and the site links to each version.

What was looked at before freezing: the layout of the source files (column headers, variable codes, a handful of values used to check that the codes point at the right series). No regression, correlation or chart of the model variables was produced.

## 1. Question

How much of the 10-year BTP-Bund spread is explained by expected fiscal fundamentals, political uncertainty, global risk and Eurosystem bond holdings, and does the gap between the observed spread and this fitted "fair value" predict future spread changes out of sample better than a random walk?

## 2. Data

Monthly, January 1999 to the last month for which the spread is available when the model runs. Every figure that enters a forecast made at the end of month t must have been public at the end of month t.

| Symbol | Definition | Source | Transformation | Timing rule |
|---|---|---|---|---|
| s | 10Y yield Italy minus 10Y yield Germany, bp | ECB Data Portal, `IRS.M.IT.L.L40.CI.0000.EUR.N.Z` and `IRS.M.DE.L.L40.CI.0000.EUR.N.Z` (monthly averages, already collected in `docs/data/spreads/irs_monthly.json`) | difference x 100 | month t |
| D | General government consolidated gross debt, % of GDP, Italy minus Germany, year-ahead forecast. AMECO code `UDGG` (`ITA.1.0.319.0.UDGG`, `DEU.1.0.319.0.UDGG`) | European Commission, AMECO archive vintages | level, percentage points | see "Vintages" below |
| B | Primary balance: net lending (+) or net borrowing (-) excluding interest, general government, excessive deficit procedure definition, % of GDP, Italy minus Germany, year-ahead forecast. AMECO code `UBLGIE` | AMECO archive vintages | level, percentage points | as D |
| EPU | Economic Policy Uncertainty index for Italy (Baker, Bloom and Davis), column `Italy_News_Index` | policyuncertainty.com, `Europe_Policy_Uncertainty_Data.xlsx` (free use with attribution to the authors, the paper and the website) | natural log | value of month t-1 |
| R | New Composite Indicator of Systemic Stress, euro area, daily | ECB Data Portal, `CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX` | monthly average of daily values | month t |
| QE | Cumulative Eurosystem net purchases of Italian public sector securities under the PSPP and the PEPP, divided by Italian general government consolidated gross debt | ECB, `PSPP_breakdown_history.csv` and `PEPP_public_sector_securities_breakdown_history.csv` (monthly net purchases by country, EUR million); Eurostat `gov_10q_ggdebt` (S13, GD, MIO_EUR, quarterly) | ratio in % ; 0 before March 2015 | purchases cumulated to the end of month t-1; debt of the latest quarter whose end month is at least 5 months before t |
| SMP | Securities Markets Programme period | ECB press releases | dummy, May 2010 to August 2012 | known dates |
| OMT | Regime after the OMT announcement | ECB press release, 6 September 2012 | dummy from September 2012 | known date |
| TPI | Regime after the TPI announcement | ECB press release, 21 July 2022 | dummy from July 2022 | known date |

**Vintages.** Only the spring and autumn Commission forecast vintages are used (the winter interim vintages of 2013 to 2017 are excluded because interim forecasts do not cover public finances). Spring forecasts are released in May and autumn forecasts in November; to stay clear of the exact release day, **a vintage is used from the month after its release month** (spring from June, autumn from December) and held constant until the next vintage (step function, no interpolation). The forecast used is the value for **year Y+1**, Y being the year of the vintage. The current release (not yet in the archive) is used under the same rule once its label (season and year) is identified from the AMECO page.

**Fiscal data before June 2011.** The archive starts with spring 2011. From January 1999 to May 2011, D and B are pseudo real-time: the outcome for year Y-1 taken from the spring 2011 vintage, entered from April of year Y (first fiscal notification of the year), and the outcome for Y-2 from January to March. This is weaker than real-time data: it uses later revisions and a different horizon (past outcome, not a year-ahead forecast). It is reported as such. As a consequence, the regressors of the out-of-sample forecasts of January to May 2011 (split A) are pseudo real-time; every later forecast uses true vintages.

**Missing data.** A month enters an estimation only if every variable is available. Nothing is filled forward except the step-function rules above.

## 3. Model

**Long run (fair value), dynamic OLS with 2 leads and 2 lags of the first differences of the continuous regressors (D, B, EPU, R, QE):**

s_t = b0 + b1 D_t + b2 B_t + b3 EPU_t + b4 R_t + b5 QE_t + b6 SMP_t + b7 OMT_t + b8 TPI_t + Σ_{j=-2..2} γ_j' ΔX_{t+j} + u_t

Fair value: ŝ_t = b0 + b1 D_t + ... + b8 TPI_t (lead and lag terms excluded). Residual used afterwards: u_t = s_t - ŝ_t.

Expected signs: b1 > 0, b2 < 0, b3 > 0, b4 > 0, b5 < 0.

Standard errors: Newey-West, lag = floor(4 (T/100)^(2/9)).

Diagnostics, reported whatever the outcome, on the full sample:
- ADF (constant, lag by AIC up to 12) and KPSS (level, automatic bandwidth) on s, D, B, EPU, R, QE.
- Engle-Granger: ADF on u_t without constant, p-value from MacKinnon (2010) response surfaces for a constant and N = 6 I(1) candidate variables (s and the five continuous regressors).
- Bai-Perron: breaks in all coefficients of the static regression of s on a constant, D, B, EPU, R, QE; at most 5 breaks, minimum segment 15% of the sample, global minimisation of the sum of squared residuals by dynamic programming, number of breaks chosen by BIC.
- Variance inflation factors of the continuous regressors.

Descriptive only (never used to judge the model): 60-month rolling coefficients of the static regression, and the split of the fair value into blocks (fiscal = b1 D + b2 B, political = b3 EPU, global risk = b4 R, ECB = b5 QE + b6 SMP + b7 OMT + b8 TPI, constant).

**Error correction (full sample, reported):**

Δs_t = a u_{t-1} + c' ΔX_t + φ Δs_{t-1} + e_t, with a < 0 expected. Half-life ln(0.5)/ln(1+a) months.

**Forecast equation (the object of the backtest):**

s_{t+h} - s_t = α + β g_t + ε_{t+h}, with g_t = s_t - ŝ_t, h in {1, 3, 6} months, β < 0 expected.

## 4. Out-of-sample protocol

At the end of each month t of the test period, using only data available at t:

1. Estimate the DOLS long-run equation on months 1999-01 to t-2 (the two leads need data up to t).
2. Compute the fair-value gap g_τ = s_τ - ŝ_τ for every τ ≤ t with these coefficients.
3. Estimate α and β by OLS on the pairs (g_τ, s_{τ+h} - s_τ) with τ + h ≤ t.
4. Forecast s_{t+h} - s_t = α + β g_t.

Expanding window (robustness: rolling 120 months).

- **Split A:** first forecast made at the end of December 2010 (first target January 2011 for h = 1).
- **Split B:** first forecast made at the end of December 2014.
- Benchmarks: random walk (forecast change 0); AR(1) in levels on s, estimated by OLS on the same expanding window, iterated h steps ahead.
- Statistics:
  - Out-of-sample R² against the random walk (Campbell and Thompson 2008): 1 - Σ(model error²) / Σ(random walk error²).
  - Clark and West (2007) one-sided test against the random walk (nested): adjusted MSPE difference regressed on a constant, Newey-West standard error with h-1 lags (0 for h = 1).
  - Diebold and Mariano (1995) two-sided test against the AR(1), squared-error loss, Newey-West standard error with h-1 lags.

## 5. Trading translation

- DV01-neutral position, decided at the end of month t, held over month t+1: +1 (long BTP, short Bund) if g_t > k, -1 if g_t < -k, 0 otherwise, k = standard deviation of the in-window DOLS residuals at t.
- Monthly P&L in bp of spread: pos_t x ( -(s_{t+1} - s_t) + s_t / 12 ). The second term approximates carry; repo differentials and roll-down are ignored.
- Transaction cost: 2 bp per unit change of position (entering from flat costs 2 bp, flipping from -1 to +1 costs 4 bp).
- Benchmark: always long the spread (pos = +1 every month), same P&L formula and costs.
- Reported: annualised mean P&L (bp), annualised volatility, Sharpe ratio (mean / standard deviation x sqrt 12, no risk-free deduction since the position is self-financing), maximum drawdown of cumulative P&L, hit ratio over months in position, share of months in position; over the whole test period and excluding 2011-2012.

## 6. Success criteria (fixed in advance)

The model is said to have **predictive value** only if, for h = 3 and in at least one split:

1. the out-of-sample R² against the random walk is positive, and
2. the Clark-West test rejects at the 10% level, and
3. the strategy Sharpe ratio (whole test period) exceeds that of the always-long benchmark.

Otherwise the result is reported as a null result: the model describes the level of the spread but does not provide a timing signal. h = 1 and h = 6 are reported for information.

## 7. Allowed robustness variants (all reported, none used to select the headline)

1. Overall balance (`UBLGE`) instead of primary balance.
2. US CISS (`CISS.D.US.Z0Z.4F.EC.SS_CIN.IDX`) instead of the euro area CISS.
3. Interaction term R x D added to the long-run equation.
4. Rolling 120-month window instead of expanding.
5. Revised fiscal data: for each month, the value that the latest vintage gives for the same target year as the real-time value.
6. France: Italian long-run coefficients estimated on data to May 2024 (before the dissolution of the National Assembly), applied without re-estimation to French inputs (AMECO France, EPU France, PSPP and PEPP purchases of French securities over French debt, OAT-Bund spread from the same ECB dataset) from June 2024 to the last month. Reported: the fair-value gap path and, for h = 1 and 3, the out-of-sample R² against the random walk with α and β estimated on French pairs available at each t.

No other specification will be presented as a result. Any additional run is labelled exploratory and listed on the results page.

## 8. Known limitations stated in advance

Redenomination risk, liquidity premia, German collateral scarcity and rating actions are not measured directly. Political uncertainty is measured from newspaper coverage, which reacts to the spread itself (hence the one-month lag, which does not remove the problem). PEPP purchases were flexible across countries and partly responded to spreads, so b5 is not a causal estimate. Fiscal data before June 2011 are pseudo real-time. About 31 distinct fiscal vintages drive D and B after 2011, far fewer than the number of months: significance must not be over-read.

## 9. Sources and licences

- ECB statistics (IRS, CISS, PSPP and PEPP breakdowns): free reuse with acknowledgement, "Source: ECB statistics".
- European Commission, AMECO: Commission reuse policy, CC BY 4.0, "Source: European Commission, AMECO"; the differentials are our computation.
- Eurostat, `gov_10q_ggdebt`: CC BY 4.0, "Source: Eurostat".
- Baker, Bloom and Davis, "Measuring Economic Policy Uncertainty", www.PolicyUncertainty.com: free use with attribution.
- FRED is not used anywhere: its terms forbid storing its content.

## Amendment 1 (22 December 2026, after the results)

The text above is unchanged. Section 5 adds the monthly change of the spread, in basis points of yield, to a carry of s_t / 12, in basis points of price. The two units differ by the duration of the position. For a DV01-neutral long BTP / short Bund position, the carry in basis points of spread is

    s_t / (12 x D_t), with D_t the modified duration of a 10-year bond at par at the BTP yield of month t (7.0 to 9.7 over the test period, 8.5 on average).

The registered formula overstates carry about eightfold. This affects the size of the P&L, every Sharpe ratio and the third success criterion; it does not enter the forecasts, the out-of-sample R² or the Clark-West test. Results are now reported under the corrected formula, with the registered one next to it. The third criterion is counted as met only if it holds under both. The verdict is the same under each: no predictive value.
