# U.S. Fund Single-Fund Pilot — VFIAX

**Run date:** 2026-12-08 (Asia/Kolkata)  
**Outcome:** Blocked before import. No company-database write was attempted.  
**Scale decision:** Not safe to scale.

## Executive result

The FundFlow archive contains a well-covered representative fund: Vanguard 500 Index Fund — Admiral Shares (VFIAX), SEC class `C000007774`, series `S000002839`. The archived source record has 22 NAV observations, 520 SEC N-PORT holdings, and 13 profile snapshots. No duplicate NAV keys (`valuation_date`, `currency`) or holding keys (`reporting_date`, `holding_index`) were found in those source rows.

The exact SEC class already exists in the **local Engine V2 development database**. That local copy has newer records than the FundFlow archive. This is useful matching evidence, but it is not proof about the company database.

The configured hosted Engine API cannot complete the pilot as it stands: unauthenticated detail and series reads respond `400 No token provided`; the deployed `/profile` and `/nav` routes respond `404 Route not found`. The checked-in Engine V2 source has those read routes, but it has no per-fund FundFlow import endpoint. Its admin write routes queue broad SEC or issuer refreshes. Running those routes would not be a safe substitute for a one-fund migration. No import/write request was sent, so hosted persistence and Zinni display remain unverified.

## Selected source record

The source evidence is from `FundFlow_database_dump.dump`, an archive created 2026-11-05. The live FundFlow database configured in this workspace was not reachable at its local connection address, so these figures describe the archive, not a live source query.

| Field | FundFlow archive value |
|---|---|
| FundFlow internal ID | `249237` |
| Native source ID | `C000007774` |
| Name | Vanguard 500 Index Fund — Admiral Shares |
| Ticker | `VFIAX` |
| ISIN | `US9229087104` |
| SEC CIK | `0000036405` |
| SEC series ID | `S000002839` |
| Domicile / currency | US / USD |
| Inception date | 2000-11-13 |
| Status | Registered |
| NAV rows | 22, 2026-09-25 through 2026-10-30 |
| N-PORT holdings | 520, report date 2026-06-30, accession `0000036405-26-000473` |
| Profile snapshots | 13 across 7 datasets |
| Holding metrics | 0 |
| Duplicate NAV date/currency keys | 0 |
| Duplicate holding report/index keys | 0 |

The profile snapshot datasets are `aum_history` (2), `expense_ratio_history` (2), `identifiers` (1), `performance` (3), `risk` (1), `summary` (3), and `yields` (1). Identifier snapshot payloads include `ticker`, `isin`, `cusip`, `share_class`, and SEC cross-check fields. The archive query did not establish a usable CUSIP value; do not treat the presence of the JSON key as proof that a CUSIP is populated. There is no separate distribution-history table in this FundFlow schema. Summary metadata includes distribution schedule and dividend yield, which are not distribution events.

## Match and destination evidence

The local Engine V2 database has a row with the exact native SEC class ID `C000007774`, ticker VFIAX, and the same fund name. Its associated SEC series is `S000002839`. Therefore, the pilot must match by exact SEC class ID and series ID and must not create a second fund based on a name or ticker match.

Local Engine V2 counts for this match are:

| Dataset | Local Engine V2 development database |
|---|---:|
| NAV observations | 269, 2025-11-10 through 2026-12-04 |
| Latest N-PORT report | 520 rows, report date 2026-06-30 |
| Identifiers | 4 |
| Profile snapshots | 61 |
| Dedicated class-return rows | 0 |
| Dedicated class-fee rows | 0 |

These are read-only observations of the local development database (`nivesh-db`); they are not company-hosted API verification. The local target data is already newer than the source archive for NAV and holds the same count for the latest holdings report. Any eventual import needs a source-precedence/merge rule that preserves newer destination observations and does not blindly overwrite them.

## Data flow and current API support

### FundFlow source model

The archive schema stores master data in `funds`, NAV in `nav_observations`, N-PORT items in `portfolio_holdings`, filed profile facts in `fund_profile_snapshots`, and optional holding metrics in `holding_metrics`. Holdings carry a report date, accession, item index, security identifiers, quantity, value, weight, and SEC N-PORT attributes such as asset category and investment country. The archive has no standalone historical distribution table or `fund_identifiers` table; identifiers are embedded in profile snapshots and master fields.

### Engine V2 checked-in contracts

The checked-in Engine V2 source exposes authenticated reads under `/api/v2/global_funds/us`:

- `GET /:classIdOrTicker` for fund detail;
- `GET /:classIdOrTicker/profile` for the assembled profile;
- `GET /:classIdOrTicker/nav` for NAV observations;
- `GET /:seriesId/holdings` and `GET /:seriesId/history` for N-PORT holdings and series history;
- `GET /:classIdOrTicker/portfolio-holdings` for N-MFP money-market holdings.

