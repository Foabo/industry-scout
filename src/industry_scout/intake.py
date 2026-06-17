from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .evidence import CONCLUSION_LEVELS, LEAD_LEVELS, VERIFY_ONLY_LEVELS
from .models import Evidence, SourceRecord


def intake_source_records(
    records: list[SourceRecord],
    *,
    supports_company: bool = False,
    supports_industry_layer: bool = False,
) -> dict[str, list[Evidence]]:
    conclusion_ready: list[Evidence] = []
    lead_queue: list[Evidence] = []
    verification_queue: list[Evidence] = []

    for record in records:
        evidence = record.to_evidence(
            supports_company=supports_company,
            supports_industry_layer=supports_industry_layer,
            notes=f"Imported from {record.category}.",
        )
        if record.evidence_level in CONCLUSION_LEVELS:
            conclusion_ready.append(evidence)
        elif record.evidence_level in LEAD_LEVELS:
            lead_queue.append(evidence)
        elif record.evidence_level in VERIFY_ONLY_LEVELS:
            verification_queue.append(evidence)
        else:
            verification_queue.append(evidence)

    return {
        "conclusion_ready": conclusion_ready,
        "lead_queue": lead_queue,
        "verification_queue": verification_queue,
    }


def load_source_records(path: Path) -> list[SourceRecord]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("records", [])
    return [SourceRecord.from_dict(item) for item in data]


def intake_to_json(result: dict[str, list[Evidence]]) -> str:
    return json.dumps(
        {key: [asdict(item) for item in items] for key, items in result.items()},
        ensure_ascii=False,
        indent=2,
    )


def evidence_from_json(data: dict[str, Any]) -> Evidence:
    return Evidence.from_dict(data)

