# Proposal

## Why

The plan rule for the latest actual value of an indicator names three wordings: the latest, the
most recent and the current value. A user can ask for the newest value in other words, such as
"the last published value", and the plan can then repeat those words. Research reads the plan
literally and takes the last observation of the series, which can be a forecast.

A second rule works against the first one: a plan step keeps each requested item as the query
states it and adds no qualifier. The prompt does not say that the word "actual" is allowed, so the
preparation agent can read it as a qualifier and omit it.

## What Changes

- The rule applies when the query asks for the newest value of an indicator in any words, not only
  with "latest", "most recent" or "current".
- The preparation prompt says that the word "actual" in that plan item is not a qualifier, so the
  rule against added qualifiers does not remove it.
- Not changed: a query for a forecast, for a stated period, for a span of years or for the latest
  publication is planned as asked.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `clarification-and-plan-alignment`: the requirement "The plan asks for the latest actual value
  of an indicator" applies to every wording that asks for the newest value, and says that the word
  "actual" is not a qualifier added to a requested item.

## Impact

- Code: the prompt `PREP_AGENT_SYSTEM` in `src/dial_deep_research/app/preparation/prompts.py`.
- Tests: `tests/test_preparation_latest_value.py`, new.
- No configuration, schema or API changes.
- Not changed: the query check prompt `QUERY_REVIEW_SYSTEM` and the prompts of the research phase.
  Research reads "latest actual value" from the plan.
- Eval: the preparation eval needs to cover this behaviour.
