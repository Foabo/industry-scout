from __future__ import annotations

from pathlib import Path
from typing import Any

from .workflow_store import load_state, load_tasks
from .workflow_tasks import active_tasks, blocking_tasks, task_payload


def evaluate_gate(run_dir: Path) -> dict[str, Any]:
    state = load_state(run_dir)
    tasks = load_tasks(run_dir)
    active = active_tasks(tasks)
    blocking = blocking_tasks(tasks)
    blocked = [task for task in tasks if task.status == "blocked"]
    monitoring = [task for task in active if task.task_type == "monitoring"]
    non_blocking = [task for task in active if task not in blocking]

    can_finish_final = state.status == "report-ready" and not blocking
    can_finish_snapshot = state.current_round > 0
    can_finish = can_finish_final
    can_stop = can_finish_final or can_finish_snapshot or (not active and bool(blocked))

    if can_finish_final:
        reason = "report_ready"
    elif blocking:
        reason = "conclusion_blocker_open"
    elif state.status != "report-ready":
        reason = "report_not_ready"
    elif monitoring and len(monitoring) == len(active):
        reason = "monitoring_only"
        can_stop = True
    elif blocked and not active:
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
        "active_task_count": len(active),
        "blocking_task_count": len(blocking),
        "blocking_tasks": [task_payload(task) for task in blocking],
        "non_blocking_open_tasks": [task_payload(task) for task in non_blocking],
        "open_tasks": [task_payload(task) for task in active],
        "next_command": None if can_finish_final else f"industry-scout workflow brief {run_dir}",
    }
