from industry_scout.models import IndustryReport, ValuationSnapshot
from industry_scout.report import generate_markdown_report
from industry_scout.valuation import (
    assess_pe_applicability,
    calculate_peg,
    classify_valuation_temperature,
    estimate_pe_compression_downside,
)


def test_calculate_peg():
    assert calculate_peg(30, 20) == 1.5
    assert calculate_peg(30, 0) is None
    assert calculate_peg(None, 20) is None


def test_classify_valuation_temperature_hot():
    assert classify_valuation_temperature(50, 20, None) == "hot"
    assert classify_valuation_temperature(30, 20, 92) == "extreme"


def test_classify_valuation_temperature_neutral():
    assert classify_valuation_temperature(20, 22, 50) == "neutral"


def test_assess_pe_applicability_loss_making():
    assert assess_pe_applicability(False, "industrial") == "not_applicable"


def test_assess_pe_applicability_cyclical_limited():
    assert assess_pe_applicability(True, "memory") == "limited"


def test_estimate_pe_compression_downside():
    assert estimate_pe_compression_downside(40, 20) == -0.5


def test_report_contains_valuation_section():
    report = IndustryReport.from_dict(
        {
            "industry_name": "Mock Industry",
            "scope": "mock",
            "region": "global",
            "time_horizon": "12 months",
            "research_purpose": "test",
            "one_sentence_thesis": "Mock thesis.",
            "industry_definition": "Mock definition.",
            "why_now": "Mock why now.",
            "value_chain_layers": [],
            "key_companies": [],
            "overlooked_companies": [],
            "catalysts": [],
            "risks": [],
            "disconfirming_evidence": [],
            "evidence_appendix": [],
            "next_steps": [],
            "valuation_snapshots": [
                {
                    "company_name": "Mock Co",
                    "ticker": "MCK",
                    "trailing_pe": 25,
                    "forward_pe": 20,
                    "industry_median_pe": 18,
                    "historical_pe_percentile": 55,
                    "eps_growth_forward_1y": 15,
                    "pe_applicability": "applicable",
                    "valuation_temperature": "neutral",
                    "valuation_support": "reasonable",
                    "multiple_rerating_risk": "low",
                    "notes": ["mock valuation only"],
                    "evidence_ids": [],
                }
            ],
        }
    )
    markdown = generate_markdown_report(report)
    assert "## 8. 估值与 PE 解读" in markdown
    assert "公司 | 当前 PE | Forward PE" in markdown
    assert "Mock Co" in markdown

