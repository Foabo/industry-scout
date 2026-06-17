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
    advance_workflow,
    append_workflow_events,
    default_run_dir,
    ensure_workflow_input_path_allowed,
    ensure_workflow_run_dir_allowed,
    evaluate_gate,
    materialize_workflow_input,
    start_workflow,
    workflow_payload,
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


def _json_text(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _print_json(payload: Any) -> None:
    print(_json_text(payload))


def _write_or_print_text(text: str, output: str | None, message: str) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(message.format(output=output))
    else:
        print(text)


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
    _write_or_print_text(markdown, args.output, "Wrote report to {output}")
    return 0


def cmd_queries(args: argparse.Namespace) -> int:
    queries = generate_queries(args.industry, region=args.region, purpose=args.purpose)
    _print_json(queries)
    return 0


def cmd_source_plan(args: argparse.Namespace) -> int:
    _print_json(source_plan(args.industry, region=args.region, purpose=args.purpose))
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
    _write_or_print_text(payload, args.output, f"Wrote {len(records)} records to {{output}}")
    return 0


def cmd_intake(args: argparse.Namespace) -> int:
    records = load_source_records(Path(args.input))
    result = intake_source_records(
        records,
        supports_company=args.supports_company,
        supports_industry_layer=args.supports_industry_layer,
    )
    payload = intake_to_json(result)
    _write_or_print_text(payload, args.output, "Wrote intake result to {output}")
    return 0


def cmd_vector_add(args: argparse.Namespace) -> int:
    documents = documents_from_evidence_json(Path(args.input))
    append_documents(Path(args.store), documents)
    print(f"Added {len(documents)} documents to {args.store}")
    return 0


def cmd_vector_query(args: argparse.Namespace) -> int:
    results = query_documents(Path(args.store), args.query, limit=args.limit)
    _print_json(results)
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
    _print_json(payload)
    return 0


def cmd_workflow_start(args: argparse.Namespace) -> int:
    report = IndustryReport.from_dict(_load_json(Path(args.input)))
    run_dir = Path(args.output).expanduser() if args.output else default_run_dir(report.industry_name)
    try:
        ensure_workflow_run_dir_allowed(run_dir)
        ensure_workflow_input_path_allowed(Path(args.input), run_dir)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    start_workflow(run_dir, Path(args.input))
    _print_json(workflow_payload(run_dir))
    return 0


def cmd_workflow_next(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser()
    advance_workflow(run_dir)
    _print_json(workflow_payload(run_dir))
    return 0


def cmd_workflow_append(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser()
    count = append_workflow_events(run_dir, Path(args.events).expanduser())
    payload = {
        "run_dir": str(run_dir),
        "events_appended": count,
        "events": str(run_dir / "events.jsonl"),
        "next_command": f"industry-scout workflow next {run_dir}",
    }
    _print_json(payload)
    return 0


def cmd_workflow_materialize(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser()
    path = materialize_workflow_input(run_dir)
    payload = {"run_dir": str(run_dir), "input_current": str(path)}
    _print_json(payload)
    return 0


def cmd_workflow_gate(args: argparse.Namespace) -> int:
    payload = evaluate_gate(Path(args.run_dir).expanduser())
    _print_json(payload)
    if args.strict and not payload["can_finish"]:
        return 1
    return 0


def cmd_workflow_brief(args: argparse.Namespace) -> int:
    payload = workflow_payload(Path(args.run_dir).expanduser()).get("next_brief") or {
        "run_dir": str(Path(args.run_dir).expanduser()),
        "task": None,
        "instruction": "No active verification task remains. Run workflow gate before final response.",
    }
    _print_json(payload)
    return 0


def _add_core_commands(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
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

    review_parser = subparsers.add_parser("review", help="Run research quality review gate.")
    review_parser.add_argument("input")
    review_parser.set_defaults(func=cmd_review)

    confidence_parser = subparsers.add_parser("confidence", help="Assess report and company confidence.")
    confidence_parser.add_argument("input")
    confidence_parser.set_defaults(func=cmd_confidence)


def _add_source_commands(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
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


def _add_vector_commands(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    vector_add_parser = subparsers.add_parser("vector-add", help="Add evidence or source JSON to the local JSONL vector store.")
    vector_add_parser.add_argument("input")
    vector_add_parser.add_argument("--store", default=".industry_scout/vector_store.jsonl")
    vector_add_parser.set_defaults(func=cmd_vector_add)

    vector_query_parser = subparsers.add_parser("vector-query", help="Query the local JSONL vector store.")
    vector_query_parser.add_argument("query")
    vector_query_parser.add_argument("--store", default=".industry_scout/vector_store.jsonl")
    vector_query_parser.add_argument("--limit", type=int, default=5)
    vector_query_parser.set_defaults(func=cmd_vector_query)


def _add_workflow_commands(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    workflow_parser = subparsers.add_parser("workflow", help="Persistent Agent workflow with gate and execution brief.")
    workflow_subparsers = workflow_parser.add_subparsers(dest="workflow_command", required=True)

    workflow_start_parser = workflow_subparsers.add_parser("start", help="Start a workflow run and emit structured state.")
    workflow_start_parser.add_argument("input")
    workflow_start_parser.add_argument("--output", "-o")
    workflow_start_parser.set_defaults(func=cmd_workflow_start)

    workflow_next_parser = workflow_subparsers.add_parser("next", help="Materialize events and create the next workflow snapshot.")
    workflow_next_parser.add_argument("run_dir")
    workflow_next_parser.set_defaults(func=cmd_workflow_next)

    workflow_append_parser = workflow_subparsers.add_parser("append", help="Validate and append JSONL state-change events.")
    workflow_append_parser.add_argument("run_dir")
    workflow_append_parser.add_argument("events")
    workflow_append_parser.set_defaults(func=cmd_workflow_append)

    workflow_materialize_parser = workflow_subparsers.add_parser("materialize", help="Materialize input_current.json from base_input.json and events.jsonl.")
    workflow_materialize_parser.add_argument("run_dir")
    workflow_materialize_parser.set_defaults(func=cmd_workflow_materialize)

    workflow_gate_parser = workflow_subparsers.add_parser("gate", help="Return whether the workflow can produce a final answer.")
    workflow_gate_parser.add_argument("run_dir")
    workflow_gate_parser.add_argument("--strict", action="store_true", help="Exit non-zero when can_finish is false.")
    workflow_gate_parser.set_defaults(func=cmd_workflow_gate)

    workflow_brief_parser = workflow_subparsers.add_parser("brief", help="Return the next Agent execution package.")
    workflow_brief_parser.add_argument("run_dir")
    workflow_brief_parser.set_defaults(func=cmd_workflow_brief)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="industry-scout")
    subparsers = parser.add_subparsers(dest="command", required=True)
    _add_core_commands(subparsers)
    _add_source_commands(subparsers)
    _add_vector_commands(subparsers)
    _add_workflow_commands(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
