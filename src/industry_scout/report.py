from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from .confidence import assess_report_confidence
from .evidence import classify_evidence_usage, strongest_level
from .models import CompanyCandidate, Evidence, IndustryLayer, IndustryReport, ValuationSnapshot
from .valuation import calculate_peg, classify_valuation_temperature, estimate_pe_compression_downside, summarize_valuation


@dataclass
class ReportView:
    report: IndustryReport
    evidence_by_id: dict[str, Evidence]
    layer_rows: str
    company_rows: str


def _md_list(items: list[str], empty: str = "待补充") -> str:
    if not items:
        return f"- {empty}"
    return "\n".join(f"- {item}" for item in items)


def _followup_type(step: str) -> str:
    normalized = step.lower()
    if any(token in normalized for token in ["q2", "q3", "跟踪", "发布后", "monitor"]):
        return "持续监控"
    if any(token in normalized for token in ["pe", "估值", "对比", "ev/", "拆", "valuation"]):
        return "估值补充"
    if any(token in normalized for token in ["合同", "permit", "power", "land", "客户", "收入", "验证", "查"]):
        return "结论前置条件"
    return "置信度提升"


def _followup_impact(task_type: str) -> str:
    mapping = {
        "结论前置条件": "未验证前，相关 claim 不能升为 report-ready。",
        "估值补充": "影响估值温度、PE/倍数解释和估值压缩风险。",
        "持续监控": "用于后续轮次更新，不必然推翻本轮结论。",
        "置信度提升": "验证后提高或降低相关 claim 置信度。",
    }
    return mapping.get(task_type, "验证后调整相关 claim 置信度。")


def _followup_section(report: IndustryReport) -> str:
    if not report.next_steps:
        return "本轮没有额外后续任务。若后续出现新证据，应追加 events.jsonl 并运行 workflow next。"

    rows = [
        "| 类型 | 任务 | 对当前结论的影响 |",
        "| --- | --- | --- |",
    ]
    for step in report.next_steps:
        task_type = _followup_type(step)
        rows.append(f"| {task_type} | {step} | {_followup_impact(task_type)} |")

    return "\n".join(
        [
            f"本轮报告状态：{report.report_confidence}。以下事项是后续研究队列；若存在结论前置条件，本轮只能视为研究快照。",
            "如果任务属于“结论前置条件”，相关 claim 在完成前应保持 preliminary 或 exploratory。",
            "",
            *rows,
        ]
    )


def _evidence_lookup(report: IndustryReport) -> dict[str, Evidence]:
    return {item.id: item for item in report.evidence_appendix}


def _levels_for(ids: list[str], evidence_by_id: dict[str, Evidence]) -> str:
    linked = [evidence_by_id[item_id] for item_id in ids if item_id in evidence_by_id]
    if not linked:
        return "待验证"
    levels = sorted({item.evidence_level for item in linked}, key=["S", "A", "B", "C", "D", "E"].index)
    return "/".join(levels)


def _format_layer_row(index: int, layer: IndustryLayer, evidence_by_id: dict[str, Evidence]) -> str:
    companies = ", ".join(layer.representative_companies) or "待补充"
    return (
        f"| {index} | {layer.name} | {layer.description} | {layer.who_pays} | "
        f"{layer.profit_pool} | {layer.bottleneck_strength} | {companies} | "
        f"{_levels_for(layer.evidence_ids, evidence_by_id)} |"
    )


def _format_company_row(company: CompanyCandidate, evidence_by_id: dict[str, Evidence]) -> str:
    red_flags = "; ".join(company.red_flags) if company.red_flags else "无明确红旗"
    next_steps = "; ".join(company.next_verification_steps) if company.next_verification_steps else "待补充"
    return (
        f"| {company.name} | {company.ticker} | {company.industry_layer} | {company.company_type} | "
        f"{company.why_it_matters} | {company.total_score:.2f} | "
        f"{_levels_for(company.evidence_ids, evidence_by_id)} | {red_flags} | {next_steps} |"
    )


def _evidence_appendix(items: list[Evidence]) -> str:
    if not items:
        return "- 待补充"
    lines = []
    for item in items:
        usage = classify_evidence_usage(item)
        lines.append(
            f"- [{item.evidence_level}] {item.id}: {item.claim} | 来源: {item.source_title} | "
            f"类型: {item.source_type} | 截至: {item.as_of_date} | 用法: {usage}"
        )
    return "\n".join(lines)


