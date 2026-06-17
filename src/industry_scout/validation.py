from __future__ import annotations

from .models import IndustryReport
from .scoring import validate_key_company_evidence


def validate_report(report: IndustryReport) -> list[str]:
    warnings: list[str] = []
    evidence_ids = {item.id for item in report.evidence_appendix}

    for layer in report.value_chain_layers:
        missing = [item_id for item_id in layer.evidence_ids if item_id not in evidence_ids]
        if missing:
            warnings.append(f"Layer {layer.name}: evidence_ids not found: {', '.join(missing)}")

    for company in report.key_companies:
        warnings.extend(validate_key_company_evidence(company, report.evidence_appendix))

    for evidence in report.evidence_appendix:
        if evidence.evidence_level == "D":
            warnings.append(f"{evidence.id}: D-level evidence is OSINT and must be marked pending verification")
        if evidence.evidence_level == "E":
            warnings.append(f"{evidence.id}: E-level evidence cannot support report conclusions")

    return warnings

