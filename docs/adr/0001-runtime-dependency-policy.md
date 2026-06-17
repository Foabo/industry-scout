# ADR 0001: Runtime Dependency Policy

## Status

Accepted

## Context

`industry-scout` started with no runtime dependencies and used standard-library HTTP calls. That kept installation simple, but it also spread timeout, header, error, JSON, and request-method handling across source connectors.

The current refactor keeps public behavior stable while reducing repeated infrastructure code. The source connectors still target public/free data endpoints, and their record mappings remain project-owned because evidence level and claim wording are domain rules.

## Decision

Use `httpx` as the shared HTTP client for source connector transport.

Keep the following as separate migration tasks:

- CLI framework migration from `argparse` to Typer or Click.
- Dataclass model migration to Pydantic or another validation SDK.
- External data SDKs for SEC, patent, procurement, trade, or news data.
- Async or concurrent source fetching.

## Consequences

- Connector transport has one adapter module: `source_http.py`.
- Connector record creation has one helper module: `source_records.py`.
- Tests can inject fetcher/poster adapters without touching network.
- The package gains one runtime dependency, `httpx>=0.28`.
- Future SDK migrations must include parity tests for connector output fields and error behavior.
