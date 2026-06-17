from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .confidence import assess_report_confidence
from .events import append_events, materialize_input, read_json, task_update_events, write_json
from .models import IndustryReport
from .report import generate_markdown_report
from .review import review_report
from .scoring import rank_companies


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


@dataclass
class ResearchState:
    project_id: str
    industry_name: str
    status: str
    current_round: int
    report_confidence: str
    input_path: str
    created_at: str
    updated_at: str
    rounds: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResearchState":
        return cls(
            project_id=str(data["project_id"]),
            industry_name=str(data["industry_name"]),
            status=str(data.get("status", "exploratory")),
            current_round=int(data.get("current_round", 0)),
            report_confidence=str(data.get("report_confidence", "unknown")),
            input_path=str(data.get("input_path", "")),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
            rounds=[str(item) for item in data.get("rounds", [])],
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return slug[:80] or "industry-research"


def research_home() -> Path:
    configured = os.getenv("INDUSTRY_SCOUT_HOME")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".industry-scout"


def default_run_dir(industry_name: str) -> Path:
    return research_home() / "runs" / slugify(industry_name)


def load_report(path: Path) -> IndustryReport:
    return IndustryReport.from_dict(json.loads(path.read_text(encoding="utf-8")))


def _write_json(path: Path, payload: Any) -> None:
    write_json(path, payload)


def base_input_path(run_dir: Path) -> Path:
    return run_dir / "base_input.json"


def events_path(run_dir: Path) -> Path:
    return run_dir / "events.jsonl"


def current_input_path(run_dir: Path) -> Path:
    return run_dir / "input_current.json"


def _task_id(index: int) -> str:
    return f"vt-{index:03d}"


def classify_followup_task_type(text: str) -> str:
    normalized = text.lower()
    if any(token in normalized for token in ["q2", "q3", "跟踪", "monitor", "发布后"]):
        return "monitoring"
    blocker_terms = [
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
    if any(token in normalized for token in blocker_terms):
        return "conclusion_blocker"
    valuation_terms = [" pe ", "估值", "forward", "eps", "ev/", "市盈率", "valuation"]
    padded = f" {normalized} "
    if any(token in padded for token in valuation_terms):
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


def _active_tasks(tasks: list[VerificationTask]) -> list[VerificationTask]:
    return [task for task in tasks if task.status in {"open", "in_progress"}]


def _blocking_tasks(tasks: list[VerificationTask]) -> list[VerificationTask]:
    return [
        task
        for task in _active_tasks(tasks)
        if task.task_type == "conclusion_blocker"
    ]


def _task_payload(task: VerificationTask) -> dict[str, Any]:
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


def evaluate_gate(run_dir: Path) -> dict[str, Any]:
    state = load_state(run_dir)
    tasks = load_tasks(run_dir)
    active_tasks = _active_tasks(tasks)
    blocking_tasks = _blocking_tasks(tasks)
    blocked_tasks = [task for task in tasks if task.status == "blocked"]
    monitoring_tasks = [task for task in active_tasks if task.task_type == "monitoring"]
    non_blocking_tasks = [task for task in active_tasks if task not in blocking_tasks]

    can_finish_final = state.status == "report-ready" and not blocking_tasks
    can_finish_snapshot = state.current_round > 0
    can_finish = can_finish_final
    can_stop = can_finish_final or can_finish_snapshot or (not active_tasks and bool(blocked_tasks))

    if can_finish_final:
        reason = "report_ready"
    elif blocking_tasks:
        reason = "conclusion_blocker_open"
    elif state.status != "report-ready":
        reason = "report_not_ready"
    elif monitoring_tasks and len(monitoring_tasks) == len(active_tasks):
        reason = "monitoring_only"
        can_stop = True
    elif blocked_tasks and not active_tasks:
        reason = "blocked_by_sources"
    else:
        reason = "verification_tasks_open"

    return {
        "can_finish": can_finish,
        "can_finish_final": can_finish_final,
        "can_finish_snapshot": can_finish_snapshot,
        "can_stop": can_stop,
        "reason": reason,
        "blocking_policy": "Only active conclusion_blocker tasks block final report. High priority controls ordering, not finality.",
        "run_dir": str(run_dir),
        "status": state.status,
        "report_confidence": state.report_confidence,
        "current_round": state.current_round,
        "active_task_count": len(active_tasks),
        "blocking_task_count": len(blocking_tasks),
        "blocking_tasks": [_task_payload(task) for task in blocking_tasks],
        "non_blocking_open_tasks": [_task_payload(task) for task in non_blocking_tasks],
        "open_tasks": [_task_payload(task) for task in active_tasks],
        "next_command": None if can_finish_final else f"industry-scout workflow brief {run_dir}",
    }


def _suggested_queries(task: VerificationTask, industry_name: str) -> list[str]:
    claim = task.linked_claim if task.linked_claim != "next_steps" else task.question
    base = [claim, task.question, industry_name]
    source_terms = {
        "company filings": "10-K annual report risk factors",
        "official statistics": "official statistics market size",
        "procurement": "procurement award supplier",
        "patent records": "patent assignee",
        "IR deck": "investor presentation",
        "transcript": "earnings call transcript",
        "industry association": "industry association report",
    }
    queries = []
    for source in task.recommended_sources[:4]:
        suffix = source_terms.get(source, source)
        queries.append(f"{base[0]} {suffix}")
    queries.append(f"{base[2]} {base[1]} evidence")
    return list(dict.fromkeys(queries))


def build_agent_brief(run_dir: Path) -> dict[str, Any]:
    state = load_state(run_dir)
    tasks = load_tasks(run_dir)
    gate = evaluate_gate(run_dir)
    candidates = _blocking_tasks(tasks) or _active_tasks(tasks)
    candidates = sorted(candidates, key=lambda item: (item.task_type != "conclusion_blocker", item.priority != "high", item.id))
    next_task = candidates[0] if candidates else None
    append_path = events_path(run_dir)

    if next_task is None:
        return {
            "run_dir": str(run_dir),
            "status": state.status,
            "gate": gate,
            "task": None,
            "instruction": "No active verification task remains. Run workflow gate before final response.",
        }

    return {
        "run_dir": str(run_dir),
        "status": state.status,
        "gate": gate,
        "task": _task_payload(next_task),
        "action": "gather_or_grade_evidence",
        "required_source_levels": ["S", "A", "B", "C"],
        "suggested_queries": _suggested_queries(next_task, state.industry_name),
        "acceptance_criteria": [
            "Append only state-change events to events.jsonl; do not rewrite full input JSON.",
            "Use evidence.add with complete source_url, source_title, source_type, evidence_level, and as_of_date.",
            "Use company.update, layer.update, valuation.update, report.update, claim.downgrade, or task.update for other changes.",
            "Mark D/E material as lead or verification queue only; do not use it as a conclusion.",
            "Run industry-scout workflow next after appending events.",
            "Run industry-scout workflow gate before final response.",
        ],
        "append_path": str(append_path),
        "append_command": f"industry-scout workflow append {run_dir} EVENTS.jsonl",
        "next_command": f"industry-scout workflow next {run_dir}",
    }


def create_round(run_dir: Path, input_path: Path) -> ResearchState:
    report = load_report(input_path)
    rank_companies(report.key_companies)
    confidence, confidence_notes = assess_report_confidence(report)
    findings = review_report(report)

    state_path = run_dir / "state.json"
    if state_path.exists():
        state = ResearchState.from_dict(json.loads(state_path.read_text(encoding="utf-8")))
        round_number = state.current_round + 1
        created_at = state.created_at
    else:
        round_number = 1
        created_at = _now()
        state = ResearchState(
            project_id=slugify(report.industry_name),
            industry_name=report.industry_name,
            status="exploratory",
            current_round=0,
            report_confidence="unknown",
            input_path=str(input_path),
            created_at=created_at,
            updated_at=created_at,
        )

    round_id = f"round_{round_number:03d}"
    round_dir = run_dir / "rounds"
    round_dir.mkdir(parents=True, exist_ok=True)
    existing_tasks = {task.id: task for task in load_tasks(run_dir)}
    tasks = generate_verification_tasks(report, findings)
    for task in tasks:
        existing = existing_tasks.get(task.id)
        if existing:
            task.status = existing.status
            task.notes = existing.notes
    open_tasks = [task for task in tasks if task.status == "open"]
    status = "report-ready" if confidence == "report-ready" and not open_tasks else confidence
    markdown = generate_markdown_report(report) + render_tasks_markdown(tasks)

    _write_json(
        round_dir / f"{round_id}.json",
        {
            "round_id": round_id,
            "input_path": str(input_path),
            "report_confidence": confidence,
            "confidence_notes": confidence_notes,
            "review_findings": findings,
            "task_count": len(tasks),
        },
    )
    (round_dir / f"{round_id}.md").write_text(markdown, encoding="utf-8")
    (run_dir / "latest_report.md").write_text(markdown, encoding="utf-8")
    _write_json(run_dir / "tasks.json", [asdict(task) for task in tasks])

    state.status = status
    state.current_round = round_number
    state.report_confidence = confidence
    state.input_path = str(input_path)
    state.updated_at = _now()
    state.rounds.append(round_id)
    _write_json(state_path, asdict(state))
    (run_dir / "next_actions.md").write_text(render_next_actions_markdown(state, tasks), encoding="utf-8")
    return state


def start_workflow(run_dir: Path, input_path: Path) -> ResearchState:
    run_dir.mkdir(parents=True, exist_ok=True)
    if (run_dir / "state.json").exists():
        raise ValueError(f"Workflow run already exists: {run_dir}")
    _write_json(base_input_path(run_dir), read_json(input_path))
    events_path(run_dir).write_text("", encoding="utf-8")
    materialize_workflow_input(run_dir)
    return _create_workflow_round(run_dir)


def append_workflow_events(run_dir: Path, event_file: Path) -> int:
    if not base_input_path(run_dir).exists():
        raise ValueError(f"Workflow run is missing base_input.json: {run_dir}")
    return append_events(run_dir, event_file)


def materialize_workflow_input(run_dir: Path) -> Path:
    data = materialize_input(base_input_path(run_dir), events_path(run_dir))
    _write_json(current_input_path(run_dir), data)
    return current_input_path(run_dir)


def advance_workflow(run_dir: Path) -> ResearchState:
    materialize_workflow_input(run_dir)
    return _create_workflow_round(run_dir)


def workflow_payload(run_dir: Path) -> dict[str, Any]:
    state = load_state(run_dir)
    gate = evaluate_gate(run_dir)
    payload: dict[str, Any] = {
        "run_dir": str(run_dir),
        "current_round": state.current_round,
        "status": state.status,
        "report_confidence": state.report_confidence,
        "base_input": str(base_input_path(run_dir)),
        "events": str(events_path(run_dir)),
        "input_current": str(current_input_path(run_dir)),
        "latest_report": str(run_dir / "latest_report.md"),
        "tasks": str(run_dir / "tasks.json"),
        "next_actions": str(run_dir / "next_actions.md"),
        "gate": gate,
    }
    if not gate["can_finish"]:
        payload["next_brief"] = build_agent_brief(run_dir)
    return payload


def _create_workflow_round(run_dir: Path) -> ResearchState:
    state = create_round(run_dir, current_input_path(run_dir))
    _apply_task_update_events(run_dir)
    _refresh_state_after_task_updates(run_dir)
    return load_state(run_dir)


def _apply_task_update_events(run_dir: Path) -> None:
    updates = task_update_events(events_path(run_dir))
    if not updates:
        return
    tasks = load_tasks(run_dir)
    task_by_id = {task.id: task for task in tasks}
    for update in updates:
        task_id = str(update["id"])
        if task_id not in task_by_id:
            raise ValueError(f"Task not found for task.update event: {task_id}")
        task = task_by_id[task_id]
        if update.get("status"):
            task.status = str(update["status"])
        if update.get("note"):
            note = str(update["note"])
            if note not in task.notes:
                task.notes.append(note)
        for note in update.get("notes", []):
            note_text = str(note)
            if note_text not in task.notes:
                task.notes.append(note_text)
    _write_json(run_dir / "tasks.json", [asdict(task) for task in tasks])
    state = load_state(run_dir)
    (run_dir / "next_actions.md").write_text(render_next_actions_markdown(state, tasks), encoding="utf-8")


def _refresh_state_after_task_updates(run_dir: Path) -> None:
    state = load_state(run_dir)
    active_tasks = _active_tasks(load_tasks(run_dir))
    state.status = "report-ready" if state.report_confidence == "report-ready" and not active_tasks else state.report_confidence
    state.updated_at = _now()
    _write_json(run_dir / "state.json", asdict(state))


def load_state(run_dir: Path) -> ResearchState:
    return ResearchState.from_dict(json.loads((run_dir / "state.json").read_text(encoding="utf-8")))


def load_tasks(run_dir: Path) -> list[VerificationTask]:
    path = run_dir / "tasks.json"
    if not path.exists():
        return []
    return [VerificationTask.from_dict(item) for item in json.loads(path.read_text(encoding="utf-8"))]
