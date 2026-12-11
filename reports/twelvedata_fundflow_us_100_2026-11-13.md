# Twelve Data vs FundFlow: 100 US mutual funds (2026-11-13)

Generated: 2026-12-08T09:17:31.336345+00:00
Retry pass completed: 2026-12-08T09:22:43.121662+00:00

## Scope and method

- 100 unique U.S. open-end mutual-fund ticker/share classes were selected reproducibly (seed 12082026) from FundFlow records that had stored NAV observations on November 13, 2026.
- The read-only run requested standard Twelve Data directory and one-day time-series endpoints. It did not call premium full-data or holdings endpoints. Estimated initial call cost was 200 credits (two standard calls per fund); the retry pass attempted 76 time-series calls after HTTP 429 responses.
- FundFlow values are stored provider data and are not asserted to be issuer-verified NAVs. This is a one-day sample, not a full-universe validation.

## Results

- All 100 selected funds had a FundFlow record. Twelve Data returned an exact directory symbol for 93/100; 7 directory responses had no exact ticker match.
- Same-date NAV price comparison completed for 42/100 funds; 58 have no usable Twelve Data price observation.
- Of 42 available price pairs, 39 were numerically exact and 41 matched to the nearest cent. The price table lists the raw values and differences.
- Confirmed price discrepancy above one cent: GCVRX, Twelve Data 29.56 vs FundFlow 29.50 (difference +0.06). GAORX and ABALX differ by less than one cent and match when rounded to cents.
- Remaining time-series errors: 52 HTTP 429 rate-limit responses and 6 HTTP 404 responses. Unreturned observations are not counted as data mismatches.
- The field-level counts below include profile metadata, unavailable identifier fields, and NAV comparisons; they are not independent price checks.

## Per-fund price comparison