The admin-only write routes in `src/modules/global_fund_us_import/global_fund_us_import.routes.ts` queue N-PORT, N-CEN, prospectus risk/return, N-CSR/TSR, N-MFP, issuer NAV, filing-status, and related SEC refresh jobs. They do not accept a FundFlow fund payload or perform an isolated, per-fund FundFlow migration. Do not run them as part of this pilot without an explicit one-fund-safe job contract.

The checked-in profile schema stores NAV in `global_fund_nav_observation`, N-PORT items in `global_fund_holding`, reports in `global_fund_holding_report`, and profile facts in `global_fund_profile_snapshot`. Class fees and returns have dedicated tables, but a FundFlow-to-Engine write contract is absent. Fund identity should use SEC class ID for the share class and SEC series ID for series-level filings/holdings; ticker and name alone are not safe keys.

### Hosted API probe

Read-only requests were sent to the configured API host `https://app2.mfapis.club` without credentials:

| Route | Result |
|---|---|
| `GET /api/v2/global_funds/us` | `400`, `No token provided` |
| `GET /api/v2/global_funds/us/C000007774` | `400`, `No token provided` |
| `GET /api/v2/global_funds/us/S000002839/holdings?limit=5` | `400`, `No token provided` |
| `GET /api/v2/global_funds/us/S000002839/history` | `400`, `No token provided` |
| `GET /api/v2/global_funds/us/C000007774/profile` | `404`, `Route not found` |
| `GET /api/v2/global_funds/us/C000007774/nav?limit=5` | `404`, `Route not found` |

The unauthenticated responses do not verify any hosted fund or persistence data. The 404s indicate the configured deployed host does not currently expose the profile and NAV routes used by the checked-in code; confirm the deployment/revision with the backend team.

## Field-level mapping

| FundFlow source | Engine V2 destination/read contract | Zinni consumer / limitation |
|---|---|---|
| `funds.name`, `legal_name`, `domicile_country`, `currency`, `provider`, `manager`, `administrator`, `category`, `fund_type`, `status`, `inception_date`, `net_assets`, `net_assets_date`, `official_url` | `global_fund` master; returned as `UsFund` detail/profile identity | Fund detail and `ProfileIdentityCard` / `ProfileSummaryCard`. No FundFlow import write route exists. |
| `source_fund_id` (`C000007774`), `sec_series_id` (`S000002839`), `ticker`, `isin`, `sec_cik`; identifier snapshot (`cusip`, `isin`, `ticker`, `share_class`, evidence) | `global_fund.source_fund_id`; `global_fund_identifier`; API `class_id`, `series_id`, `ticker`, `isin`, registrant CIK, listing/source fields | Identity section. CUSIP must remain absent if no verified value exists. Existing exact class must be matched. |
| `nav_observations.valuation_date`, `nav`, `currency`, `source_id`, `source_url` | `global_fund_nav_observation`; `GET /:classIdOrTicker/nav` | Latest NAV and history chart. Hosted NAV route is currently 404. |
| `portfolio_holdings.reporting_date`, `accession_number`, `holding_index`, security identifiers, `quantity`, `market_value`, `market_value_currency`, `portfolio_weight`, N-PORT attributes | `global_fund_holding` linked by SEC series and `global_fund_holding_report` | `GET /:seriesId/holdings`; Zinni holdings table. Source count is 520. |
| Holding `asset_category`, `investment_country` and weights | Engine holding fields support the filed asset category and country | Zinni profile composition currently exposes asset allocation and sector allocation, but the API profile type has no geographic-allocation section. No geographic display is verified. |
| `fund_profile_snapshots` dataset `summary` | `global_fund_profile_snapshot`; assembled API profile identity/summary | Summary card; source/date provenance is available in the profile response contract. |
| Dataset `performance` (3 snapshots), `yields` (1) | Profile snapshots and supported profile performance/yield values; dedicated class-return table is distinct | `ProfilePerformanceCard` consumes trailing returns, quarterly extremes, and index tracking. No isolated FundFlow write contract; preserve period, basis, unit, report date, and provenance. |
| Dataset `risk` (1 snapshot) | Profile snapshot and supported risk metrics | `ProfileRiskCard`. Values should only be shown when supported and present. |
| Dataset `expense_ratio_history` (2 snapshots) | `global_fund_class_fees`/profile snapshot fee facts | Purchase/pricing and summary cards. Dedicated local class-fee table had no rows for this class; profile snapshot support is separate. |
| NAV observations and dataset `aum_history` (2) | NAV table and profile snapshot/AUM history | Purchase pricing and `ProfileAumCard`; amounts need currency, basis, and as-of date. |
| Dataset `identifiers` (1), with reported source/evidence fields | `global_fund_identifier` and profile snapshot | Identity card and provenance. Never promote an unverified or blank CUSIP. |
| Holdings and SEC category/country facts | Engine data can support filed asset and geographic facts; Zinni profile `composition` has asset and sector allocation only | No geographic-allocation component in the current `UsFundProfile` type. Sector needs an actually supported issuer/holding classification; it must not be invented from the fund name. |
| `distribution_schedule`, `dividend_yield` in summary; no event history | Summary/profile snapshot only; no distribution-history import/read contract identified | No distribution-history section/data contract. Display only supported summary metadata; event counts are zero/not available. |
| Source IDs, snapshot key, source URL, report date, retrieved timestamp, accession | Profile snapshot provenance and report/filing fields | Dataset/source sections show stored source snapshots and dates. Preserve these for traceability. |

