from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from datetime import date
from typing import Any, Callable

from .models import SourceRecord

JsonFetcher = Callable[[str, str | None, dict[str, str] | None, int], Any]


class SourceFetchError(RuntimeError):
    pass


def fetch_json(
    url: str,
    method: str | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 20,
) -> Any:
    request = urllib.request.Request(url, method=method or "GET", headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SourceFetchError(f"Failed to fetch {url}: {exc}") from exc


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None, timeout: int = 20) -> Any:
    request_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    request_headers.update(headers or {})
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers=request_headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise SourceFetchError(f"Failed to post {url}: {exc}") from exc


def _today() -> str:
    return date.today().isoformat()


def _quote(value: str) -> str:
    return urllib.parse.quote(value.strip())


def _record_id(prefix: str, value: str) -> str:
    safe = "".join(ch.lower() if ch.isalnum() else "-" for ch in value)[:80].strip("-")
    return f"{prefix}-{safe or 'record'}"


class SecEdgarClient:
    name = "edgar"
    category = "company_filings"
    evidence_level = "S"

    def __init__(self, fetcher: JsonFetcher = fetch_json, user_agent: str | None = None) -> None:
        self.fetcher = fetcher
        self.user_agent = user_agent or os.getenv("INDUSTRY_SCOUT_USER_AGENT", "industry-scout/0.1 contact@example.com")

    def fetch(self, cik: str, limit: int = 10) -> list[SourceRecord]:
        normalized = cik.zfill(10)
        url = f"https://data.sec.gov/submissions/CIK{normalized}.json"
        data = self.fetcher(url, "GET", {"User-Agent": self.user_agent, "Accept": "application/json"}, 20)
        filings = data.get("filings", {}).get("recent", {})
        forms = filings.get("form", [])[:limit]
        accession_numbers = filings.get("accessionNumber", [])[:limit]
        filing_dates = filings.get("filingDate", [])[:limit]
        primary_documents = filings.get("primaryDocument", [])[:limit]
        company = data.get("name", f"CIK {normalized}")
        records = []
        for index, form in enumerate(forms):
            accession = accession_numbers[index]
            accession_path = accession.replace("-", "")
            document = primary_documents[index]
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(normalized)}/{accession_path}/{document}"
            records.append(
                SourceRecord(
                    id=_record_id("sec", f"{normalized}-{accession}"),
                    title=f"{company} {form} filing",
                    url=filing_url,
                    source_type="SEC EDGAR filing",
                    evidence_level="S",
                    claim=f"{company} filed {form} with the SEC.",
                    category=self.category,
                    as_of_date=filing_dates[index] if index < len(filing_dates) else _today(),
                    raw={"cik": normalized, "form": form, "accession_number": accession},
                )
            )
        return records


class UsaSpendingClient:
    name = "procurement"
    category = "procurement"
    evidence_level = "A"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def fetch(self, query: str, limit: int = 10) -> list[SourceRecord]:
        url = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
        payload = {
            "filters": {"keywords": [query]},
            "fields": ["Award ID", "Recipient Name", "Start Date", "Award Amount"],
            "page": 1,
            "limit": limit,
            "sort": "Award Amount",
            "order": "desc",
        }
        data = post_json(url, payload)
        results = data.get("results", [])[:limit]
        records = []
        for item in results:
            award_id = str(item.get("Award ID") or item.get("generated_unique_award_id") or item.get("id") or query)
            recipient = str(item.get("Recipient Name") or item.get("recipient_name") or "Unknown recipient")
            records.append(
                SourceRecord(
                    id=_record_id("proc", award_id),
                    title=f"USAspending award: {recipient}",
                    url="https://www.usaspending.gov/search",
                    source_type="government procurement database",
                    evidence_level="A",
                    claim=f"USAspending returned a procurement award matching '{query}' for {recipient}.",
                    category=self.category,
                    as_of_date=str(item.get("Start Date") or item.get("period_of_performance_start_date") or _today()),
                    raw=item,
                )
            )
        return records


class PatentsViewClient:
    name = "patents"
    category = "patent_tech"
    evidence_level = "A"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def fetch(self, query: str, limit: int = 10) -> list[SourceRecord]:
        fields = json.dumps(["patent_id", "patent_title", "patent_date"])
        q = json.dumps({"_text_any": {"patent_title": query}})
        options = json.dumps({"per_page": limit})
        url = f"https://api.patentsview.org/patents/query?q={_quote(q)}&f={_quote(fields)}&o={_quote(options)}"
        try:
            data = self.fetcher(url, "GET", {"Accept": "application/json"}, 20)
        except SourceFetchError:
            return self._fetch_google_patents_fallback(query, limit)
        patents = data.get("patents", [])[:limit]
        records = []
        for item in patents:
            patent_id = str(item.get("patent_id", query))
            title = str(item.get("patent_title", "Untitled patent"))
            records.append(
                SourceRecord(
                    id=_record_id("patent", patent_id),
                    title=f"Patent {patent_id}: {title}",
                    url=f"https://patents.google.com/patent/US{patent_id}",
                    source_type="patent database",
                    evidence_level="A",
                    claim=f"Patent database record links '{query}' to patent {patent_id}.",
                    category=self.category,
                    as_of_date=str(item.get("patent_date") or _today()),
                    raw=item,
                )
            )
        return records

    def _fetch_google_patents_fallback(self, query: str, limit: int) -> list[SourceRecord]:
        url = f"https://patents.google.com/xhr/query?url=q%3D{_quote(query)}&exp="
        data = self.fetcher(url, "GET", {"Accept": "application/json"}, 20)
        clusters = data.get("results", {}).get("cluster", [])
        records: list[SourceRecord] = []
        for cluster in clusters:
            for result in cluster.get("result", []):
                patent = result.get("patent", {})
                patent_id = str(result.get("id", query)).replace("patent/", "")
                title = re.sub(r"<[^>]+>", "", str(patent.get("title", "Untitled patent"))).strip()
                records.append(
                    SourceRecord(
                        id=_record_id("patent-index", patent_id),
                        title=f"Patent search index: {title}",
                        url=f"https://patents.google.com/{result.get('id', '')}",
                        source_type="patent search index",
                        evidence_level="C",
                        claim=f"Patent search index returned '{title}' for '{query}'. Verify in official patent records before using as A-level evidence.",
                        category=self.category,
                        as_of_date=_today(),
                        raw=result,
                    )
                )
                if len(records) >= limit:
                    return records
        return records


