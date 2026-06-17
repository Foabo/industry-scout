from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import IndustryReport
from .workflow_state import ResearchState


@dataclass
class VerificationTask:
    id: str
    question: str
    linked_claim: str
    recommended_sources: list[str]
    expected_evidence_level: str
    priority: str
    task_type: str = "evidence_upgrade"
    status: str = "open"
    impact_if_confirmed: str = ""
    impact_if_disconfirmed: str = ""
    notes: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VerificationTask":
        return cls(
            id=str(data["id"]),
            question=str(data["question"]),
            linked_claim=str(data.get("linked_claim", "")),
            recommended_sources=[str(item) for item in data.get("recommended_sources", [])],
            expected_evidence_level=str(data.get("expected_evidence_level", "B")),
            priority=str(data.get("priority", "medium")),
            task_type=str(data.get("task_type", "evidence_upgrade")),
            status=str(data.get("status", "open")),
            impact_if_confirmed=str(data.get("impact_if_confirmed", "")),
            impact_if_disconfirmed=str(data.get("impact_if_disconfirmed", "")),
            notes=[str(item) for item in data.get("notes", [])],
        )


MONITORING_TERMS = ["q2", "q3", "跟踪", "monitor", "发布后"]
BLOCKER_TERMS = [
    "客户",
    "收入",
    "合同",
    "验证",
    "查",
    "供应商",
    "认证",
    "permit",
    "power",
    "land",
    "revenue",
    "customer",
    "design-win",
    "design win",
    "qualification",
    "qualified",
    "shipment",
    "production",
    "supplier",
    "contract",
    "ramp",
    "design-in",
    "design in",
]
VALUATION_TERMS = [" pe ", "估值", "forward", "eps", "ev/", "市盈率", "valuation"]


def _task_id(index: int) -> str:
    return f"vt-{index:03d}"


def classify_followup_task_type(text: str) -> str:
    normalized = text.lower()
    if any(token in normalized for token in MONITORING_TERMS):
        return "monitoring"
    if any(token in normalized for token in BLOCKER_TERMS):
        return "conclusion_blocker"
    padded = f" {normalized} "
    if any(token in padded for token in VALUATION_TERMS):
        return "valuation_gap"
    return "evidence_upgrade"


def generate_verification_tasks(report: IndustryReport, review_findings: list[str]) -> list[VerificationTask]:
    tasks: list[VerificationTask] = []
    index = 1

    for company in report.key_companies:
        if not company.demand_anchor:
            tasks.append(
                VerificationTask(
                    id=_task_id(index),
                    question=f"验证 {company.name} 的下游需求锚点是否有 S/A/B/C 来源。",
                    linked_claim=f"{company.name} demand_anchor",
                    recommended_sources=["company filings", "official statistics", "procurement", "industry association"],
                    expected_evidence_level="B",
                    priority="high",
                    task_type="conclusion_blocker",
                    impact_if_confirmed="提高控制点发现链可信度。",
                    impact_if_disconfirmed="降低 discovery_status，避免把公司写成关键控制点。",
                )
            )
            index += 1
        if len(company.reverse_supply_chain) < 3:
            tasks.append(
                VerificationTask(
                    id=_task_id(index),
                    question=f"补全 {company.name} 的逆向供应链链路，至少覆盖需求 -> 环节 -> 公司。",
                    linked_claim=f"{company.name} reverse_supply_chain",
                    recommended_sources=["10-K", "IR deck", "supplier list", "procurement", "patent records"],
                    expected_evidence_level="B",
                    priority="high",
                    task_type="conclusion_blocker",
                    impact_if_confirmed="提高发现链完整性。",
                    impact_if_disconfirmed="将公司降级为普通参与者或待验证线索。",
                )
            )
            index += 1
        if company.valuation and company.valuation.pe_applicability != "not_applicable":
            missing_valuation = [
                label
                for label, value in [
                    ("current PE", company.valuation.trailing_pe),
                    ("forward PE", company.valuation.forward_pe),
                    ("industry median PE", company.valuation.industry_median_pe),
                    ("EPS growth", company.valuation.eps_growth_forward_1y),
                ]
                if value is None
            ]
            if missing_valuation:
                tasks.append(
                    VerificationTask(
                        id=_task_id(index),
                        question=f"补充 {company.name} 估值数据：{', '.join(missing_valuation)}。",
                        linked_claim=f"{company.name} valuation",
                        recommended_sources=["10-K", "10-Q", "earnings call", "IR deck", "peer filings"],
                        expected_evidence_level="B",
                        priority="medium",
                        task_type="valuation_gap",
                        impact_if_confirmed="提高估值温度和 PE 适用性判断质量。",
                        impact_if_disconfirmed="保留估值数据不足，不输出 PE 判断。",
                    )
                )
                index += 1

    for step in report.next_steps:
        task_type = classify_followup_task_type(step)
        tasks.append(
            VerificationTask(
                id=_task_id(index),
                question=step,
                linked_claim="next_steps",
                recommended_sources=["company filings", "official database", "IR deck", "transcript", "procurement"],
                expected_evidence_level="B",
                priority="high" if task_type == "conclusion_blocker" else "medium",
                task_type=task_type,
                impact_if_confirmed="提高相关 claim 的置信度。",
                impact_if_disconfirmed="下调相关 claim 或加入风险/证伪条件。",
            )
        )
        index += 1

    for finding in review_findings:
        if "D-level" in finding or "E-level" in finding or "missing" in finding.lower():
            task_type = classify_followup_task_type(finding)
            if finding.startswith("Missing valuation data"):
                task_type = "valuation_gap"
            tasks.append(
                VerificationTask(
                    id=_task_id(index),
                    question=f"处理 review finding: {finding}",
                    linked_claim="review_gate",
                    recommended_sources=["S/A/B/C source upgrade"],
                    expected_evidence_level="B",
                    priority="high" if task_type == "conclusion_blocker" else "medium",
                    task_type=task_type,
                    impact_if_confirmed="关闭 review gate 缺口。",
                    impact_if_disconfirmed="保持 preliminary 或 exploratory 状态。",
                )
            )
            index += 1

    return tasks


