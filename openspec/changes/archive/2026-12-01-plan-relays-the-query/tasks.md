## 1. Preparation prompt

- [x] 1.1 Stage 2 of the preparation agent's prompt says that the plan breaks down the query and
  suggests the data sources where research can start
- [x] 1.2 Stage 1 defines the scope and says that the query keeps the whole scope, every question
  and breakdown, and every requirement on where to look, and adds nothing of its own
- [x] 1.3 Stage 1, Stage 3 and the `update_query` description say that a change of the scope or of
  where to look, also after the plan is presented, goes into the query with `update_query`
- [x] 1.4 The rule that the plan relays the query and adds no information, and the rule that the
  query and the plan keep what the user asked for, are removed from Stage 2
- [x] 1.5 Stage 2 says that a plan step keeps each requested item as the query states it, with no
  narrowing, qualifier or condition, and that the plan adds at most one step of related context

## 2. Checks

- [x] 2.1 `make format`, `make lint` and `make test` pass, with a test for the new query rules and
  for the rule on plan steps
- [x] 2.2 Preparation conversations on queries that drop or add scope, and on changes of scope or
  of the sources at the plan stage, show a query that keeps exactly the user's request, and plans
  whose steps keep each requested item with at most one step of related context
- [x] 2.3 Sync the delta into `openspec/specs/clarification-and-plan-alignment/spec.md`. In the
  requirement "The plan never asks to convert or round a figure",
  point the reference to "The plan covers each part of the query and keeps what the user asked
  for" at "The research query keeps exactly what the user asks for" and "The plan covers each
  part of the query"
