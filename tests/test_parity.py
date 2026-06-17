import hashlib
import json
from pathlib import Path

from industry_scout.cli import main
from industry_scout.models import IndustryReport
from industry_scout.report import generate_markdown_report
from industry_scout.research_loop import evaluate_gate, start_workflow, workflow_payload
from industry_scout.scoring import rank_companies
from industry_scout.sources import CONNECTORS


EXAMPLE_REPORT_SHA256 = "972df2307ae257e03038c0c450d3f43b2769045582df5d3a0191affe4064b89c"


def test_example_report_output_stays_stable():
    report = IndustryReport.from_dict(json.loads(Path("examples/example_input.json").read_text(encoding="utf-8")))
    rank_companies(report.key_companies)

    markdown = generate_markdown_report(report)

    assert hashlib.sha256(markdown.encode("utf-8")).hexdigest() == EXAMPLE_REPORT_SHA256


def test_workflow_payload_contract_stays_stable(tmp_path):
    run_dir = tmp_path / "run"
    input_path = Path("examples/example_input.json")

    start_workflow(run_dir, input_path)
    payload = workflow_payload(run_dir)
    gate = evaluate_gate(run_dir)

    assert set(payload) == {
        "run_dir",
        "current_round",
        "status",
        "report_confidence",
        "base_input",
        "events",
        "input_current",
        "latest_report",
        "tasks",
        "next_actions",
        "gate",
        "next_brief",
    }
    assert payload["current_round"] == 1
    assert payload["gate"]["reason"] == gate["reason"]
    assert payload["next_brief"]["action"] == "gather_or_grade_evidence"


def test_connector_registry_contract_stays_stable():
    assert sorted(CONNECTORS) == ["edgar", "news", "patents", "procurement", "trade"]
    for connector_cls in CONNECTORS.values():
        connector = connector_cls()
        assert callable(connector.fetch)
        assert connector.name
        assert connector.category
        assert connector.evidence_level


def test_cli_workflow_gate_strict_exit_code_stays_stable(tmp_path):
    run_dir = tmp_path / "run"
    start_workflow(run_dir, Path("examples/example_input.json"))

    assert main(["workflow", "gate", str(run_dir), "--strict"]) == 1
