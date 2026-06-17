# Refactor Parity Contract

This project treats the following surfaces as behavior that must stay stable during structural refactors unless a migration task explicitly changes them.

## Public Interfaces

- CLI command names and arguments under `industry-scout`.
- Workflow payload keys returned by `workflow start`, `workflow next`, `workflow gate`, and `workflow brief`.
- Runtime files in a workflow run directory:
  - `base_input.json`
  - `events.jsonl`
  - `input_current.json`
  - `state.json`
  - `tasks.json`
  - `latest_report.md`
  - `next_actions.md`
  - `rounds/round_NNN.md`
  - `rounds/round_NNN.json`
- `industry_scout.research_loop` imports used by existing scripts and tests.
- `CONNECTORS` names: `edgar`, `news`, `patents`, `procurement`, `trade`.
- Evidence levels and claim-type rules.
- Report section order and headings.

## Parity Checks

- `tests/test_parity.py::test_example_report_output_stays_stable` fixes the generated Markdown for `examples/example_input.json`.
- `tests/test_parity.py::test_workflow_payload_contract_stays_stable` fixes the workflow payload shape without asserting dynamic timestamps.
- `tests/test_parity.py::test_connector_registry_contract_stays_stable` fixes connector registry names and minimal adapter interface.
- `tests/test_research_loop.py` covers workflow state, events, task status retention, gate policy, and workspace safety.
- `tests/test_sources.py` covers source connector mappings and injected HTTP adapters.

## Refactor Rules

- Move implementation behind the same public interface before changing behavior.
- Add or update a parity check before changing report text, workflow payloads, file names, or connector record fields.
- Keep migration tasks separate for CLI framework changes, model validation changes, and external data SDK changes.
