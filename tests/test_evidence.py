from industry_scout.confidence import assess_company_confidence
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
            claim_type="industry_participation",
        )
    ]
    warnings = validate_key_company_evidence(company, evidence)
    assert any("missing evidence that the industry layer is critical" in item for item in warnings)


def test_company_existence_evidence_does_not_raise_core_confidence():
    company = CompanyCandidate(
        name="Example Optical",
        ticker="EXO",
        exchange="NASDAQ",
        country="US",
        company_type="control_point company",
        industry_layer="CPO engines",
        why_it_matters="Could matter if CPO revenue exposure and customer qualification are verified.",
        evidence_ids=["e1", "e2"],
    )
    evidence = [
        Evidence(
            id="e1",
            claim="Example Optical files annual reports with the SEC.",
            source_title="SEC filing index",
            source_url="https://example.com/sec",
            source_type="regulatory filing",
            evidence_level="S",
            as_of_date="2026-01-01",
            supports_company=True,
            supports_industry_layer=False,
            claim_type="company_existence",
        ),
        Evidence(
            id="e2",
            claim="Example Optical has a product page mentioning optical modules.",
            source_title="Company product page",
            source_url="https://example.com/product",
            source_type="company website",
            evidence_level="B",
            as_of_date="2026-01-01",
            supports_company=True,
            supports_industry_layer=False,
            claim_type="industry_participation",
        ),
    ]

    confidence, notes = assess_company_confidence(company, evidence)

    assert confidence == "low"
    assert any("company_existence evidence cannot support core conclusion" in item for item in notes)
    assert any("missing layer_criticality evidence" in item for item in notes)
