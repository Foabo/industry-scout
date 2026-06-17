# Research State Machine

`industry-scout` treats research as a persistent loop, not a one-shot report.

## States

- `exploratory`: early mapping, many D/E leads or missing core evidence.
- `preliminary`: enough S/A/B/C evidence for a research memo, but open tasks remain.
- `report-ready`: key claims have cross-source support and review gates are closed.
- `monitoring`: report-ready thesis is being tracked for new evidence.

## Round Output

Each round writes files:

```text
~/.industry-scout/runs/{industry-name-slug}/
state.json
tasks.json
latest_report.md
next_actions.md
rounds/
  round_001.json
  round_001.md
  round_002.json
  round_002.md
```

Set `INDUSTRY_SCOUT_HOME` to change the default root. Use `--output` on `research-start` to override a single run directory.

## Loop

```text
thesis snapshot -> review gate -> verification tasks -> new evidence -> next round
```

Every verification task should link back to a claim and state how confirmation or disconfirmation changes confidence.

`research-run` is kept for compatibility. The preferred Agent path is the `workflow` command group:

```text
workflow start -> workflow gate -> workflow brief -> evidence update -> workflow next -> workflow gate
```

`workflow gate` is the hard stop. If `can_finish=false`, the Agent must continue with `workflow brief` or name the concrete blocker. It should not present the current snapshot as completed research.

`exploratory` and `preliminary` are continuation states. A one-round output is only a snapshot. It should not be presented as completed research unless the user explicitly asked for a quick scan, the budget is exhausted, or the remaining sources are unavailable, private, or paid.

## Agent Loop

Agent behavior:

```text
workflow start -> workflow gate -> workflow brief -> gather evidence -> update input JSON -> workflow next -> repeat
```

Stop only when:

- no high-priority open tasks remain;
- report confidence is `report-ready`;
- remaining tasks are monitoring items;
- the agent is blocked by unavailable sources, paid/private data, or user-imposed budget.

Do not present `next_actions.md` as the final output unless the task is explicitly to create a plan rather than complete research. If high-priority tasks remain open, the final answer must say the current output is a persisted research snapshot and must either continue the loop or name the concrete blocker.

Reports distinguish between:

- current-round conclusions supported by accepted evidence;
- follow-up monitoring tasks;
- conclusion-gating tasks that keep affected claims at `preliminary`;
- structured verification tasks written to `tasks.json`.
