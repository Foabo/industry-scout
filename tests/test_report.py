from industry_scout.models import Evidence, IndustryLayer, IndustryReport
from industry_scout.report import generate_markdown_report


def test_generate_markdown_report_contains_required_sections():
    report = IndustryReport(
        industry_name="Industrial Inspection Drones",
        scope="hardware and software",
        region="global",
        time_horizon="12 months",
        research_purpose="market mapping",
        one_sentence_thesis="Inspection drones reduce hazardous manual inspection.",
        industry_definition="Drones and analytics used for industrial asset inspection.",
        why_now="Regulation and autonomy software are improving.",
        value_chain_layers=[
            IndustryLayer(
                name="Sensors",
                description="Payload sensors for inspection",
                who_pays="Drone OEMs",
                key_cost_drivers=["optics"],
                profit_pool="medium",
                bottleneck_strength="medium",
                representative_companies=["Example Sensor"],
                evidence_ids=["e1"],
            )
        ],
        key_companies=[],
        overlooked_companies=[],
        catalysts=[],
        risks=[],
        disconfirming_evidence=[],
        evidence_appendix=[
            Evidence(
                id="e1",
                claim="Thermal sensors are used in inspection drones.",
                source_title="Example standard",
                source_url="https://example.com",
                source_type="standard",
                evidence_level="C",
                as_of_date="2026-01-01",
                supports_company=False,
                supports_industry_layer=True,
            )
        ],
        next_steps=[],
    )
    markdown = generate_markdown_report(report)
    for section in [
        "## 1. 一句话结论",
        "## 4. 价值链分层",
        "## 6. 关键公司地图",
        "## 8. 估值与 PE 解读",
        "## 11. 证据附录",
        "## 13. 后续验证与监控任务",
    ]:
        assert section in markdown
