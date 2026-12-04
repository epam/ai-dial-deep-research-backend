# Tasks

## 1. Preparation prompt

- [x] 1.1 In `PREP_AGENT_SYSTEM`, the rule on the latest actual value applies to a query that asks
  for the newest value of an indicator in any words, and says that the word "actual" in that plan
  item is not a qualifier; verify with a test in `tests/test_preparation_latest_value.py` that
  reads the rendered prompt
- [x] 1.2 Run `make format`, `make lint` and `make test`; verify that all three pass

## Workflow follow-up

- Sync the delta into `openspec/specs/clarification-and-plan-alignment/spec.md` and archive the
  change in the same pull request, as this repository does.
