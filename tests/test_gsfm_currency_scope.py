from datetime import date
from app.connectors import gsfm


def test_currency_scope_is_audited_not_counted_as_malformed(monkeypatch, tmp_path):
    monkeypatch.setattr(gsfm, "RAW", tmp_path)
    monkeypatch.setattr(gsfm, "REPORTS", tmp_path)
    monkeypatch.setattr(gsfm, "download_gsfm_prices", lambda: {})
    (tmp_path / "gsfm_unit_prices.csv").write_text(
        "fund,code,as_at_date,nav_price\n"
        "Eligible (AUD),A,2026-12-22,1.25\n"
        "Unknown currency,U,2026-12-22,2.00\n"
        "Other (USD),D,2026-12-22,2.00\n"
        "Malformed (AUD),B,2026-12-22,not-a-price\n"
        "Stale (AUD),C,2026-11-01,1.00\n"
    )
    connector = gsfm.GsfmConnector()
    rows = list(connector.extract_funds(date(2026, 12, 20), date(2026, 12, 22)))
    assert [r["source_fund_id"] for r in rows] == ["A"]
    assert rows[0]["_navs"][0]["currency"] == "AUD"
    assert len(connector._rejects) == 1
    assert connector._rejects[0]["code"] == "B"
    assert len((tmp_path / "gsfm_excluded_records.jsonl").read_text().splitlines()) == 2