| Ticker | Status | Twelve Data close | FundFlow NAV | TD minus FundFlow | Endpoint errors |
|---|---|---:|---:|---:|---:|
| BFGFX | match | 65.48000 | 65.4800000000 | 0E-10 | 0 |
| HFCGX | match | 34.20000 | 34.2000000000 | 0E-10 | 0 |
| TBSIX | match | 4.55000 | 4.5500000000 | 0E-10 | 0 |
| BHIIX | match | 9.60000 | 9.6000000000 | 0E-10 | 0 |
| SLPIX | match | 137.14000 | 137.1400000000 | 0E-10 | 0 |
| VNVNX | match | 21 | 21.0000000000 | 0E-10 | 0 |
| GCVRX | mismatch | 29.56000 | 29.5000000000 | 0.0600000000 | 0 |
| PSGIX | match | 27.58000 | 27.5800000000 | 0E-10 | 0 |
| TTFPX | match | 16.39000 | 16.3900000000 | 0E-10 | 0 |
| ARBIX | not_compared |  |  |  | 1 |
| JHRNX | match | 9.90000 | 9.9000000000 | 0E-10 | 0 |
| QQQT | match | 16.22000 | 16.2200000000 | 0E-10 | 0 |
| FMSXX | not_compared |  |  |  | 1 |
| NAINX | match | 9.43000 | 9.4300000000 | 0E-10 | 0 |
| JUCTX | match | 8.85000 | 8.8500000000 | 0E-10 | 0 |
| FSIAX | not_compared |  |  |  | 1 |
| CUBAX | match | 14.30000 | 14.3000000000 | 0E-10 | 0 |
| HEIIX | match | 13.60000 | 13.6000000000 | 0E-10 | 0 |
| NIQEX | match | 14.34000 | 14.3400000000 | 0E-10 | 0 |
| TILUX | match | 7.86000 | 7.8600000000 | 0E-10 | 0 |
| CIOZX | match | 8.55000 | 8.5500000000 | 0E-10 | 0 |
| FLSGX | match | 16.92000 | 16.9200000000 | 0E-10 | 0 |
| DELIX | match | 6.88000 | 6.8800000000 | 0E-10 | 0 |
| MECVX | match | 16.37000 | 16.3700000000 | 0E-10 | 0 |
| FDYZX | not_compared |  |  |  | 1 |
| PTDIX | not_compared |  |  |  | 1 |
| LTMLX | not_compared |  |  |  | 1 |
| HNCYX | not_compared |  |  |  | 1 |
| FSMCX | not_compared |  |  |  | 1 |
| GILPX | not_compared |  |  |  | 1 |
| GCINX | not_compared |  |  |  | 1 |
| ASADX | not_compared |  |  |  | 1 |
| SDP | not_compared |  |  |  | 1 |
| MSDFX | match | 12.69000 | 12.6900000000 | 0E-10 | 0 |
| JBGAX | match | 59.070000 | 59.0700000000 | 0E-10 | 0 |
| FSGGX | match | 20.70000 | 20.7000000000 | 0E-10 | 0 |
| FLBDX | match | 9.40000 | 9.4000000000 | 0E-10 | 0 |
| HDVVX | match | 12.82000 | 12.8200000000 | 0E-10 | 0 |
| POWYX | match | 11.77000 | 11.7700000000 | 0E-10 | 0 |
| AFFXX | not_compared |  |  |  | 1 |
| GAORX | mismatch | 21.049999 | 21.0500000000 | -0.0000010000 | 0 |
| ETLCX | not_compared |  |  |  | 1 |
| FMGAX | not_compared |  |  |  | 1 |
| IIBWX | not_compared |  |  |  | 1 |
| LSDIX | not_compared |  |  |  | 1 |
| WAYCX | not_compared |  |  |  | 1 |
| DFUVX | not_compared |  |  |  | 1 |
| SOITX | not_compared |  |  |  | 1 |
| PZT | not_compared |  |  |  | 1 |
| NMBAX | not_compared |  |  |  | 1 |
| FIPFX | not_compared |  |  |  | 1 |
| JUCY | not_compared |  |  |  | 1 |
| CEAMX | not_compared |  |  |  | 1 |
| HFHTX | not_compared |  |  |  | 1 |
| DGVYX | not_compared |  |  |  | 1 |
| FLCC | not_compared |  |  |  | 1 |
| FIBLX | not_compared |  |  |  | 1 |
| SSDCX | not_compared |  |  |  | 1 |
| AACUX | not_compared |  |  |  | 1 |
| ACGIX | not_compared |  |  |  | 1 |
| AADNX | not_compared |  |  |  | 1 |
| ASCE | not_compared |  |  |  | 1 |
| IDXHX | not_compared |  |  |  | 1 |
| SDEM | not_compared |  |  |  | 1 |
| FIGKX | not_compared |  |  |  | 1 |
| XAIW | not_compared |  |  |  | 1 |
| RGYXX | not_compared |  |  |  | 1 |
| REDTX | not_compared |  |  |  | 1 |
| WAIVX | match | 15.80000 | 15.8000000000 | 0E-10 | 0 |
| TSMWX | match | 18.65000 | 18.6500000000 | 0E-10 | 0 |
| SSMMX | match | 14.34000 | 14.3400000000 | 0E-10 | 0 |
| JCVVX | match | 23.66000 | 23.6600000000 | 0E-10 | 0 |
| FLCKX | match | 39.71000 | 39.7100000000 | 0E-10 | 0 |
| FAFFX | match | 19.070000 | 19.0700000000 | 0E-10 | 0 |
| WELIX | match | 11.74000 | 11.7400000000 | 0E-10 | 0 |
| RGOIX | match | 23.97000 | 23.9700000000 | 0E-10 | 0 |
| WTMVX | match | 13.46000 | 13.4600000000 | 0E-10 | 0 |
| APCXX | not_compared |  |  |  | 1 |
| DQJN | match | 28.76000 | 28.7600000000 | 0E-10 | 0 |
| PATAX | match | 9.070000 | 9.0700000000 | 0E-10 | 0 |
| HWMAX | match | 72.18000 | 72.1800000000 | 0E-10 | 0 |
| IARRX | match | 18.16000 | 18.1600000000 | 0E-10 | 0 |
| ABALX | mismatch | 40.099998 | 40.1000000000 | -0.0000020000 | 0 |
| LCTO | not_compared |  |  |  | 1 |
| EGORX | not_compared |  |  |  | 1 |
| IBNCX | not_compared |  |  |  | 1 |
| BLAQX | not_compared |  |  |  | 1 |
| TRHBX | not_compared |  |  |  | 1 |
| NSIVX | not_compared |  |  |  | 1 |
| QLFIX | not_compared |  |  |  | 1 |
| SDOW | not_compared |  |  |  | 1 |
| FTMKX | not_compared |  |  |  | 1 |
| SSSGX | not_compared |  |  |  | 1 |
| CPQGX | not_compared |  |  |  | 1 |
| GTCCX | not_compared |  |  |  | 1 |
| FFTWX | not_compared |  |  |  | 1 |
| GMZPX | not_compared |  |  |  | 1 |
| YOVAX | not_compared |  |  |  | 1 |
| TMAPX | not_compared |  |  |  | 1 |
| REQSX | not_compared |  |  |  | 1 |

## Field-level totals

| Requested funds | Field comparisons | Matches | Mismatches | Unavailable to subscription | Endpoint errors |
|---:|---:|---:|---:|---:|---:|
| 100 | 633 | 490 | 50 | 93 | 58 |

## Reproducibility

Run from the `MF ETL PIPELINE/` project directory. The ticker file preserves the exact sample used:

```bash
TICKERS=$(tr '\n' ' ' < reports/twelvedata_fundflow_us_100_2026-11-13_tickers.txt)
./.venv/bin/python scripts/compare_twelvedata_universe.py --kind mutual_fund --tickers $TICKERS --date 2026-11-13 --history-limit 0 --max-credits 220 --interval-seconds 1.5
```

Raw field-level output: `reports/twelvedata_fundflow_us_100_2026-11-13.json`. Exact ticker sample: `reports/twelvedata_fundflow_us_100_2026-11-13_tickers.txt`.
