from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .events import read_json, write_json
from .models import IndustryReport
from .workflow_state import ResearchState
from .workflow_tasks import VerificationTask


def base_input_path(run_dir: Path) -> Path:
    return run_dir / "base_input.json"


def events_path(run_dir: Path) -> Path:
    return run_dir / "events.jsonl"


def current_input_path(run_dir: Path) -> Path:
    return run_dir / "input_current.json"


def state_path(run_dir: Path) -> Path:
    return run_dir / "state.json"


def tasks_path(run_dir: Path) -> Path:
    return run_dir / "tasks.json"


def next_actions_path(run_dir: Path) -> Path:
    return run_dir / "next_actions.md"


def latest_report_path(run_dir: Path) -> Path:
    return run_dir / "latest_report.md"


def rounds_dir(run_dir: Path) -> Path:
    return run_dir / "rounds"


def load_report(path: Path) -> IndustryReport:
    return IndustryReport.from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_state(run_dir: Path) -> ResearchState:
    return ResearchState.from_dict(json.loads(state_path(run_dir).read_text(encoding="utf-8")))


def load_tasks(run_dir: Path) -> list[VerificationTask]:
    path = tasks_path(run_dir)
    if not path.exists():
        return []
    return [VerificationTask.from_dict(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def write_state(run_dir: Path, state: ResearchState) -> None:
    write_json(state_path(run_dir), asdict(state))


def write_tasks(run_dir: Path, tasks: list[VerificationTask]) -> None:
    write_json(tasks_path(run_dir), [asdict(task) for task in tasks])


def write_round_summary(run_dir: Path, round_id: str, payload: dict[str, Any]) -> None:
    directory = rounds_dir(run_dir)
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory / f"{round_id}.json", payload)


def write_round_markdown(run_dir: Path, round_id: str, markdown: str) -> None:
    directory = rounds_dir(run_dir)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{round_id}.md").write_text(markdown, encoding="utf-8")
    latest_report_path(run_dir).write_text(markdown, encoding="utf-8")


def write_next_actions(run_dir: Path, markdown: str) -> None:
    next_actions_path(run_dir).write_text(markdown, encoding="utf-8")


def initialize_run_files(run_dir: Path, input_path: Path) -> None:
    write_json(base_input_path(run_dir), read_json(input_path))
    events_path(run_dir).write_text("", encoding="utf-8")
