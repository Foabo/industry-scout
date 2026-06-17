from __future__ import annotations

from .confidence import assess_report_confidence
from .models import IndustryReport
from .validation import validate_report


def review_report(report: IndustryReport) -> list[str]:
    findings = validate_report(report)
    confidence, confidence_notes = assess_report_confidence(report)
    findings.append(f"Report confidence: {confidence}")
    findings.extend(confidence_notes)

    if not report.disconfirming_evidence:
        findings.append("Missing disconfirming evidence: 每个 thesis 应有证伪条件。")
    if not report.risks:
        findings.append("Missing risks: 报告需要风险与替代解释。")
    if not any(company.valuation for company in report.key_companies) and not report.valuation_snapshots:
        findings.append("Missing valuation data: 无法判断 PE 是否适用或估值温度。")

    for company in report.key_companies:
        if company.valuation and company.valuation.pe_applicability == "not_applicable" and company.valuation.trailing_pe:
            findings.append(f"{company.name}: PE marked not_applicable but trailing_pe is present; verify profitability and metric source.")
        if not company.demand_anchor:
            findings.append(f"{company.name}: missing demand_anchor; reverse mapping should start from concrete downstream demand.")
        if len(company.reverse_supply_chain) < 2:
            findings.append(f"{company.name}: reverse_supply_chain is too shallow; map at least downstream layer -> company/control point.")
        if not company.bottleneck_tests:
            findings.append(f"{company.name}: missing bottleneck_tests; explain why this is not a generic participant.")
        if company.discovery_status == "speculative" and not company.next_verification_steps:
            findings.append(f"{company.name}: speculative discovery needs explicit next verification steps.")
    return findings
