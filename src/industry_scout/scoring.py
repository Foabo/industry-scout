from __future__ import annotations

from .models import CompanyCandidate, Evidence


def calculate_company_score(company: CompanyCandidate) -> float:
    total = (
        company.control_point_score * 0.25
        + company.exposure_purity_score * 0.20
        + company.evidence_strength_score * 0.20
        + company.growth_linkage_score * 0.15
        + company.catalyst_visibility_score * 0.10
        + company.financial_quality_score * 0.10
        - company.red_flag_penalty
    )
    company.total_score = round(total, 2)
    return company.total_score


def rank_companies(companies: list[CompanyCandidate]) -> list[CompanyCandidate]:
    for company in companies:
        calculate_company_score(company)
    return sorted(companies, key=lambda item: item.total_score, reverse=True)


def evidence_level_to_score(level: str) -> int:
    mapping = {"S": 5, "A": 5, "B": 3, "C": 3, "D": 1, "E": 0}
    normalized = level.upper()
    if normalized not in mapping:
        raise ValueError(f"Unknown evidence level: {level}")
    return mapping[normalized]


def validate_key_company_evidence(
    company: CompanyCandidate,
    evidence_items: list[Evidence],
) -> list[str]:
    warnings: list[str] = []
    evidence_by_id = {item.id: item for item in evidence_items}
    linked = [evidence_by_id[item_id] for item_id in company.evidence_ids if item_id in evidence_by_id]
    missing_ids = [item_id for item_id in company.evidence_ids if item_id not in evidence_by_id]

    if missing_ids:
        warnings.append(f"{company.name}: evidence_ids not found: {', '.join(missing_ids)}")
    if not any(item.supports_company for item in linked):
        warnings.append(f"{company.name}: missing evidence that the company participates in this layer")
    if not any(item.supports_industry_layer for item in linked):
        warnings.append(f"{company.name}: missing evidence that the industry layer is critical")
    if any(item.evidence_level == "E" for item in linked):
        warnings.append(f"{company.name}: E-level evidence is linked; use only in next verification steps")
    return warnings

