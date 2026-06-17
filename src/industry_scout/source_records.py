from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from typing import Any

from .models import SourceRecord


def today() -> str:
    return date.today().isoformat()


def record_id(prefix: str, value: str) -> str:
    safe = "".join(ch.lower() if ch.isalnum() else "-" for ch in value)[:80].strip("-")
    return f"{prefix}-{safe or 'record'}"


def source_record(
    *,
    prefix: str,
    value: str,
    title: str,
    url: str,
    source_type: str,
    evidence_level: str,
    claim: str,
    category: str,
    as_of_date: str | None = None,
    raw: dict[str, Any] | None = None,
) -> SourceRecord:
    return SourceRecord(
        id=record_id(prefix, value),
        title=title,
        url=url,
        source_type=source_type,
        evidence_level=evidence_level,
        claim=claim,
        category=category,
        as_of_date=as_of_date or today(),
        raw=raw or {},
    )


def records_to_json(records: list[SourceRecord]) -> str:
    return json.dumps([asdict(record) for record in records], ensure_ascii=False, indent=2)
