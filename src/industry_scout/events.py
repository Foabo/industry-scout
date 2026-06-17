from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import Evidence, IndustryReport


STATE_EVENT_TYPES = {
    "evidence.add",
    "company.update",
    "layer.update",
    "valuation.update",
    "report.update",
    "claim.downgrade",
    "task.update",
}


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        event = json.loads(line)
        validate_event(event, line_number=line_number)
        events.append(event)
    return events


def append_events(run_dir: Path, event_file: Path) -> int:
    incoming = read_events(event_file)
    if not incoming:
        return 0
    destination = run_dir / "events.jsonl"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as file:
        for event in incoming:
            file.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return len(incoming)


def validate_event(event: dict[str, Any], *, line_number: int | None = None) -> None:
    prefix = f"line {line_number}: " if line_number is not None else ""
    event_type = event.get("type")
    if event_type not in STATE_EVENT_TYPES:
        raise ValueError(f"{prefix}invalid event type: {event_type}")
    if not isinstance(event.get("payload"), dict):
        raise ValueError(f"{prefix}event payload must be an object")
    if event_type == "evidence.add":
        Evidence.from_dict(event["payload"])
    if event_type in {"company.update", "layer.update", "valuation.update"} and not _event_name(event):
        raise ValueError(f"{prefix}{event_type} requires name or company_name")
    if event_type == "task.update" and not event["payload"].get("id"):
        raise ValueError(f"{prefix}task.update requires id")


def materialize_input(base_input_path: Path, events_path: Path) -> dict[str, Any]:
    data = deepcopy(read_json(base_input_path))
    for event in read_events(events_path):
        apply_event(data, event)
    IndustryReport.from_dict(data)
    return data


def task_update_events(events_path: Path) -> list[dict[str, Any]]:
    return [event["payload"] for event in read_events(events_path) if event["type"] == "task.update"]


def apply_event(data: dict[str, Any], event: dict[str, Any]) -> None:
    event_type = event["type"]
    payload = event["payload"]
    if event_type == "evidence.add":
        _add_evidence(data, payload)
    elif event_type == "company.update":
        _update_company(data, payload)
    elif event_type == "layer.update":
        _update_layer(data, payload)
    elif event_type == "valuation.update":
        _update_valuation(data, payload)
    elif event_type == "report.update":
        _update_report(data, payload)
    elif event_type == "claim.downgrade":
        _downgrade_claim(data, payload)
    elif event_type == "task.update":
        return
    else:
        raise ValueError(f"Unsupported event type: {event_type}")


def _event_name(event: dict[str, Any]) -> str:
    payload = event["payload"]
    return str(payload.get("name") or payload.get("company_name") or "")


def _add_evidence(data: dict[str, Any], payload: dict[str, Any]) -> None:
    evidence = asdict(Evidence.from_dict(payload))
    evidence_items = data.setdefault("evidence_appendix", [])
    for existing in evidence_items:
        if str(existing.get("id")) != evidence["id"]:
            continue
        normalized_existing = asdict(Evidence.from_dict(existing))
        if normalized_existing == evidence:
            return
        raise ValueError(f"Conflicting evidence.add for id: {evidence['id']}")
    evidence_items.append(evidence)


def _update_company(data: dict[str, Any], payload: dict[str, Any]) -> None:
    company = _find_company(data, str(payload["name"]))
    fields = _fields(payload)
    company.update(deepcopy(fields))


def _update_layer(data: dict[str, Any], payload: dict[str, Any]) -> None:
    name = str(payload["name"])
    for layer in data.get("value_chain_layers", []):
        if str(layer.get("name")) == name:
            layer.update(deepcopy(_fields(payload)))
            return
    raise ValueError(f"Layer not found: {name}")


def _update_valuation(data: dict[str, Any], payload: dict[str, Any]) -> None:
    company_name = str(payload["company_name"])
    fields = deepcopy(_fields(payload))
    try:
        company = _find_company(data, company_name)
    except ValueError:
        _update_report_valuation_snapshot(data, company_name, fields)
        return
    current = company.get("valuation") or {"company_name": company_name, "ticker": company.get("ticker", "")}
    current.update(fields)
    current["company_name"] = company_name
    company["valuation"] = current


def _update_report_valuation_snapshot(data: dict[str, Any], company_name: str, fields: dict[str, Any]) -> None:
    snapshots = data.setdefault("valuation_snapshots", [])
    for snapshot in snapshots:
        if str(snapshot.get("company_name")) == company_name:
            snapshot.update(fields)
            snapshot["company_name"] = company_name
            return
    fields["company_name"] = company_name
    snapshots.append(fields)


def _update_report(data: dict[str, Any], payload: dict[str, Any]) -> None:
    data.update(deepcopy(_fields(payload)))


def _downgrade_claim(data: dict[str, Any], payload: dict[str, Any]) -> None:
    claim = str(payload.get("claim") or payload.get("note") or "")
    if not claim:
        raise ValueError("claim.downgrade requires claim or note")
    data.setdefault("disconfirming_evidence", []).append(claim)
    data.setdefault("confidence_notes", []).append(f"Downgraded claim: {claim}")


def _fields(payload: dict[str, Any]) -> dict[str, Any]:
    fields = payload.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("update event requires fields object")
    return fields


def _find_company(data: dict[str, Any], name: str) -> dict[str, Any]:
    for collection in ("key_companies", "overlooked_companies"):
        for company in data.get(collection, []):
            if str(company.get("name")) == name:
                return company
    raise ValueError(f"Company not found: {name}")
