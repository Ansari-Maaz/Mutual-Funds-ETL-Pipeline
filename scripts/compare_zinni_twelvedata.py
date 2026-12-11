"""Read-only comparison of Zinni US fund records with Twelve Data.

The script reads the authenticated Zinni US Funds API and compares the returned
directory fields and latest dated NAV with Twelve Data's standard fund/ETF
directory and daily time-series endpoints. It never writes vendor data back to
Zinni. The premium Twelve Data full-data and composition endpoints are not used.

Credentials are read from ZINNI_API_ACCESS_TOKEN and TWELVE_DATA_API_KEY. The
Twelve Data key may also be provided as TD_KEY. If absent, each is requested
through hidden terminal input.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import getpass
import json
import logging
import math
import os
from pathlib import Path
import random
import re
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
TD_API = "https://api.twelvedata.com"
LOG = logging.getLogger("zinni.twelvedata")
ACCESS_SENTINELS = {"request_access_via_add_ons", "request_access_via_addon", "not_available"}
COUNTRY_ALIASES = {"US": "UNITED STATES", "USA": "UNITED STATES", "GB": "UNITED KINGDOM", "UK": "UNITED KINGDOM"}

# Load only local configuration files; never print their contents.
load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / "zinni-app" / ".env.local")


def _credential(name: str, aliases: tuple[str, ...] = ()) -> str:
    value = next((os.getenv(key, "").strip() for key in (name, *aliases) if os.getenv(key, "").strip()), "")
    if not value:
        value = getpass.getpass(f"{name} (hidden input): ").strip()
    if not value:
        raise RuntimeError(f"A credential is required via {name} or hidden terminal input.")
    return value


def _safe_error(error: Exception, secrets: tuple[str, ...] = ()) -> str:
    message = str(error)
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[REDACTED]")
    # Twelve Data puts its key in the query string; never serialize request URLs.
    message = re.sub(r"https?://\S+", "[request URL redacted]", message)
    return f"{type(error).__name__}: {message}"


def _number(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value)) if value is not None and not isinstance(value, bool) else None
    except (InvalidOperation, ValueError):
        return None


def _canonical(value: Any) -> str | None:
    if value is None:
        return None
    return re.sub(r"[^A-Z0-9]", "", str(value).upper())


def _country(value: Any) -> str | None:
    raw = str(value).strip().upper() if value is not None else ""
    return COUNTRY_ALIASES.get(raw, raw) or None


def compare_field(field: str, zinni: Any, twelve_data: Any, rule: str = "text") -> dict[str, Any]:
    if isinstance(twelve_data, str) and twelve_data.strip().lower() in ACCESS_SENTINELS:
        status = "unavailable_to_twelvedata_subscription"
    elif zinni is None and twelve_data is None:
        status = "unavailable_from_both"
    elif zinni is None:
        status = "missing_in_zinni"
    elif twelve_data is None:
        status = "missing_in_twelvedata"
    elif rule == "numeric":
        left, right = _number(zinni), _number(twelve_data)
        status = "match" if left is not None and right is not None and left == right else "mismatch"
        result: dict[str, Any] = {"field": field, "status": status, "zinni": zinni, "twelve_data": twelve_data}
        if left is not None and right is not None:
            result["difference_zinni_minus_twelvedata"] = str(left - right)
            result["nearest_cent_match"] = left.quantize(Decimal("0.01")) == right.quantize(Decimal("0.01"))
        return result
    else:
        if rule == "country":
            equal = _country(zinni) == _country(twelve_data)
        else:
            equal = _canonical(zinni) == _canonical(twelve_data)
        status = "match" if equal else "mismatch"
    return {"field": field, "status": status, "zinni": zinni, "twelve_data": twelve_data}


def _zinni_get(client: httpx.Client, url: str, token_state: dict[str, str], params: dict[str, Any]) -> dict[str, Any]:
    token = token_state["token"]
    headers = {
        "access-token": token,
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    if token_state.get("refresh_token"):
        headers["refresh-token"] = token_state["refresh_token"]
    response = client.get(url, params=params, headers=headers)
    rotated = response.headers.get("access-token")
    if rotated:
        token_state["token"] = rotated
    if response.is_error:
        raise RuntimeError(f"Zinni API returned HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as error:
        raise RuntimeError("Zinni API returned a non-JSON response") from error
    if not isinstance(payload, dict) or payload.get("success") is False:
        message = payload.get("message") if isinstance(payload, dict) else None
        raise RuntimeError(f"Zinni API error: {message or 'unexpected response'}")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("Zinni API response did not include an object data payload")
    return data


def _td_call(client: httpx.Client, endpoint: str, params: dict[str, Any], key: str,
             *, min_interval: float, state: dict[str, float]) -> dict[str, Any]:
    elapsed = time.monotonic() - state["last_request"] if state["last_request"] else min_interval
    if elapsed < min_interval:
        time.sleep(min_interval - elapsed)
    response = client.get(f"{TD_API}/{endpoint}", params={**params, "apikey": key})
    state["last_request"] = time.monotonic()
    if response.is_error:
        raise RuntimeError(f"HTTP {response.status_code} from Twelve Data endpoint {endpoint}")
    try:
        payload = response.json()
    except ValueError as error:
        raise RuntimeError(f"Non-JSON response from Twelve Data endpoint {endpoint}") from error
    if not isinstance(payload, dict):
        raise RuntimeError(f"Unexpected response from Twelve Data endpoint {endpoint}")
    if payload.get("status") == "error" or payload.get("code"):
        raise RuntimeError(f"Twelve Data error from {endpoint}: {payload.get('message') or payload.get('code')}")
    return payload


def _td_call_retry(client: httpx.Client, endpoint: str, params: dict[str, Any], key: str,
                   *, min_interval: float, state: dict[str, float], max_retries: int = 3) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            return _td_call(client, endpoint, params, key, min_interval=min_interval, state=state)
        except RuntimeError as error:
            if "HTTP 429" not in str(error) or attempt >= max_retries:
                raise
            delay = (5, 15, 30)[attempt]
            LOG.warning("Twelve Data rate limit on %s; retrying in %ss (%s/%s)", endpoint, delay, attempt + 1, max_retries)
            time.sleep(delay)
    raise RuntimeError(f"Retry limit reached for Twelve Data endpoint {endpoint}")


def _page_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/api/v2/global_funds/us"


def _unique_ticker_funds(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_ticker: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        ticker = str(row.get("ticker") or (row.get("listing") or {}).get("symbol") or "").strip().upper()
        if ticker and re.fullmatch(r"[A-Z0-9./-]{1,15}", ticker):
            by_ticker.setdefault(ticker, []).append(row)
    # Do not compare a symbol if the Zinni sample contains multiple share classes
    # with that ticker. It is safer to omit an ambiguous identity than guess.
    return [items[0] for items in by_ticker.values() if len(items) == 1]


def select_zinni_funds(client: httpx.Client, token_state: dict[str, str], base_url: str,
                       fund_kind: str, sample_size: int, seed: int, page_size: int = 200) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = _page_url(base_url)
    filters: dict[str, Any] = {"limit": page_size, "page": 1}
    if fund_kind != "all":
        filters["is_etf"] = "true" if fund_kind == "etf" else "false"
    first = _zinni_get(client, url, token_state, filters)
    first_rows = first.get("list") or []
    total = int(first.get("total") or len(first_rows))
    page_count = max(1, math.ceil(total / page_size))
    if total < sample_size:
        raise ValueError(f"Zinni returned only {total} records for {fund_kind}; requested {sample_size}.")

    rng = random.Random(seed)
    target_pages = min(page_count, max(4, math.ceil(sample_size / page_size) * 3))
    pages = set(rng.sample(range(1, page_count + 1), target_pages))
    pages.add(1)
    fetched: dict[int, list[dict[str, Any]]] = {1: first_rows}
    for page in sorted(pages - {1}):
        params = {**filters, "page": page}
        fetched[page] = _zinni_get(client, url, token_state, params).get("list") or []

    candidates = _unique_ticker_funds([row for batch in fetched.values() for row in batch])
    remaining_pages = [page for page in range(1, page_count + 1) if page not in fetched]
    rng.shuffle(remaining_pages)
    while len(candidates) < sample_size and remaining_pages:
        page = remaining_pages.pop()
        fetched[page] = _zinni_get(client, url, token_state, {**filters, "page": page}).get("list") or []
        candidates = _unique_ticker_funds([row for batch in fetched.values() for row in batch])
    if len(candidates) < sample_size:
        raise ValueError(f"Found only {len(candidates)} uniquely tickered Zinni records; need {sample_size}.")
    selected = rng.sample(candidates, sample_size)
    return selected, {"zinni_total": total, "pages_read": sorted(fetched), "page_size": page_size,
                      "eligible_unique_tickers_in_sampled_pages": len(candidates), "selection_seed": seed}


def _directory_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    result = payload.get("result") or {}
    rows = result.get("list", []) if isinstance(result, dict) else []
    return rows if isinstance(rows, list) else []


def _run_one(client: httpx.Client, td_key: str, rate_state: dict[str, float], min_interval: float,
             fund: dict[str, Any], fund_kind: str) -> dict[str, Any]:
    ticker = str(fund.get("ticker") or (fund.get("listing") or {}).get("symbol") or "").strip().upper()
    is_etf = bool(fund.get("is_etf"))
    nav = fund.get("nav") or {}
    nav_date = nav.get("date")
    row: dict[str, Any] = {
        "ticker": ticker,
        "class_id": fund.get("class_id"),
        "fund_id": fund.get("fund_id"),
        "name": fund.get("name"),
        "is_etf": is_etf,
        "nav": nav,
        "expense_ratio_net_pct": fund.get("expense_ratio_net_pct"),
        "turnover_rate_pct": fund.get("turnover_rate_pct"),
        "source": fund.get("source"),
        "comparisons": [],
        "coverage": {},
        "endpoint_errors": [],
    }
    directory_endpoint = "etfs/list" if is_etf else "funds"
    try:
        directory = _td_call_retry(client, directory_endpoint, {"symbol": ticker}, td_key,
                                   min_interval=min_interval, state=rate_state)
        match = next((item for item in _directory_rows(directory)
                      if str(item.get("symbol", "")).strip().upper() == ticker), None)
        if match is None:
            row["coverage"]["directory"] = "no_exact_ticker_match"
        else:
            row["coverage"]["directory"] = "exact_ticker_match"
            zinni_country = "United States"
            metadata_map = (
                ("symbol", ticker, "text"),
                ("name", fund.get("name"), "text"),
                ("country", zinni_country, "country"),
                ("currency", fund.get("currency"), "text"),
                ("type", "ETF" if is_etf else "Mutual Fund", "text"),
                ("isin", fund.get("isin"), "text"),
            )
            for field, zinni_value, rule in metadata_map:
                td_value = match.get(field)
                if is_etf and field == "isin" and field not in match:
                    row["comparisons"].append({"field": f"directory.{field}",
                        "status": "unavailable_to_twelvedata_subscription", "zinni": zinni_value,
                        "twelve_data": None, "note": "The ETF directory response did not include this field."})
                else:
                    row["comparisons"].append(compare_field(f"directory.{field}", zinni_value, td_value, rule))
    except Exception as error:
        row["endpoint_errors"].append({"endpoint": directory_endpoint, "error": _safe_error(error, (td_key,))})

    if nav_date:
        try:
            series = _td_call_retry(client, "time_series", {"symbol": ticker, "interval": "1day",
                "date": nav_date, "outputsize": "1"}, td_key, min_interval=min_interval, state=rate_state)
            values = series.get("values") or []
            observed = next((value for value in values if value.get("datetime") == nav_date), None)
            row["coverage"]["time_series"] = "dated_value_returned" if observed else "no_value_for_zinni_nav_date"
            meta = series.get("meta") or {}
            row["comparisons"].append(compare_field("time_series.meta.currency", nav.get("currency") or fund.get("currency"), meta.get("currency")))
            if is_etf:
                row["etf_market_price_vs_nav"] = {
                    "status": "display_only_different_measure",
                    "zinni_nav": nav.get("value"),
                    "zinni_nav_date": nav_date,
                    "twelve_data_market_close": observed.get("close") if observed else None,
                    "note": "ETF market close is not the same measure as NAV; values are shown side by side, not graded as a match.",
                }
            else:
                row["comparisons"].append(compare_field("time_series.values.datetime", nav_date,
                    observed.get("datetime") if observed else None))
                row["comparisons"].append(compare_field("time_series.values.close_vs_zinni_nav",
                    nav.get("value"), observed.get("close") if observed else None, "numeric"))
        except Exception as error:
            row["endpoint_errors"].append({"endpoint": "time_series", "error": _safe_error(error, (td_key,))})
    else:
        row["coverage"]["time_series"] = "zinni_nav_date_unavailable"
    return row


def run(args: argparse.Namespace) -> dict[str, Any]:
    token = _credential("ZINNI_API_ACCESS_TOKEN")
    td_key = _credential("TWELVE_DATA_API_KEY", ("TD_KEY",))
    base_url = args.api_base_url.rstrip("/")
    if urlparse(base_url).scheme != "https" and urlparse(base_url).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Zinni API base URL must use HTTPS unless it points to localhost.")
    token_state = {"token": token, "refresh_token": os.getenv("ZINNI_API_REFRESH_TOKEN", "").strip()}
    with httpx.Client(timeout=httpx.Timeout(30), limits=httpx.Limits(max_connections=2), follow_redirects=True) as zinni_client:
        funds, selection = select_zinni_funds(zinni_client, token_state, base_url,
            args.fund_kind, args.sample_size, args.seed)
    priced_count = sum(bool((fund.get("nav") or {}).get("date")) for fund in funds)
    estimate = len(funds) + priced_count
    if estimate > args.max_credits:
        raise ValueError(f"Estimated {estimate} Twelve Data credits exceeds --max-credits={args.max_credits}; reduce sample size or explicitly raise the cap.")

    results = []
    rate_state = {"last_request": 0.0}
    with httpx.Client(timeout=httpx.Timeout(30), limits=httpx.Limits(max_connections=1), follow_redirects=True) as td_client:
        for index, fund in enumerate(funds, 1):
            ticker = str(fund.get("ticker") or (fund.get("listing") or {}).get("symbol") or "").upper()
            LOG.info("Comparing %s (%s/%s)", ticker, index, len(funds))
            results.append(_run_one(td_client, td_key, rate_state, args.interval_seconds, fund, args.fund_kind))

    comparisons = [item for row in results for item in row["comparisons"]]
    price_rows = [next((item for item in row["comparisons"] if item["field"] == "time_series.values.close_vs_zinni_nav"), None) for row in results]
    price_rows = [item for item in price_rows if item is not None and item.get("zinni") is not None and item.get("twelve_data") is not None]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "Zinni authenticated US Funds API",
        "api_base_url": base_url,
        "fund_kind": args.fund_kind,
        "sample_size": len(results),
        "selection": selection,
        "estimated_twelve_data_credits": estimate,
        "credit_note": "One standard directory call per symbol plus one standard daily time-series call when Zinni has a NAV date. Premium full-data and composition endpoints were not called.",
        "scope_note": "Read-only comparison. Zinni records and Twelve Data responses are stored only in these report files; no values are written to either product.",
        "funds": results,
        "totals": {
            "requested_funds": len(results),
            "exact_twelve_data_directory_matches": sum(row["coverage"].get("directory") == "exact_ticker_match" for row in results),
            "no_exact_twelve_data_ticker_match": sum(row["coverage"].get("directory") == "no_exact_ticker_match" for row in results),
            "dated_nav_price_pairs": len(price_rows),
            "exact_nav_price_matches": sum(row["status"] == "match" for row in price_rows),
            "nearest_cent_nav_price_matches": sum(row.get("nearest_cent_match") is True for row in price_rows),
            "nav_price_mismatches": sum(row["status"] == "mismatch" for row in price_rows),
            "endpoint_errors": sum(len(row["endpoint_errors"]) for row in results),
            "unavailable_identifier_fields": sum(item["status"] == "unavailable_to_twelvedata_subscription" for item in comparisons),
        },
    }
    return report


def write_reports(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    date_stamp = datetime.now().date().isoformat()
    stem = f"zinni_twelvedata_{report['fund_kind']}_{report['sample_size']}_{date_stamp}"
    json_path = output_dir / f"{stem}.json"
    md_path = output_dir / f"{stem}.md"
    tickers_path = output_dir / f"{stem}_tickers.txt"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tickers_path.write_text("\n".join(row["ticker"] for row in report["funds"]) + "\n", encoding="utf-8")

    totals = report["totals"]
    price_table = []
    for row in report["funds"]:
        price = next((item for item in row["comparisons"] if item["field"] == "time_series.values.close_vs_zinni_nav"), {})
        zinni_nav = row.get("nav") or {}
        market_note = row.get("etf_market_price_vs_nav") or {}
        close = market_note.get("twelve_data_market_close") if market_note else price.get("twelve_data")
        status = market_note.get("status") if market_note else price.get("status", "not_compared")
        safe_name = str(row.get("name") or "").replace("|", "\\|")
        price_table.append(f"| {row['ticker']} | {row.get('class_id') or ''} | {safe_name} | {zinni_nav.get('date') or ''} | {zinni_nav.get('value') if zinni_nav.get('value') is not None else ''} | {close if close is not None else ''} | {price.get('difference_zinni_minus_twelvedata','')} | {status} |")
    text = [
        f"# Zinni AI vs Twelve Data — {report['fund_kind']} sample ({report['sample_size']} funds)", "",
        f"Generated: {report['generated_at']}", "",
        "## Method", "",
        "- Funds were read from Zinni's authenticated `/api/v2/global_funds/us` endpoint and sampled from random pages using the recorded seed. Exact tickers were matched to Twelve Data directory symbols.",
        "- Zinni's latest NAV date was used per fund for the daily time-series lookup. NAV comparisons are date-aligned per record; dates can differ across funds.",
        "- This run uses standard Twelve Data directory and daily time-series endpoints only. It does not call premium full-data or composition endpoints, and it does not write data to Zinni or Twelve Data.",
        "- Fund NAV and ETF market close are different measures. For ETF rows, the values are shown side by side and are not graded as a match.", "",
        "## Summary", "",
        f"- Funds selected: {totals['requested_funds']}; exact Twelve Data directory matches: {totals['exact_twelve_data_directory_matches']}; no exact ticker match: {totals['no_exact_twelve_data_ticker_match']}.",
        f"- Same-date mutual-fund NAV price pairs: {totals['dated_nav_price_pairs']}; exact matches: {totals['exact_nav_price_matches']}; nearest-cent matches: {totals['nearest_cent_nav_price_matches']}; numeric mismatches: {totals['nav_price_mismatches']}. ETF closes are displayed separately from NAV and are not graded as matches.",
        f"- Twelve Data endpoint errors: {totals['endpoint_errors']}; unavailable identifier fields: {totals['unavailable_identifier_fields']}; estimated credit use: {report['estimated_twelve_data_credits']}.", "",
        "## Per-fund NAV and price comparison", "",
        "| Ticker | SEC class ID | Zinni fund | Zinni NAV date | Zinni NAV | Twelve Data close | Zinni minus Twelve Data | Status |",
        "|---|---|---|---|---:|---:|---:|---|", *price_table, "",
        "## Re-run", "",
        "From `MF ETL PIPELINE/`, set `ZINNI_API_ACCESS_TOKEN` and `TWELVE_DATA_API_KEY` in the environment or enter them at the hidden prompts:", "",
        "```bash",
        "./.venv/bin/python scripts/compare_zinni_twelvedata.py --fund-kind mutual_fund --sample-size 100 --seed 12082026 --max-credits 220 --interval-seconds 1.5",
        "```", "",
        f"Raw field-level report: `{json_path.name}`. Exact ticker sample: `{tickers_path.name}`.",
    ]
    md_path.write_text("\n".join(text) + "\n", encoding="utf-8")
    return json_path, md_path, tickers_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fund-kind", choices=("mutual_fund", "etf", "all"), default="mutual_fund")
    parser.add_argument("--sample-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=12082026)
    parser.add_argument("--api-base-url", default=os.getenv("ZINNI_API_BASE_URL") or os.getenv("NEXT_PUBLIC_API_URL") or "https://app2.mfapis.club")
    parser.add_argument("--output-dir", type=Path, default=REPORTS)
    parser.add_argument("--max-credits", type=int, default=220)
    parser.add_argument("--interval-seconds", type=float, default=1.5,
                        help="Minimum spacing between standard Twelve Data calls; HTTP 429 responses are retried with backoff.")
    args = parser.parse_args()
    if args.sample_size < 1 or args.sample_size > 5000:
        parser.error("--sample-size must be from 1 to 5000.")
    if args.max_credits < 1:
        parser.error("--max-credits must be positive.")
    if args.interval_seconds < 0:
        parser.error("--interval-seconds cannot be negative.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    try:
        report = run(args)
        paths = write_reports(report, args.output_dir)
    except Exception as error:
        parser.exit(2, f"error: {_safe_error(error, (os.getenv('ZINNI_API_ACCESS_TOKEN',''), os.getenv('ZINNI_API_REFRESH_TOKEN',''), os.getenv('TWELVE_DATA_API_KEY',''), os.getenv('TD_KEY','')))}\n")
    print(json.dumps({"json_report": str(paths[0]), "markdown_report": str(paths[1]),
                      "tickers": str(paths[2]), "totals": report["totals"]}, indent=2))


if __name__ == "__main__":
    main()
