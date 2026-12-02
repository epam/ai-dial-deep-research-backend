# Proposal

## Why

Deep Research does not know its limits. On a broad request, research keeps going until the
research-agent's conversation fills the model's context window. The turn then fails with "The
request exceeds the maximum context length of the AI model", or the run hangs or finishes at a very
high cost, and the user gets no partial result. Users may ask broad questions, and rejecting them is
not Deep Research's job, so the turn must end with a report instead of a failure (GitHub issue
#134).

## What Changes

- Research stops ("winds down") when the run reaches one of two limits, and the report is written
  from the findings research has so far:
  - **Time:** research has run for `max_research_minutes` in this turn (default 60). The clock
    starts when the research graph starts in the turn, so a resumed run starts its own clock.
  - **Context:** research-agent's next model call would send at least
    `max_research_context_fraction` of the model's context window (default 0.75). The rest of the
    window is the margin for the report calls, which add their own instructions and the draft to
    the findings.
- Research checks the limits before every research-agent model call and before every
  research-review call. Once a limit is reached, no further research-agent or research-review call
  starts in the turn. The graph goes to the report node, and the report loop runs as usual.
- The app reads the model's context window from DIAL Core, once per research run. When DIAL Core
  reports no limit for the model, or the read fails, the context check is off for that run and a
  WARNING is logged. The time check still applies, and the turn does not fail.
- The graph state records which limit stopped research. The research record persists it, so a run
  resumed at the report or the report review still knows that research stopped early.
- After a stop, the writer's system prompt, the blind review's system prompt and the grounded
  review's instructions take a stop variant, which says that research stopped before it finished.
  Where a rule tells the writer to say that no source gives an item, the report says instead that it
  does not cover the item. Without this, Source selection, rule 10 "When to say that evidence is
  missing" and the other rules that give such an instruction would make the report claim that no
  source gives an item that research never searched for. Excluded content stays unmentioned, and
  evidence that a failed tool could not retrieve is still stated as not retrieved.
- After a stop, the app puts a fixed note at the top of the delivered report, set per channel by
  `research_stopped_note`. The note says that the research stopped at a limit and that the report
  may not cover the whole request. This follows constitution principle 11 "The user knows what
  happens".
- A `[RESEARCH STOPPED]` debug stage and an INFO log record say which limit stopped research, with
  the measured value beside the limit.
- Research that never reaches a limit runs exactly as it does today.

## Capabilities

### New Capabilities

- `research-wind-down`: the two research limits and their properties, where research checks them,
  how the context window and the size of the next call are measured, the stop the graph records,
  what the report calls are told after a stop, the note the reader sees, and the stage and log
  record that report the stop.

### Modified Capabilities

- `research-execution`: the graph routes to the report node after a stop. A research-agent
  iteration also ends when the wind-down stops it, not only on `finish_iteration`. The note at the
  top of a stopped run's report is a second addition to the delivered text, beside the citation
  step, and outside the draft. The LLM-call inventory gives the writer's system prompt, the blind
  review's system prompt and the grounded review's instructions a stop variant. A stop on the last
  permitted iteration replaces the exhausted-budget stage. Research-review makes no call after a
  stop, and the research limits can end research-agent's loop before the step budget does.
- `report-composition`: "Reports carry no meta-annotations about the research process" covers the
  items that a stopped research did not reach: the report states that it does not cover them, and
  does not say why. In "Reports contain no calculations", a computed figure after a stop is stated
  as not covered. "A review ↔ revise loop enforces the report rules before delivery" permits the
  note beside the citation step.
- `report-citations`: "A citation step runs on the settled report before delivery" names the note
  as the one other addition to the delivered text.
- `dial-agent-with-mcp`: "Assistant message content contains only model text" names the note as
  the one text of the app's own in the content, and research-review opens no activity stage when it
  starts after a stop.
- `source-selection`: after a stop, rule 9 "Nearest matches when no exact match exists" and rule 10
  "When to say that evidence is missing" take the "does not cover" statement.
- `faithful-relay`: after a stop, rule 2 "No conclusion that no source states", rule 8 "The
  limitation stated where evidence is missing" and rule 9 "Qualifying context next to its value"
  take the "does not cover" statement, the grounded review's instructions take their stop variant,
  and the scenario "A configured section asking for implications" applies to a run with no stop.
- `prohibited-content`: after a stop, the Removal rule's statement that the sources do not give a
  figure takes the "does not cover" statement, and excluded content stays unmentioned.
- `research-resume`: the research record holds the stop.
- `debug-stages`: the `[RESEARCH STOPPED]` stage is a debug stage.
- `logging-policy`: the INFO request skeleton gains the research-stopped event, which takes the
  place of the budget-exhausted event on a stop, and the failed read of the context window is a
  WARNING.
- `application-config-schema`: the application properties model lists the three new properties.

## Impact

- Code: `app/research/` (a middleware on research-agent that applies the image budget and checks
  the limits, in place of `ImageBudgetMiddleware` there; the research-review node, the routers, the
  graph state, the report and review prompts, the runner's delivery and its new stage),
  `app/research/snapshot.py` (the new record field, with a default so older records still read),
  `app/completion.py` (passes the turn's `AsyncDial` to the research runner), `app_properties.py`
  (three new properties with defaults), `utils/dial_stages.py`, and the place that reads the
  model's limits from DIAL Core through `aidial_client`.
- Configuration: three new application properties, all with defaults. No env var changes, so the
  README environment-variables table and `dial_conf/core/applications-template.json` stay as they
  are. `docs/generated-app-schema.json` is regenerated.
- Docs: `docs/architecture.md`: the graph diagram, the routing sentence and the state table; the
  paragraph on how a research-agent iteration ends, with its spec quote; the Research-review,
  Iteration cap, Report node, Debug stages, Activity stage and Step budget bullets; and a new bullet
  for the two research limits.
- DIAL Core: one more read per research run, `GET openai/models/{deployment}`.
- Evals: the eval needs to cover a run that stops at each limit, and the report that such a run
  delivers.
- Known limit: a report after a stop does not fully answer a broad request. The note at the top of
  the report tells the reader so.
