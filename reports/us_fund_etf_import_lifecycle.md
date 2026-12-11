# U.S. Mutual Fund and ETF Import Lifecycle

Scope: the 39,139-record U.S.-domiciled universe in the existing FundFlow audit, including ETFs. Re-run the universe query before treating 39,139 as the current denominator.

## Current progress

| Stage | Status | Evidence / completion rule |
| --- | --- | --- |
| 1. Lock universe and audit field gaps | Baseline recorded; refresh needed | Audits dated 2026-11-19 and 2026-11-23 report 39,139 records. Re-run against the target database before backfill. |
| 2. Map fields to official sources | Baseline mapped | SEC RR/N-1A, N-PORT, N-CEN, N-CSR/TSR, and official fund/ETF issuer NAV publications are documented in the ETL. No third-party market-data source is allowed for this import. |
| 3. Improve source importers | In progress | N-PORT U.S.-domicile filter is implemented locally. Official-only NAV copy mode, safe SEC filing enrichment, and Zinni field mapping are being worked. Engine V2 issuer-NAV insert counts are available locally. |
| 4. Backfill and refresh target data | Not yet verified | Complete only after a dated run report records eligible, inserted, updated, unchanged, rejected, and failed rows for every source. |
| 5. Reconcile coverage and provenance | Not yet verified | Re-run field, NAV, and holdings audits; inspect source, filing/valuation date, and fund/ETF mapping for each populated value. |
| 6. Display in Zinni US Funds & ETF | In progress | Confirm API fields render for both mutual funds and ETFs; missing official values remain explicitly unavailable. |
| 7. Schedule ongoing refresh | Not yet verified | Record schedule, last successful run, latest source date, lag, and alert state per source. |

## Coverage dashboard

Report these measures separately; do not collapse NAV, holdings, and profile completeness into one average.

| Data group | Progress measure | Baseline (dated, not live) |
| --- | --- | --- |
| Universe | Current distinct U.S. fund/class records; ETF count and ETF flag coverage | 39,139 U.S.-domiciled records in the November 2026 audit; refresh required |
| Profile fields | For each field: official-source-eligible records, populated records, remaining eligible gaps, and coverage percentage | The November 23 gap report lists ticker, ISIN, category, inception date, manager, administrator, and net assets |
| NAV history | Eligible funds with at least one official NAV; NAV observations; most recent valuation date; stale/missing funds | The November 19 audit reported 25,675 funds with NAV and 598,100 observations |
| Portfolio holdings | Eligible funds with a matched N-PORT filing; filing periods, holding rows, latest report date, unmatched filings | The November 19 audit reported 33,372 funds and 14,544,797 positions |
| Run health | Per source: fetched, parsed, matched, inserted, updated, unchanged, rejected, failed; duration and last success | Capture on every import run |

For fields with an official source, calculate `coverage = populated records / records with an available official value`. Keep records with no filing/publication outside that field's eligible denominator and show them separately. Never fill unsupported values with guesses; category is not universally supplied by an official source.

## Lifecycle gates

1. **Inventory:** refresh the 39,139-style universe count, preserve ETF records, and snapshot field gaps.
2. **Source mapping:** document the official dataset/page, identifier key, source date, update cadence, and null/withdrawal behavior for every field.
3. **Extract and parse:** fetch SEC or issuer publications with source URL, accession/publication ID, and as-of date retained.
4. **Match and stage:** match using SEC CIK/series/class IDs and validated identifiers; quarantine ambiguous or unmatched rows for review.
5. **Load idempotently:** upsert by stable fund/class key and source period; do not replace a valid value with null or an older observation.
6. **Reconcile:** compare source rows to matched, accepted, and persisted rows; generate per-field and per-ETF coverage deltas.
7. **Serve and display:** verify Engine V2 response fields and Zinni US Funds & ETF UI against the stored row and provenance.
8. **Refresh and alert:** rerun on the source cadence, alert on failed/stale feeds or sudden coverage drops, and keep dated run history.

## Official-source boundaries

