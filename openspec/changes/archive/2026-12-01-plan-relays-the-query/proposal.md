## Why

The report places in Key Findings what the research query asks for, and everything else in
Additional context. That works only when the query holds exactly what the user asks for. The
preparation agent can drop part of a request when it restates it, such as one answer for each of
two groups merged into one answer, and it can add a list of topics that the user did not name.
Nothing said what the query must hold, and nothing said that a change the user makes after the
plan is presented goes into the query.

## What Changes

- The preparation agent's prompt defines the scope of a request as what to find and what to do
  with it, such as compare. Where to look and the formatting requests have rules of their own.
- The query keeps the whole scope, every question and every breakdown that the user asks for, and
  every requirement of the user on where to look. It adds no scope, no source, no formatting
  request, no caveat and no instruction of its own. The years of a period and a default period
  follow the rules on periods.
- When the user changes the scope or where to look, in any message, also after the plan is
  presented, the agent calls `update_query` with the changed query before it records the plan
  again. The `update_query` tool's description says so too.
- When the query limits where to look, the plan names only the data sources that the query
  allows, so that the rule "the plan MUST name a data source that plausibly covers the topic" does
  not contradict the query.
- The plan keeps its two jobs: it breaks down the query into steps, and it suggests the data
  sources where research can start. The rule that the plan adds
  no information that the query does not ask for, and the rule that the query and the plan keep
  what the user asked for, are removed.
- Each plan step keeps each requested item as the query states it, with no narrowing, qualifier
  or condition; a data source that the step names is not a qualifier. The plan may add at most one
  step of related context.

## Capabilities

### New Capabilities

### Modified Capabilities

- `clarification-and-plan-alignment`: a new requirement, "The research query keeps exactly what the
  user asks for"; a new requirement, "The plan breaks down the query and suggests where research
  starts"; the requirement "The plan covers each part of the query and keeps what the user asked
  for" is renamed to "The plan covers each part of the query" and loses the rules on what the query
  and the plan keep, which move to the query's requirement, and gains the rule that a plan step
  keeps each requested item as the query states it and that the plan adds at most one step of
  related context.

## Impact

- `src/dial_deep_research/app/preparation/prompts.py`: Stage 1, the opening of Stage 2, the rules
  on plan steps in Stage 2 and the bullet on changes in Stage 3 of `PREP_AGENT_SYSTEM`.
- `src/dial_deep_research/app/preparation/tools.py`: the description of `update_query`.
- No change to the inputs or outputs of a preparation LLM call.