def _profit_pool_notes(layers: list[IndustryLayer], evidence_by_id: dict[str, Evidence]) -> str:
    if not layers:
        return "- 待补充"
    lines = []
    for layer in layers:
        level = _levels_for(layer.evidence_ids, evidence_by_id)
        lines.append(f"- 第三方事实/待验证分级：{layer.name} 的利润池为「{layer.profit_pool}」，卡点强度为「{layer.bottleneck_strength}」。证据等级：{level}。")
    return "\n".join(lines)


def _overlooked_notes(companies: list[CompanyCandidate], evidence_by_id: dict[str, Evidence]) -> str:
    if not companies:
        return "- 待补充"
    lines = []
    for company in companies:
        lines.append(
            f"- 待验证线索：{company.name}（{company.industry_layer}，{company.company_type}）。"
            f"原因：{company.why_it_matters}。证据等级：{_levels_for(company.evidence_ids, evidence_by_id)}。"
        )
    return "\n".join(lines)


def _discovery_chain_section(companies: list[CompanyCandidate]) -> str:
    if not companies:
        return "- 待补充"
    lines = [
        "| 公司 | 下游需求锚点 | 逆向供应链链路 | 控制点测试 | 发现状态 | 否决/降级项 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for company in companies:
        chain = " -> ".join(company.reverse_supply_chain) if company.reverse_supply_chain else "待补充"
        tests = "; ".join(company.bottleneck_tests) if company.bottleneck_tests else "待补充"
        disqualifiers = "; ".join(company.disqualifiers) if company.disqualifiers else "未发现明确否决项"
        lines.append(
            f"| {company.name} | {company.demand_anchor or '待补充'} | {chain} | "
            f"{tests} | {company.discovery_status} | {disqualifiers} |"
        )
    return "\n".join(lines)


def _fmt_optional_number(value: float | None, suffix: str = "") -> str:
    if value is None:
        return "数据不足"
    return f"{value:.2f}{suffix}"


def _fmt_compression(value: float | None) -> str:
    if value is None:
        return "数据不足"
    percent = f"{value * 100:.2f}%"
    if value >= 0:
        return f"无明显压缩风险（理论影响 +{percent}）"
    return f"理论影响 {percent}"


def _valuation_snapshots(report: IndustryReport) -> list[ValuationSnapshot]:
    snapshots = [company.valuation for company in report.key_companies + report.overlooked_companies if company.valuation]
    snapshots.extend(report.valuation_snapshots)
    seen: set[tuple[str, str | None]] = set()
    unique: list[ValuationSnapshot] = []
    for snapshot in snapshots:
        key = (snapshot.company_name, snapshot.ticker)
        if key not in seen:
            unique.append(snapshot)
            seen.add(key)
    return unique


def _prepare_valuation(snapshot: ValuationSnapshot) -> ValuationSnapshot:
    pe = snapshot.forward_pe if snapshot.forward_pe is not None else snapshot.trailing_pe
    if snapshot.peg_ratio is None:
        snapshot.peg_ratio = calculate_peg(pe, snapshot.eps_growth_forward_1y)
    if snapshot.valuation_temperature == "unknown":
        snapshot.valuation_temperature = classify_valuation_temperature(
            pe,
            snapshot.industry_median_pe or snapshot.peer_median_pe,
            snapshot.historical_pe_percentile,
        )
    if snapshot.multiple_rerating_risk == "unknown" and pe is not None and (snapshot.industry_median_pe or snapshot.peer_median_pe):
        downside = estimate_pe_compression_downside(pe, snapshot.industry_median_pe or snapshot.peer_median_pe)
        if downside is not None:
            if downside <= -0.35:
                snapshot.multiple_rerating_risk = "high"
            elif downside <= -0.15:
                snapshot.multiple_rerating_risk = "medium"
            else:
                snapshot.multiple_rerating_risk = "low"
    return snapshot


def _valuation_section(report: IndustryReport) -> str:
    snapshots = [_prepare_valuation(snapshot) for snapshot in _valuation_snapshots(report)]
    if not snapshots:
        return (
            "估值数据不足，不能判断 PE 是否高低。下一步应补充公司当前 PE、forward PE、"
            "历史 PE 分位数、行业中位数和 EPS 预期。"
        )

    rows = []
    notes = []
    for snapshot in snapshots:
        pe = snapshot.trailing_pe
        forward_pe = snapshot.forward_pe
        growth = snapshot.eps_growth_forward_1y if snapshot.eps_growth_forward_1y is not None else snapshot.eps_growth_ttm
        compression = estimate_pe_compression_downside(
            forward_pe if forward_pe is not None else pe,
            snapshot.industry_median_pe or snapshot.peer_median_pe,
        )
        rows.append(
            f"| {snapshot.company_name} | {_fmt_optional_number(pe)} | {_fmt_optional_number(forward_pe)} | "
            f"{_fmt_optional_number(snapshot.industry_median_pe)} | {_fmt_optional_number(snapshot.historical_pe_percentile, '%')} | "
            f"{_fmt_optional_number(growth, '%')} | {_fmt_optional_number(snapshot.peg_ratio)} | "
            f"{snapshot.valuation_temperature} | {snapshot.pe_applicability} | "
            f"{_fmt_compression(compression)} | "
            f"{'; '.join(summarize_valuation(snapshot))} |"
        )
        notes.append(f"- {snapshot.company_name}: PE 只是 EPS × PE 框架下的估值温度计，不等于买卖建议。")

    return "\n".join(
        [
            "| 公司 | 当前 PE | Forward PE | 行业中位 PE | 历史分位 | EPS 增速 | PEG | 估值温度 | PE 适用性 | 估值压缩风险 | 备注 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            *rows,
            "",
            "说明：估值压缩风险只表示 PE 倍数回落到目标 PE 时的理论影响，不等于股价预测。",
            *notes,
        ]
    )


def prepare_report_view(report: IndustryReport, *, mutate: bool = True) -> ReportView:
    target = report if mutate else deepcopy(report)
    evidence_by_id = _evidence_lookup(report)
    all_companies = target.key_companies + target.overlooked_companies
    for company in all_companies:
        linked = [evidence_by_id[item_id] for item_id in company.evidence_ids if item_id in evidence_by_id]
        if linked:
            company.evidence_strength_score = max(company.evidence_strength_score, float({"S": 5, "A": 5, "B": 3, "C": 3, "D": 1, "E": 0}[strongest_level(linked)]))

    layer_rows = "\n".join(_format_layer_row(index, layer, evidence_by_id) for index, layer in enumerate(target.value_chain_layers, start=1))
    company_rows = "\n".join(_format_company_row(company, evidence_by_id) for company in target.key_companies)
    target.report_confidence, target.confidence_notes = assess_report_confidence(target)
    return ReportView(report=target, evidence_by_id=evidence_by_id, layer_rows=layer_rows, company_rows=company_rows)


def render_markdown_report(view: ReportView) -> str:
    report = view.report

    return f"""# 行业研究报告：{report.industry_name}

## 1. 一句话结论

事实/第三方事实/公司声称需要以证据等级区分：{report.one_sentence_thesis}

## 2. 行业边界

- 行业定义：{report.industry_definition}
- 范围：{report.scope}
- 地域：{report.region}
- 时间尺度：{report.time_horizon}
- 研究目的：{report.research_purpose}

## 3. 为什么现在重要

{report.why_now}

## 4. 价值链分层

| 层级 | 环节 | 作用 | 谁付钱 | 利润池 | 卡点强度 | 代表公司 | 证据等级 |
| --- | --- | --- | --- | --- | --- | --- | --- |
{view.layer_rows or "| 待补充 | 待补充 | 待补充 | 待补充 | 待补充 | 待补充 | 待补充 | 待验证 |"}

## 5. 利润池与关键控制点

{_profit_pool_notes(report.value_chain_layers, view.evidence_by_id)}

### 控制点发现链

{_discovery_chain_section(report.key_companies)}

## 6. 关键公司地图

| 公司 | Ticker | 所在环节 | 公司类型 | 为什么关键 | 总分 | 证据等级 | 红旗 | 下一步验证 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
{view.company_rows or "| 待补充 | 待补充 | 待补充 | 待补充 | 待补充 | 0.00 | 待验证 | 待补充 | 待补充 |"}

## 7. 潜在被忽略公司/环节

{_overlooked_notes(report.overlooked_companies, view.evidence_by_id)}

## 8. 估值与 PE 解读

{_valuation_section(report)}

## 9. 催化剂

{_md_list(report.catalysts)}

## 10. 风险与证伪条件

风险：
{_md_list(report.risks)}

证伪条件：
{_md_list(report.disconfirming_evidence)}

## 11. 证据附录

{_evidence_appendix(report.evidence_appendix)}

## 12. 研究置信度

- 报告置信度：{report.report_confidence}
{_md_list(report.confidence_notes)}

## 13. 后续验证与监控任务

{_followup_section(report)}
"""


def generate_markdown_report(report: IndustryReport) -> str:
    return render_markdown_report(prepare_report_view(report))
