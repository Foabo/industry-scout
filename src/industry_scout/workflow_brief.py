from __future__ import annotations

from pathlib import Path
from typing import Any

from .workflow_gate import evaluate_gate
from .workflow_store import events_path, load_state, load_tasks
from .workflow_tasks import VerificationTask, active_tasks, blocking_tasks, task_payload


def suggested_queries(task: VerificationTask, industry_name: str) -> list[str]:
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
    candidates = blocking_tasks(tasks) or active_tasks(tasks)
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
        "task": task_payload(next_task),
        "action": "gather_or_grade_evidence",
        "required_source_levels": ["S", "A", "B", "C"],
        "suggested_queries": suggested_queries(next_task, state.industry_name),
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
