import json

from industry_scout.research_loop import (
    build_agent_brief,
    create_round,
    default_run_dir,
    evaluate_gate,
    load_state,
    load_tasks,
    run_until_blocked,
    update_task,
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
    state = create_round(run_dir, input_path)
    assert state.current_round == 1
    assert (run_dir / "state.json").exists()
    assert (run_dir / "rounds" / "round_001.md").exists()
    assert "## 14. 结构化验证任务" in (run_dir / "rounds" / "round_001.md").read_text(encoding="utf-8")
    assert (run_dir / "next_actions.md").exists()
    assert "Priority Tasks" in (run_dir / "next_actions.md").read_text(encoding="utf-8")
    assert (run_dir / "latest_report.md").exists()
    tasks = load_tasks(run_dir)
    assert tasks

    updated = update_task(run_dir, tasks[0].id, "done", note="verified")
    assert updated.status == "done"
    assert "verified" in updated.notes

    second_state = create_round(run_dir, input_path)
    assert second_state.current_round == 2
    assert load_state(run_dir).rounds == ["round_001", "round_002"]
    assert load_tasks(run_dir)[0].status == "done"
    assert "verified" in load_tasks(run_dir)[0].notes


def test_default_run_dir_uses_fixed_home(monkeypatch, tmp_path):
    monkeypatch.setenv("INDUSTRY_SCOUT_HOME", str(tmp_path / "home"))
    assert default_run_dir("AI Data Center Liquid Cooling") == tmp_path / "home" / "runs" / "ai-data-center-liquid-cooling"


def test_run_until_blocked_stops_with_open_tasks(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_text(
        json.dumps(
            {
                "industry_name": "Blocked Industry",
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
                "next_steps": ["Verify one core claim."],
            }
        ),
        encoding="utf-8",
    )
    state = run_until_blocked(tmp_path / "run", input_path, max_rounds=5)
    assert state.current_round == 1
    assert load_tasks(tmp_path / "run")[0].status == "open"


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
    create_round(run_dir, input_path)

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
    create_round(run_dir, input_path)

    brief = build_agent_brief(run_dir)

    assert brief["action"] == "gather_or_grade_evidence"
    assert brief["task"]["task_type"] == "conclusion_blocker"
    assert brief["required_source_levels"] == ["S", "A", "B", "C"]
    assert brief["write_back_path"].endswith("input_round_002.json")
    assert "workflow next" in brief["next_command"]
