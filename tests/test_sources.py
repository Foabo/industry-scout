import json

from industry_scout.intake import intake_source_records
from industry_scout.models import SourceRecord
from industry_scout.sources import PatentsViewClient, SecEdgarClient, SourceFetchError, UsaSpendingClient, source_plan


def test_source_plan_prioritizes_high_grade_sources():
    plan = source_plan("liquid cooling")
    assert plan["priority_order"][0].startswith("S:")
    assert plan["connectors"]["edgar"]["level"] == "S"
    assert plan["connectors"]["news"]["level"] == "D"


def test_edgar_client_maps_filings_to_s_level_records():
    def fake_fetcher(url, method, headers, timeout):
        assert "CIK0000320193.json" in url
        return {
            "name": "Example Issuer",
            "filings": {
                "recent": {
                    "form": ["10-K"],
                    "accessionNumber": ["0000320193-26-000001"],
                    "filingDate": ["2026-02-01"],
                    "primaryDocument": ["example.htm"],
                }
            },
        }

    records = SecEdgarClient(fetcher=fake_fetcher).fetch("320193", limit=1)
    assert records[0].evidence_level == "S"
    assert records[0].source_type == "SEC EDGAR filing"
    assert "10-K" in records[0].title


def test_patent_connector_fallback_is_c_level():
    calls = []

    def fake_fetcher(url, method, headers, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise SourceFetchError("PatentsView unavailable")
        return {
            "results": {
                "cluster": [
                    {
                        "result": [
                            {
                                "id": "patent/US123/en",
                                "patent": {"title": " <b>Cooling</b> Manifold "}
                            }
                        ]
                    }
                ]
            }
        }

    records = PatentsViewClient(fetcher=fake_fetcher).fetch("cooling manifold", limit=1)
    assert records[0].evidence_level == "C"
    assert records[0].source_type == "patent search index"


def test_procurement_connector_uses_injected_poster():
    def fake_poster(url, payload, headers, timeout):
        assert "usaspending" in url
        assert payload["filters"]["keywords"] == ["cooling"]
        return {
            "results": [
                {
                    "Award ID": "AWD-1",
                    "Recipient Name": "Cooling Vendor",
                    "Start Date": "2026-01-01",
                }
            ]
        }

    records = UsaSpendingClient(poster=fake_poster).fetch("cooling", limit=1)

    assert records[0].id == "proc-awd-1"
    assert records[0].evidence_level == "A"
    assert records[0].source_type == "government procurement database"


def test_intake_routes_d_and_e_away_from_conclusions():
    records = [
        SourceRecord(
            id="s1",
            title="Annual report",
            url="https://example.com",
            source_type="filing",
            evidence_level="S",
            claim="Company filed annual report.",
            category="company_filings",
        ),
        SourceRecord(
            id="d1",
            title="News lead",
            url="https://example.com",
            source_type="news",
            evidence_level="D",
            claim="News mentions a supplier.",
            category="signal_sources",
        ),
        SourceRecord(
            id="e1",
            title="AI summary",
            url="",
            source_type="AI summary",
            evidence_level="E",
            claim="AI summary claims a relationship.",
            category="signal_sources",
        ),
    ]
    result = intake_source_records(records)
    assert [item.id for item in result["conclusion_ready"]] == ["s1"]
    assert [item.id for item in result["lead_queue"]] == ["d1"]
    assert [item.id for item in result["verification_queue"]] == ["e1"]
