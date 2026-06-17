from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .intake import intake_source_records, intake_to_json, load_source_records
from .confidence import assess_company_confidence, assess_report_confidence
from .models import IndustryReport
from .report import generate_markdown_report
from .review import review_report
from .research_loop import (
    build_agent_brief,
    create_round,
    default_run_dir,
    evaluate_gate,
    load_state,
    load_tasks,
    run_until_blocked,
    update_task,
)
from .scoring import rank_companies
from .search_queries import generate_queries
from .sources import CONNECTORS, SourceFetchError, records_to_json, source_plan
from .validation import validate_report
from .vector_store import append_documents, documents_from_evidence_json, query_documents


def _load_json(path: Path) -> dict[str, Any]:
    if path.suffix.lower() not in {".json"}:
        raise SystemExit("MVP only supports JSON input. Convert YAML to JSON first.")
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def cmd_validate(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    warnings = validate_report(report)
    if warnings:
        print("Validation warnings:")
        for warning in warnings:
            print(f"- {warning}")
    else:
        print("Validation passed with no warnings.")
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    ranked = rank_companies(report.key_companies + report.overlooked_companies)
    for index, company in enumerate(ranked, start=1):
        print(f"{index}. {company.name} | {company.ticker or 'N/A'} | {company.total_score:.2f} | {company.industry_layer}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    rank_companies(report.key_companies)
    markdown = generate_markdown_report(report)
    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8")
        print(f"Wrote report to {args.output}")
    else:
        print(markdown)
    return 0


def cmd_queries(args: argparse.Namespace) -> int:
    queries = generate_queries(args.industry, region=args.region, purpose=args.purpose)
    print(json.dumps(queries, ensure_ascii=False, indent=2))
    return 0


def cmd_source_plan(args: argparse.Namespace) -> int:
    print(json.dumps(source_plan(args.industry, region=args.region, purpose=args.purpose), ensure_ascii=False, indent=2))
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    connector_cls = CONNECTORS[args.source]
    connector = connector_cls()
    try:
        if args.source == "news":
            records = connector.fetch(args.query, limit=args.limit, api_url=args.api_url, api_key_env=args.api_key_env)
        else:
            records = connector.fetch(args.query, limit=args.limit)
    except SourceFetchError as exc:
        print(f"Fetch failed: {exc}", file=sys.stderr)
        return 2
    payload = records_to_json(records)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
        print(f"Wrote {len(records)} records to {args.output}")
    else:
        print(payload)
    return 0


def cmd_intake(args: argparse.Namespace) -> int:
    records = load_source_records(Path(args.input))
    result = intake_source_records(
        records,
        supports_company=args.supports_company,
        supports_industry_layer=args.supports_industry_layer,
    )
    payload = intake_to_json(result)
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
        print(f"Wrote intake result to {args.output}")
    else:
        print(payload)
    return 0


def cmd_vector_add(args: argparse.Namespace) -> int:
    documents = documents_from_evidence_json(Path(args.input))
    append_documents(Path(args.store), documents)
    print(f"Added {len(documents)} documents to {args.store}")
    return 0


def cmd_vector_query(args: argparse.Namespace) -> int:
    results = query_documents(Path(args.store), args.query, limit=args.limit)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    findings = review_report(report)
    for finding in findings:
        print(f"- {finding}")
    return 0


def cmd_confidence(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    report_confidence, report_notes = assess_report_confidence(report)
    payload = {
        "report_confidence": report_confidence,
        "report_notes": report_notes,
        "companies": [
            {
                "name": company.name,
                "confidence": assess_company_confidence(company, report.evidence_appendix)[0],
                "notes": assess_company_confidence(company, report.evidence_appendix)[1],
            }
            for company in report.key_companies
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_research_start(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    run_dir = Path(args.output).expanduser() if args.output else default_run_dir(report.industry_name)
    state = create_round(run_dir, Path(args.input))
    print(f"Started research run: {run_dir}")
    print(f"Round: {state.current_round} | status: {state.status} | confidence: {state.report_confidence}")
    print(f"Latest report: {run_dir / 'latest_report.md'}")
    print(f"Tasks: {run_dir / 'tasks.json'}")
    print(f"Next actions: {run_dir / 'next_actions.md'}")
    open_tasks = [task for task in load_tasks(run_dir) if task.status == "open"]
    if open_tasks:
        print("Snapshot only: open verification tasks require AI/researcher evidence work before this can be treated as completed research.")
    return 0


def cmd_research_next(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    state = load_state(run_dir)
    input_path = Path(args.input or state.input_path)
    new_state = create_round(run_dir, input_path)
    print(f"Created round {new_state.current_round}: {run_dir / 'rounds' / f'round_{new_state.current_round:03d}.md'}")
    print(f"status: {new_state.status} | confidence: {new_state.report_confidence}")
    print(f"Next actions: {run_dir / 'next_actions.md'}")
    return 0


def cmd_research_run(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    run_dir = Path(args.output).expanduser() if args.output else default_run_dir(report.industry_name)
    state = run_until_blocked(run_dir, Path(args.input), max_rounds=args.max_rounds)
    open_tasks = [task for task in load_tasks(run_dir) if task.status == "open"]
    print(f"Research run: {run_dir}")
    print(f"Round snapshots written: {state.current_round} | status: {state.status} | confidence: {state.report_confidence}")
    print(f"Latest report: {run_dir / 'latest_report.md'}")
    print(f"Next actions: {run_dir / 'next_actions.md'}")
    if open_tasks:
        print(f"Continuation required: {len(open_tasks)} open verification tasks remain. Complete next_actions.md, update the input JSON, then run research-next.")
    return 0


def cmd_research_status(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    state = load_state(run_dir)
    tasks = load_tasks(run_dir)
    open_tasks = [task for task in tasks if task.status == "open"]
    payload = {
        "project_id": state.project_id,
        "industry_name": state.industry_name,
        "status": state.status,
        "current_round": state.current_round,
        "report_confidence": state.report_confidence,
        "rounds": state.rounds,
        "task_count": len(tasks),
        "open_task_count": len(open_tasks),
        "high_priority_open_tasks": [task.id for task in open_tasks if task.priority == "high"],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_workflow_start(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    run_dir = Path(args.output).expanduser() if args.output else default_run_dir(report.industry_name)
    state = create_round(run_dir, Path(args.input))
    payload = {
        "run_dir": str(run_dir),
        "current_round": state.current_round,
        "status": state.status,
        "report_confidence": state.report_confidence,
        "latest_report": str(run_dir / "latest_report.md"),
        "tasks": str(run_dir / "tasks.json"),
        "next_actions": str(run_dir / "next_actions.md"),
        "gate": evaluate_gate(run_dir),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_workflow_next(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser()
    state = load_state(run_dir)
    input_path = Path(args.input or state.input_path).expanduser()
    new_state = create_round(run_dir, input_path)
    payload = {
        "run_dir": str(run_dir),
        "current_round": new_state.current_round,
        "status": new_state.status,
        "report_confidence": new_state.report_confidence,
        "round_report": str(run_dir / "rounds" / f"round_{new_state.current_round:03d}.md"),
        "gate": evaluate_gate(run_dir),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_workflow_gate(args: argparse.Namespace) -> int:
    payload = evaluate_gate(Path(args.run_dir).expanduser())
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.strict and not payload["can_finish"]:
        return 1
    return 0


def cmd_workflow_brief(args: argparse.Namespace) -> int:
    payload = build_agent_brief(Path(args.run_dir).expanduser())
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_task_update(args: argparse.Namespace) -> int:
    task = update_task(Path(args.run_dir), args.task_id, args.status, note=args.note or "")
    print(json.dumps(task.__dict__, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="industry-scout")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="Validate structured industry input.")
    validate_parser.add_argument("input")
    validate_parser.set_defaults(func=cmd_validate)

    score_parser = subparsers.add_parser("score", help="Score and rank company candidates.")
    score_parser.add_argument("input")
    score_parser.set_defaults(func=cmd_score)

    report_parser = subparsers.add_parser("report", help="Generate a Markdown report.")
    report_parser.add_argument("input")
    report_parser.add_argument("--output", "-o")
    report_parser.set_defaults(func=cmd_report)

    queries_parser = subparsers.add_parser("queries", help="Generate search query playbook.")
    queries_parser.add_argument("industry")
    queries_parser.add_argument("--region", default="global")
    queries_parser.add_argument("--purpose", default="research")
    queries_parser.set_defaults(func=cmd_queries)

    source_plan_parser = subparsers.add_parser("source-plan", help="Generate prioritized source connector plan.")
    source_plan_parser.add_argument("industry")
    source_plan_parser.add_argument("--region", default="global")
    source_plan_parser.add_argument("--purpose", default="research")
    source_plan_parser.set_defaults(func=cmd_source_plan)

    fetch_parser = subparsers.add_parser("fetch", help="Fetch source records from a free/public connector.")
    fetch_parser.add_argument("source", choices=sorted(CONNECTORS))
    fetch_parser.add_argument("query", help="CIK for edgar, HS code for trade, keyword for other connectors.")
    fetch_parser.add_argument("--limit", type=int, default=10)
    fetch_parser.add_argument("--output", "-o")
    fetch_parser.add_argument("--api-url", help="Optional news/search API endpoint. News only.")
    fetch_parser.add_argument("--api-key-env", help="Environment variable containing API key. News only.")
    fetch_parser.set_defaults(func=cmd_fetch)

    intake_parser = subparsers.add_parser("intake", help="Gate fetched source records into conclusion, lead, and verification queues.")
    intake_parser.add_argument("input")
    intake_parser.add_argument("--output", "-o")
    intake_parser.add_argument("--supports-company", action="store_true")
    intake_parser.add_argument("--supports-industry-layer", action="store_true")
    intake_parser.set_defaults(func=cmd_intake)

    vector_add_parser = subparsers.add_parser("vector-add", help="Add evidence or source JSON to the local JSONL vector store.")
    vector_add_parser.add_argument("input")
    vector_add_parser.add_argument("--store", default=".industry_scout/vector_store.jsonl")
    vector_add_parser.set_defaults(func=cmd_vector_add)

    vector_query_parser = subparsers.add_parser("vector-query", help="Query the local JSONL vector store.")
    vector_query_parser.add_argument("query")
    vector_query_parser.add_argument("--store", default=".industry_scout/vector_store.jsonl")
    vector_query_parser.add_argument("--limit", type=int, default=5)
    vector_query_parser.set_defaults(func=cmd_vector_query)

    review_parser = subparsers.add_parser("review", help="Run research quality review gate.")
    review_parser.add_argument("input")
    review_parser.set_defaults(func=cmd_review)

    confidence_parser = subparsers.add_parser("confidence", help="Assess report and company confidence.")
    confidence_parser.add_argument("input")
    confidence_parser.set_defaults(func=cmd_confidence)

    research_start_parser = subparsers.add_parser("research-start", help="Start a persistent multi-round research run.")
    research_start_parser.add_argument("input")
    research_start_parser.add_argument("--output", "-o")
    research_start_parser.set_defaults(func=cmd_research_start)

    research_run_parser = subparsers.add_parser("research-run", help="Run research rounds until evidence work is required.")
    research_run_parser.add_argument("input")
    research_run_parser.add_argument("--output", "-o")
    research_run_parser.add_argument("--max-rounds", type=int, default=3)
    research_run_parser.set_defaults(func=cmd_research_run)

    research_next_parser = subparsers.add_parser("research-next", help="Create the next persisted research round.")
    research_next_parser.add_argument("run_dir")
    research_next_parser.add_argument("--input", help="Updated report JSON. Defaults to the prior input path.")
    research_next_parser.set_defaults(func=cmd_research_next)

    research_status_parser = subparsers.add_parser("research-status", help="Show persistent research run status.")
    research_status_parser.add_argument("run_dir")
    research_status_parser.set_defaults(func=cmd_research_status)

    workflow_parser = subparsers.add_parser("workflow", help="Persistent Agent workflow with gate and execution brief.")
    workflow_subparsers = workflow_parser.add_subparsers(dest="workflow_command", required=True)

    workflow_start_parser = workflow_subparsers.add_parser("start", help="Start a workflow run and emit structured state.")
    workflow_start_parser.add_argument("input")
    workflow_start_parser.add_argument("--output", "-o")
    workflow_start_parser.set_defaults(func=cmd_workflow_start)

    workflow_next_parser = workflow_subparsers.add_parser("next", help="Create the next workflow snapshot from updated input.")
    workflow_next_parser.add_argument("run_dir")
    workflow_next_parser.add_argument("--input", help="Updated report JSON. Defaults to the prior input path.")
    workflow_next_parser.set_defaults(func=cmd_workflow_next)

    workflow_gate_parser = workflow_subparsers.add_parser("gate", help="Return whether the workflow can produce a final answer.")
    workflow_gate_parser.add_argument("run_dir")
    workflow_gate_parser.add_argument("--strict", action="store_true", help="Exit non-zero when can_finish is false.")
    workflow_gate_parser.set_defaults(func=cmd_workflow_gate)

    workflow_brief_parser = workflow_subparsers.add_parser("brief", help="Return the next Agent execution package.")
    workflow_brief_parser.add_argument("run_dir")
    workflow_brief_parser.set_defaults(func=cmd_workflow_brief)

    task_update_parser = subparsers.add_parser("task-update", help="Update a verification task status.")
    task_update_parser.add_argument("run_dir")
    task_update_parser.add_argument("task_id")
    task_update_parser.add_argument("--status", required=True, choices=["open", "in_progress", "blocked", "done", "dropped"])
    task_update_parser.add_argument("--note")
    task_update_parser.set_defaults(func=cmd_task_update)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
