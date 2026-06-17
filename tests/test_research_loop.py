import json
from pathlib import Path

from industry_scout.cli import main
from industry_scout.research_loop import (
    build_agent_brief,
    advance_workflow,
    allowed_runtime_roots,
    append_workflow_events,
    classify_followup_task_type,
    default_run_dir,
    ensure_workflow_input_path_allowed,
    ensure_workflow_run_dir_allowed,
    evaluate_gate,
    load_state,
    load_tasks,
    project_root,
    start_workflow,
    workflow_payload,
)


def test_research_loop_persists_round_and_tasks(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Mock Persistent Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [
                    {
                        "name": "Mock Co",
                        "ticker": "MCK",
                        "exchange": "NYSE",
                        "country": "US",
                        "company_type": "control point candidate",
                        "industry_layer": "mock layer",
                        "why_it_matters": "Mock reason.",
                        "evidence_ids": ["e1"],
                        "demand_anchor": "Mock downstream demand.",
                        "reverse_supply_chain": ["demand", "layer", "Mock Co"],
                        "bottleneck_tests": ["Mock bottleneck test."],
                        "next_verification_steps": ["Verify mock customer evidence."],
                    }
                ],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": ["Mock risk."],
                "disconfirming_evidence": ["Mock disconfirming condition."],
                "evidence_appendix": [
                    {
                        "id": "e1",
                        "claim": "Mock Co participates in the mock layer.",
                        "source_title": "Mock filing",
                        "source_url": "https://example.com",
                        "source_type": "filing",
                        "evidence_level": "B",
                        "as_of_date": "2026-01-01",
                        "supports_company": True,
                        "supports_industry_layer": True,
                    }
                ],
                "next_steps": ["Verify mock customer evidence."],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    state = start_workflow(run_dir, input_path)
    assert state.current_round == 1
    assert (run_dir / "state.json").exists()
    assert (run_dir / "base_input.json").exists()
    assert (run_dir / "events.jsonl").exists()
    assert (run_dir / "input_current.json").exists()
    assert (run_dir / "rounds" / "round_001.md").exists()
    assert "## 14. 结构化验证任务" in (run_dir / "rounds" / "round_001.md").read_text(encoding="utf-8")
    assert (run_dir / "next_actions.md").exists()
    assert "Priority Tasks" in (run_dir / "next_actions.md").read_text(encoding="utf-8")
    assert (run_dir / "latest_report.md").exists()
    tasks = load_tasks(run_dir)
    assert tasks

    event_file = tmp_path / "events.jsonl"
    event_file.write_text(
        json.dumps({"type": "task.update", "payload": {"id": tasks[0].id, "status": "done", "note": "verified"}}) + "\n",
        encoding="utf-8",
    )
    assert append_workflow_events(run_dir, event_file) == 1

    second_state = advance_workflow(run_dir)
    assert second_state.current_round == 2
    assert load_state(run_dir).rounds == ["round_001", "round_002"]
    assert load_tasks(run_dir)[0].status == "done"
    assert "verified" in load_tasks(run_dir)[0].notes


def test_default_run_dir_uses_fixed_home(monkeypatch, tmp_path):
    monkeypatch.setenv("INDUSTRY_SCOUT_HOME", str(tmp_path / "home"))
    assert default_run_dir("AI Data Center Liquid Cooling") == tmp_path / "home" / "runs" / "ai-data-center-liquid-cooling"


def test_workflow_run_dir_allows_fixed_home(monkeypatch, tmp_path):
    monkeypatch.setenv("INDUSTRY_SCOUT_HOME", str(tmp_path / "home"))
    run_dir = default_run_dir("Allowed Industry")

    ensure_workflow_run_dir_allowed(run_dir)

    assert Path(tmp_path / "home" / "runs") in allowed_runtime_roots()


def test_workflow_input_rejects_repo_root_temp_json(tmp_path):
    blocked_input = project_root() / "cpo_supply_chain_input.json"

    try:
        ensure_workflow_input_path_allowed(blocked_input, tmp_path / "run")
    except ValueError as exc:
        assert "Temporary research inputs" in str(exc)
    else:
        raise AssertionError("repo root temporary input should be rejected")


def test_cli_workflow_rejects_repo_root_run_dir(monkeypatch, capsys):
    monkeypatch.chdir(project_root())

    exit_code = main(["workflow", "start", "examples/example_input.json", "--output", "."])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "Workflow run_dir must be under one of" in captured.err


def test_workflow_event_materialization_updates_current_input(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Event Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [
                    {
                        "name": "Event Co",
                        "ticker": "EVT",
                        "exchange": "NYSE",
                        "country": "US",
                        "company_type": "candidate",
                        "industry_layer": "mock layer",
                        "why_it_matters": "Initial claim.",
                        "evidence_ids": [],
                    }
                ],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": [],
                "disconfirming_evidence": [],
                "evidence_appendix": [],
                "next_steps": [],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    start_workflow(run_dir, input_path)
    event_file = tmp_path / "events.jsonl"
    event_file.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "type": "evidence.add",
                        "payload": {
                            "id": "ev-new",
                            "claim": "Event Co participates in the event industry.",
                            "source_title": "Event Co filing",
                            "source_url": "https://example.com/event",
                            "source_type": "filing",
                            "evidence_level": "B",
                            "as_of_date": "2026-01-01",
                            "supports_company": True,
                            "supports_industry_layer": False,
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "company.update",
                        "payload": {
                            "name": "Event Co",
                            "fields": {
                                "demand_anchor": "Verified demand.",
                                "reverse_supply_chain": ["demand", "layer", "Event Co"],
                                "evidence_ids": ["ev-new"],
                            },
                        },
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    append_workflow_events(run_dir, event_file)
    advance_workflow(run_dir)

    current = json.loads((run_dir / "input_current.json").read_text(encoding="utf-8"))
    assert current["evidence_appendix"][0]["id"] == "ev-new"
    assert current["key_companies"][0]["demand_anchor"] == "Verified demand."
    assert current["key_companies"][0]["evidence_ids"] == ["ev-new"]


def test_workflow_gate_blocks_conclusion_tasks(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Gate Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": [],
                "disconfirming_evidence": [],
                "evidence_appendix": [],
                "next_steps": ["验证核心客户收入是否来自该行业。"],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    start_workflow(run_dir, input_path)

    gate = evaluate_gate(run_dir)

    assert gate["can_finish"] is False
    assert gate["reason"] == "conclusion_blocker_open"
    assert gate["blocking_task_count"] >= 1
    assert any(task["task_type"] == "conclusion_blocker" for task in gate["blocking_tasks"])


def test_workflow_brief_returns_next_agent_package(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Brief Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": [],
                "disconfirming_evidence": [],
                "evidence_appendix": [],
                "next_steps": ["验证关键供应商认证周期。"],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    start_workflow(run_dir, input_path)

    brief = build_agent_brief(run_dir)

    assert brief["action"] == "gather_or_grade_evidence"
    assert brief["task"]["task_type"] == "conclusion_blocker"
    assert brief["required_source_levels"] == ["S", "A", "B", "C"]
    assert brief["append_path"].endswith("events.jsonl")
    assert "workflow append" in brief["append_command"]
    assert brief["next_command"].endswith(f"workflow next {run_dir}")


def test_workflow_payload_includes_gate_and_next_brief(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Payload Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": [],
                "disconfirming_evidence": [],
                "evidence_appendix": [],
                "next_steps": ["验证核心客户。"],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    start_workflow(run_dir, input_path)

    payload = workflow_payload(run_dir)

    assert payload["gate"]["can_finish"] is False
    assert payload["next_brief"]["task"]["task_type"] == "conclusion_blocker"
    assert payload["events"].endswith("events.jsonl")


def test_english_revenue_and_design_win_tasks_are_blockers():
    assert classify_followup_task_type("Verify CPO-specific revenue exposure and design-win evidence.") == "conclusion_blocker"
    assert classify_followup_task_type("Check customer qualification and production ramp.") == "conclusion_blocker"


def test_gate_does_not_block_final_on_valuation_gap_only(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Valuation Gap Industry",
                "scope": "mock",
                "region": "global",
                "time_horizon": "12 months",
                "research_purpose": "test",
                "one_sentence_thesis": "Mock thesis.",
                "industry_definition": "Mock definition.",
                "why_now": "Mock now.",
                "value_chain_layers": [],
                "key_companies": [],
                "overlooked_companies": [],
                "catalysts": [],
                "risks": [],
                "disconfirming_evidence": [],
                "evidence_appendix": [],
                "next_steps": ["补充 PE 和 EPS 估值数据。"],
            }
        ),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    start_workflow(run_dir, input_path)
    state = load_state(run_dir)
    state.status = "report-ready"
    state.report_confidence = "report-ready"
    (run_dir / "state.json").write_text(json.dumps(state.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    gate = evaluate_gate(run_dir)

    assert gate["can_finish_final"] is True
    assert gate["can_finish_snapshot"] is True
    assert gate["blocking_task_count"] == 0
    assert gate["non_blocking_open_tasks"][0]["task_type"] == "valuation_gap"