## Zinni page inspection

The checked-in page `app/dashboard/global-funds/us/[key]/page.tsx` calls `fetchUsFundProfile(key)` and `fetchUsFund(key)`. The service maps these to `GET /api/v2/global_funds/us/:key/profile` and `GET /api/v2/global_funds/us/:key`. It also calls NAV, N-PORT holdings, and series-history routes for the corresponding views.

The page has sections for identity, summary, performance, risk, purchase/pricing, composition (asset and sector allocation), AUM history, filed statements, datasets, and completeness. It does not define a geographic-allocation or historical-distributions section in the current profile type. The browser session had no open Zinni tab, and no deployed Zinni site origin is configured in this checkout, so no live fund profile could be opened. No section is marked visible based on local code or local database state alone.

## Pilot reconciliation

“Imported” is zero because this run deliberately stopped before writes: the required per-fund Engine API operation is missing from the deployed host, and the existing admin jobs are broader than the one-fund scope. “Verified in API” and “Visible in Zinni” are unverified, not zero-record claims about the company database.

| Dataset | FundFlow source | Imported by this pilot | Verified in hosted API | Visible in Zinni |
|---|---:|---:|---|---|
| Fund profile/master | 1 fund; 13 profile snapshots | 0 | No; read requires token and deployed profile route is 404 | Not verified |
| NAV records | 22 | 0 | No; deployed NAV route is 404 | Not verified |
| Holdings | 520 | 0 | No; series endpoint requires token | Not verified |
| Returns/performance | 3 `performance` snapshots | 0 | No; authenticated profile read unavailable | Not verified |
| Risk metrics | 1 `risk` snapshot | 0 | No; authenticated profile read unavailable | Not verified |
| Other metadata | 2 AUM, 2 expense, 1 identifiers, 3 summary, 1 yields snapshots | 0 | No; authenticated profile read unavailable | Not verified |

**Duplicates:** 0 duplicate source NAV keys and 0 duplicate source holding report/index keys. Destination duplicate detection cannot be confirmed for the company database.  
**Failed import records:** 0 attempted; the import was not started.  
**API errors:** unauthenticated reads returned `400 No token provided`; profile and NAV routes returned `404 Route not found`.  
**Frontend issues:** geographic allocation and distribution history are not represented in the current Zinni profile contract; live rendering was not checked.  
**Code/data changes:** none to the three repositories and none to the company database. The archive was restored temporarily into a separately named local audit database for read-only inspection and then that temporary database and copied dump were removed.

## Readiness and required next steps

This pilot is **not successful** under the stated acceptance criteria and migration is **not safe to scale**. The source selection and class/series match are supported; import, hosted persistence, API reconciliation, and live Zinni display have not been proven.

Before retrying this one-fund pilot:

1. Engine V2/backend team must provide and deploy an authenticated, idempotent, per-fund import contract for FundFlow master data, NAV, N-PORT holdings, and supported profile snapshots. It must match on SEC class ID and series ID, preserve newer destination data, retain source/accession/report-date provenance, reject invalid values, and return per-record results. Existing broad admin SEC jobs are not that contract.
2. Deploy and verify the Engine V2 revision that exposes the profile and NAV read routes consumed by the checked-in Zinni app.
3. Provide an authorized Engine API bearer token or signed-in user session for read-after-write verification and the deployed Zinni app URL/session for UI verification. Local Engine V2 authentication configuration exists, but it is not a hosted API bearer token; no token was derived or minted from local signing secrets.
4. Re-run source extraction against the current FundFlow database (the available archive is dated 2026-11-05), validate all payloads, import only this matched fund, and reconcile each destination count and reporting date through authenticated API reads.
5. Open the exact VFIAX profile in Zinni and verify each supported section. Address geographic allocation or distribution history only if the API contract is extended with valid source-backed fields.
6. Re-run the same pilot to prove idempotence and zero duplicates. Stop for the user's explicit approval before any full U.S. fund migration.

No full migration was started.