- SEC N-1A Risk/Return Summary data: class-level prospectus fields such as ticker and inception date where disclosed.
- SEC Form N-PORT: reported portfolio holdings, metrics, identifiers, and report periods.
- SEC Form N-CEN: fund/ETF type indicators and registrant/adviser/administrator fields where reported.
- SEC Form N-CSR/N-CSRS Tailored Shareholder Reports: reported ticker, inception, fees, return, and sector data where present.
- Fund/ETF issuer websites: official NAV history and product/profile fields when the issuer publishes them. Store issuer identity, page or file URL, and observation/as-of date.

## Audit references

- `reports/us_fund_coverage_audit.md` (snapshot dated 2026-11-19)
- `reports/us_field_gaps_summary.md` and `reports/us_field_gaps.csv` (snapshot dated 2026-11-23)

These are historical snapshots. Rebuild them after the next successful target-database import before reporting current progress.

## Active workstreams and progress signals

| Workstream | Repository | Current state | Progress signal / completion check |
| --- | --- | --- | --- |
| SEC N-PORT holdings | `mf-scrapper` | Local change filters SEC series to U.S.-domiciled fund records; ETFs remain in that set | `series_matched / series_wanted`; imported/replaced holding rows; coverage by fund type |
| NAV history | `mf-scrapper` + `mf-engine-v2` | Existing FundFlow NAV copy can include non-official sources. Add an explicit official-only option before running it; issuer adapters return inserted NAV row counts in Engine V2 | Per issuer: eligible candidates, requests, funds with NAV, returned rows, inserted rows, errors; report excluded non-official rows |
| SEC profile enrichment | `mf-scrapper` | Existing SEC connector creates SEC master records, so enrichment must update via verified series/class IDs or use filing snapshots; inserting a new fund source would create duplicates | Filing records fetched/parsed, unique class/series matches, ambiguous/unmatched, fields updated per field, no-op rows |
| Engine V2 persistence/API | `mf-engine-v2` | Import/profile and issuer NAV paths exist; NAV service has a local `navRowsInserted` counter change | Eligible/matched/upserted rows, inserted NAV rows, API response coverage for each profile field |
| Zinni display | `zinni-app` | US Funds & ETF pages exist; field mapping audit is in progress | API fields present vs rendered, separated for ETF and mutual fund records |

Changes listed as local are not yet represented in refreshed database coverage. No overall completion percentage is reported until the live U.S. universe, eligible-source denominators, and post-import counts are regenerated.

## Progress update — 2026-12-05

- **No new data backfill was run in this update.** Current completion remains unmeasured against a live destination database.
- The cached official SEC November 2026 RR archive parses to **1,013 distinct class-level inception facts**. This is a source-row count, not a count of matched U.S. funds; the local dry-run could not reach its configured database (`localhost:5432/nivesh-db`, password authentication failed), so unique matches and fillable gaps are still unknown.
- The N-PORT loader now limits its target series to funds with `domicile_country='US'`; use its `series_matched / series_wanted` output and holdings-row counts to measure the import. This local change still needs review and a PR update.
- The FundFlow transfer tool now has an opt-in NAV-only allowlist for SEC N-MFP and named issuer sources. It reports copied and excluded NAV rows by `source_id`; it deliberately excludes Yahoo, Nasdaq exchange prices, and unattributed rows. This option filters NAV only. Do not treat it as making the full FundFlow copy official-only: profile snapshots, holdings, and metrics need separate source policies.
- Engine V2's issuer NAV path reports requested funds, funds returning NAV, fetched NAV points, and inserted NAV rows. The local progress-counter change needs review and a PR update.
- Zinni detail wiring includes ETF classification, manager/administrator, profile, NAV history, net assets, holdings, and filing data. Its list currently omits administrator and has limited field-level source attribution. This UI evidence does not establish that the API/database has populated the fields.
- SEC RR/N-CEN/N-CSR enrichment still needs a safe deterministic join to existing fund/class records; the existing SEC master loader must not be reused as a second fund-source insert because that would create duplicate masters.
