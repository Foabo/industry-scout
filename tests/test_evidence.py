from industry_scout.models import CompanyCandidate, Evidence
from industry_scout.scoring import evidence_level_to_score, validate_key_company_evidence


def test_evidence_level_to_score():
    assert evidence_level_to_score("S") == 5
    assert evidence_level_to_score("A") == 5
    assert evidence_level_to_score("B") == 3
    assert evidence_level_to_score("C") == 3
    assert evidence_level_to_score("D") == 1
    assert evidence_level_to_score("E") == 0


def test_validate_key_company_evidence_missing_layer_evidence():
    company = CompanyCandidate(
        name="Example Robotics",
        ticker="EXR",
        exchange="NASDAQ",
        country="US",
        company_type="visible leader",
        industry_layer="inspection automation",
        why_it_matters="High share in inspection workflows",
        evidence_ids=["e1"],
    )
    evidence = [
        Evidence(
            id="e1",
            claim="Example Robotics sells inspection drones.",
            source_title="Company product page",
            source_url="https://example.com",
            source_type="company website",
            evidence_level="B",
            as_of_date="2026-01-01",
            supports_company=True,
            supports_industry_layer=False,
        )
    ]
    warnings = validate_key_company_evidence(company, evidence)
    assert any("missing evidence that the industry layer is critical" in item for item in warnings)

