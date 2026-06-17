from industry_scout.models import CompanyCandidate
from industry_scout.scoring import calculate_company_score, rank_companies


def make_company(name: str, control: float) -> CompanyCandidate:
    return CompanyCandidate(
        name=name,
        ticker="TST",
        exchange="NYSE",
        country="US",
        company_type="test",
        industry_layer="test layer",
        why_it_matters="test",
        evidence_ids=[],
        control_point_score=control,
        exposure_purity_score=4,
        evidence_strength_score=3,
        growth_linkage_score=4,
        catalyst_visibility_score=2,
        financial_quality_score=3,
        red_flag_penalty=0.2,
    )


def test_calculate_company_score():
    company = make_company("A", 5)
    assert calculate_company_score(company) == 3.55


def test_rank_companies():
    low = make_company("Low", 1)
    high = make_company("High", 5)
    ranked = rank_companies([low, high])
    assert [company.name for company in ranked] == ["High", "Low"]