class TradeDataClient:
    name = "trade"
    category = "trade_supply_chain"
    evidence_level = "A"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def fetch(self, hs_code: str, limit: int = 10) -> list[SourceRecord]:
        url = (
            "https://api.census.gov/data/timeseries/intltrade/imports/hs"
            f"?get=I_COMMODITY,I_COMMODITY_SDESC,GEN_VAL_MO,CNT_VAL_MO&COMM_LVL=HS10&I_COMMODITY={_quote(hs_code)}&time=latest"
        )
        data = self.fetcher(url, "GET", {"Accept": "application/json"}, 20)
        if not isinstance(data, list) or len(data) < 2:
            return []
        headers = data[0]
        records = []
        for row in data[1 : limit + 1]:
            item = dict(zip(headers, row))
            commodity = str(item.get("I_COMMODITY", hs_code))
            records.append(
                SourceRecord(
                    id=_record_id("trade", f"{commodity}-{item.get('time', 'latest')}"),
                    title=f"US Census trade data for HS {commodity}",
                    url=url,
                    source_type="official trade statistics",
                    evidence_level="A",
                    claim=f"US Census import data contains HS commodity {commodity}.",
                    category=self.category,
                    as_of_date=str(item.get("time", "latest")),
                    raw=item,
                )
            )
        return records


class NewsSearchClient:
    name = "news"
    category = "signal_sources"
    evidence_level = "D"

    def __init__(self, fetcher: JsonFetcher = fetch_json) -> None:
        self.fetcher = fetcher

    def fetch(self, query: str, limit: int = 10, api_url: str | None = None, api_key_env: str | None = None) -> list[SourceRecord]:
        if not api_url:
            return [
                SourceRecord(
                    id=_record_id("news-query", query),
                    title=f"News/API lead query: {query}",
                    url="",
                    source_type="news search query",
                    evidence_level="D",
                    claim=f"Search news and social sources for '{query}', then upgrade with S/A/B/C evidence before conclusion use.",
                    category=self.category,
                    as_of_date=_today(),
                    raw={"query": query, "note": "No API URL configured; query only."},
                )
            ]
        headers = {"Accept": "application/json"}
        if api_key_env and os.getenv(api_key_env):
            headers["Authorization"] = f"Bearer {os.getenv(api_key_env)}"
        separator = "&" if "?" in api_url else "?"
        url = f"{api_url}{separator}q={_quote(query)}&limit={limit}"
        data = self.fetcher(url, "GET", headers, 20)
        items = data.get("articles") or data.get("results") or []
        records = []
        for item in items[:limit]:
            title = str(item.get("title") or item.get("name") or query)
            records.append(
                SourceRecord(
                    id=_record_id("news", title),
                    title=title,
                    url=str(item.get("url", "")),
                    source_type="news/search API",
                    evidence_level="D",
                    claim=f"News/search result mentions '{query}': {title}",
                    category=self.category,
                    as_of_date=str(item.get("publishedAt") or item.get("date") or _today()),
                    raw=item,
                )
            )
        return records


CONNECTORS = {
    "edgar": SecEdgarClient,
    "procurement": UsaSpendingClient,
    "patents": PatentsViewClient,
    "trade": TradeDataClient,
    "news": NewsSearchClient,
}


def source_plan(industry: str, region: str = "global", purpose: str = "research") -> dict[str, Any]:
    return {
        "industry": industry,
        "region": region,
        "purpose": purpose,
        "priority_order": [
            "S: EDGAR/company announcements/government databases",
            "A: official statistics/procurement/patents/trade databases",
            "B: company websites/IR/product documents",
            "C: standards bodies/industry associations/white papers",
            "D/E: signal queue only; must be upgraded before conclusion use",
        ],
        "connectors": {
            "edgar": {
                "level": "S",
                "input": "CIK",
                "use_for": "public company filings, annual reports, risk factors, customer concentration",
            },
            "procurement": {
                "level": "A",
                "input": "keyword query",
                "use_for": "government procurement awards and supplier evidence",
            },
            "patents": {
                "level": "A/C",
                "input": "technology keyword",
                "use_for": "patent records and technical direction; fallback search index is C-level until official record is verified",
            },
            "trade": {
                "level": "A",
                "input": "HS code",
                "use_for": "official import/export statistics",
            },
            "news": {
                "level": "D",
                "input": "keyword query",
                "use_for": "lead generation only; goes to verification queue",
            },
        },
    }


def records_to_json(records: list[SourceRecord]) -> str:
    return json.dumps([asdict(record) for record in records], ensure_ascii=False, indent=2)
