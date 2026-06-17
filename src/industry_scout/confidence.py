from __future__ import annotations

from .models import CompanyCandidate, Evidence, IndustryReport
from .scoring import core_conclusion_evidence, validate_key_company_evidence


def confidence_from_evidence_levels(levels: list[str]) -> str:
    level_set = set(levels)
    if not level_set:
        return "unknown"
    if "E" in level_set and not (level_set & {"S", "A", "B", "C"}):
        return "low"
    if level_set <= {"D", "E"}:
        return "low"
    if level_set & {"S", "A"} and level_set & {"B", "C"}:
        return "high"
    if level_set & {"S", "A", "B", "C"}:
        return "medium"
    return "unknown"


def assess_company_confidence(company: CompanyCandidate, evidence_items: list[Evidence]) -> tuple[str, list[str]]:
    evidence_by_id = {item.id: item for item in evidence_items}
    linked = [evidence_by_id[item_id] for item_id in company.evidence_ids if item_id in evidence_by_id]
    notes = validate_key_company_evidence(company, evidence_items)
    core_linked = core_conclusion_evidence(linked)
    confidence = confidence_from_evidence_levels([item.evidence_level for item in core_linked])
    if any(item.claim_type == "company_existence" for item in linked):
        notes.append(f"{company.name}: company_existence evidence cannot support core conclusion")
    if linked and not core_linked:
        notes.append(f"{company.name}: linked evidence lacks core claim_type; company_existence evidence cannot support core conclusion")
    if notes and confidence == "high":
        confidence = "medium"
    if notes and confidence == "medium":
        confidence = "low"
    if not notes:
        notes.append("关键公司证据满足最低要求：公司处于该环节、该环节关键。")
    return confidence, notes


def assess_report_confidence(report: IndustryReport) -> tuple[str, list[str]]:
    notes: list[str] = []
    company_levels = []
    for company in report.key_companies:
        confidence, company_notes = assess_company_confidence(company, report.evidence_appendix)
        company.confidence_level = confidence
        company.confidence_notes = company_notes
        company_levels.append(confidence)
    if not report.key_companies:
        return "unknown", ["没有关键公司，无法评估报告置信度。"]
    if any(level == "low" for level in company_levels):
        notes.append("至少一个关键公司证据不足，报告置信度应降级。")
        return "preliminary", notes
    if all(level == "high" for level in company_levels):
        notes.append("关键公司证据交叉验证较强，但仍需人工复核估值和时效。")
        return "report-ready", notes
    notes.append("关键公司证据达到初步研究标准，但仍需补充交叉验证。")
    return "preliminary", notes
