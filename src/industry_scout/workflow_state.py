from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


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


def now_utc() -> str:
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


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def allowed_runtime_roots() -> list[Path]:
    roots = [
        research_home() / "runs",
        Path(tempfile.gettempdir()).resolve(),
    ]
    tmpdir = os.getenv("TMPDIR")
    if tmpdir:
        roots.append(Path(tmpdir).expanduser().resolve())
    return list(dict.fromkeys(roots))


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def ensure_workflow_run_dir_allowed(run_dir: Path) -> None:
    if any(_is_relative_to(run_dir, root) for root in allowed_runtime_roots()):
        return
    roots = ", ".join(str(root) for root in allowed_runtime_roots())
    raise ValueError(f"Workflow run_dir must be under one of: {roots}")


def ensure_workflow_input_path_allowed(input_path: Path, run_dir: Path) -> None:
    root = project_root()
    path = input_path.resolve()
    allowed_repo_input = _is_relative_to(path, root / "examples") or _is_relative_to(path, root / "tests")
    allowed_runtime_input = _is_relative_to(path, run_dir) or any(_is_relative_to(path, root_path) for root_path in allowed_runtime_roots())
    if not _is_relative_to(path, root) or allowed_repo_input or allowed_runtime_input:
        return
    raise ValueError(
        "Temporary research inputs should live under the workflow run_dir or an allowed runtime root. "
        "Use examples/ for checked-in fixtures."
    )