def render_tasks_markdown(tasks: list[VerificationTask]) -> str:
    if not tasks:
        return "\n## 14. 结构化验证任务\n\n本轮没有 open verification task。\n"
    lines = [
        "\n## 14. 结构化验证任务",
        "",
        "| ID | 优先级 | 状态 | 问题 | 对应 claim | 推荐来源 | 证据等级 | 若证实 | 若证伪 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for task in tasks:
        lines.append(
            f"| {task.id} | {task.priority}/{task.task_type} | {task.status} | {task.question} | "
            f"{task.linked_claim} | {'; '.join(task.recommended_sources)} | "
            f"{task.expected_evidence_level} | {task.impact_if_confirmed} | {task.impact_if_disconfirmed} |"
        )
    return "\n".join(lines) + "\n"


def render_next_actions_markdown(state: ResearchState, tasks: list[VerificationTask]) -> str:
    open_tasks = [task for task in tasks if task.status == "open"]
    if not open_tasks:
        return "\n".join(
            [
                f"# Next Actions: {state.industry_name}",
                "",
                "No open verification tasks remain. The next round should move to monitoring or report-ready review.",
                "",
            ]
        )

    lines = [
        f"# Next Actions: {state.industry_name}",
        "",
        f"Current round: {state.current_round}",
        f"Current status: {state.status}",
        "",
        "This file is for the AI agent or researcher. In an Agent Skill session, this is a continuation queue, not a final deliverable.",
        "",
        "If the status is exploratory or preliminary, continue the loop: gather S/A/B/C evidence, append state-change events to `events.jsonl`, then run `industry-scout workflow next RUN_DIR`.",
        "",
        "Stop only when the report is report-ready, remaining tasks are monitoring-only, or sources are unavailable/private/paid.",
        "",
        "Do not describe a single round as completed research while high-priority tasks remain open.",
        "",
        "## Priority Tasks",
        "",
    ]
    for task in sorted(open_tasks, key=lambda item: (item.task_type != "conclusion_blocker", item.priority != "high", item.id))[:8]:
        lines.extend(
            [
                f"### {task.id} [{task.priority} / {task.task_type}]",
                "",
                f"- Question: {task.question}",
                f"- Linked claim: {task.linked_claim}",
                f"- Recommended sources: {', '.join(task.recommended_sources)}",
                f"- Expected evidence level: {task.expected_evidence_level}",
                f"- If confirmed: {task.impact_if_confirmed}",
                f"- If disconfirmed: {task.impact_if_disconfirmed}",
                "",
            ]
        )
    return "\n".join(lines)


def active_tasks(tasks: list[VerificationTask]) -> list[VerificationTask]:
    return [task for task in tasks if task.status in {"open", "in_progress"}]


def blocking_tasks(tasks: list[VerificationTask]) -> list[VerificationTask]:
    return [
        task
        for task in active_tasks(tasks)
        if task.task_type == "conclusion_blocker"
    ]


def task_payload(task: VerificationTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "task_type": task.task_type,
        "priority": task.priority,
        "status": task.status,
        "question": task.question,
        "linked_claim": task.linked_claim,
        "recommended_sources": task.recommended_sources,
        "expected_evidence_level": task.expected_evidence_level,
        "impact_if_confirmed": task.impact_if_confirmed,
        "impact_if_disconfirmed": task.impact_if_disconfirmed,
    }
