from __future__ import annotations

from pathlib import Path
from typing import Any

from .confidence import assess_report_confidence
from .events import append_events, materialize_input, task_update_events
from .report import generate_markdown_report
from .review import review_report
from .scoring import rank_companies
from .workflow_brief import build_agent_brief
from .workflow_gate import evaluate_gate
from .workflow_state import ResearchState, now_utc, slugify
from .workflow_store import (
    base_input_path,
    current_input_path,
    events_path,
    initialize_run_files,
    latest_report_path,
    load_report,
    load_state,
    load_tasks,
    next_actions_path,
    tasks_path,
    write_next_actions,
    write_round_markdown,
    write_round_summary,
    write_state,
    write_tasks,
)
from .workflow_tasks import active_tasks, generate_verification_tasks, render_next_actions_markdown, render_tasks_markdown


def create_round(run_dir: Path, input_path: Path) -> ResearchState:
    report = load_report(input_path)
    rank_companies(report.key_companies)
    confidence, confidence_notes = assess_report_confidence(report)
    findings = review_report(report)

    if (run_dir / "state.json").exists():
        state = load_state(run_dir)
        round_number = state.current_round + 1
        created_at = state.created_at
    else:
        round_number = 1
        created_at = now_utc()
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

    write_round_summary(
        run_dir,
        round_id,
        {
            "round_id": round_id,
            "input_path": str(input_path),
            "report_confidence": confidence,
            "confidence_notes": confidence_notes,
            "review_findings": findings,
            "task_count": len(tasks),
        },
    )
    write_round_markdown(run_dir, round_id, markdown)
    write_tasks(run_dir, tasks)

    state.status = status
    state.current_round = round_number
    state.report_confidence = confidence
    state.input_path = str(input_path)
    state.updated_at = now_utc()
    state.rounds.append(round_id)
    write_state(run_dir, state)
    write_next_actions(run_dir, render_next_actions_markdown(state, tasks))
    return state


def start_workflow(run_dir: Path, input_path: Path) -> ResearchState:
    run_dir.mkdir(parents=True, exist_ok=True)
    if (run_dir / "state.json").exists():
        raise ValueError(f"Workflow run already exists: {run_dir}")
    initialize_run_files(run_dir, input_path)
    materialize_workflow_input(run_dir)
    return create_workflow_round(run_dir)


def append_workflow_events(run_dir: Path, event_file: Path) -> int:
    if not base_input_path(run_dir).exists():
        raise ValueError(f"Workflow run is missing base_input.json: {run_dir}")
    return append_events(run_dir, event_file)


def materialize_workflow_input(run_dir: Path) -> Path:
    data = materialize_input(base_input_path(run_dir), events_path(run_dir))
    from .events import write_json

    write_json(current_input_path(run_dir), data)
    return current_input_path(run_dir)


def advance_workflow(run_dir: Path) -> ResearchState:
    materialize_workflow_input(run_dir)
    return create_workflow_round(run_dir)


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
        "latest_report": str(latest_report_path(run_dir)),
        "tasks": str(tasks_path(run_dir)),
        "next_actions": str(next_actions_path(run_dir)),
        "gate": gate,
    }
    if not gate["can_finish"]:
        payload["next_brief"] = build_agent_brief(run_dir)
    return payload


def create_workflow_round(run_dir: Path) -> ResearchState:
    state = create_round(run_dir, current_input_path(run_dir))
    apply_task_update_events(run_dir)
    refresh_state_after_task_updates(run_dir)
    return load_state(run_dir)


def apply_task_update_events(run_dir: Path) -> None:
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
    write_tasks(run_dir, tasks)
    state = load_state(run_dir)
    write_next_actions(run_dir, render_next_actions_markdown(state, tasks))


def refresh_state_after_task_updates(run_dir: Path) -> None:
    state = load_state(run_dir)
    active = active_tasks(load_tasks(run_dir))
    state.status = "report-ready" if state.report_confidence == "report-ready" and not active else state.report_confidence
    state.updated_at = now_utc()
    write_state(run_dir, state)
