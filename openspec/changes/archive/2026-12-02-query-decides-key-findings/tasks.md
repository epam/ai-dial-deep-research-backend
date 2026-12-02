## 1. Placement by the query

- [x] 1.1 The Key Findings description names the query in `<research_question>` and sends what only
  the approved plan asks for to Additional context; the Additional context description takes it
- [x] 1.2 The report request asks to cover the research question and the approved plan, following
  the section, formatting and citation rules; the research agent's seed instruction labels the plan
  as the approved plan
- [x] 1.3 Regenerate `docs/generated-app-schema.json`

## 2. The added-scope call

- [x] 2.1 The added-scope prompt, request and note in `app/research/prompts.py`
- [x] 2.2 `added_scope_call` in `app/research/nodes.py`: query and approved plan only, effort
  `high`, a 30-second timeout, an outcome that never raises, one WARNING on failure
- [x] 2.3 The report node makes the call before the first draft, stores `added_scope`, and gives the
  note to every draft after the report request
- [x] 2.4 The report-review node gives the note to the blind review after its request, and to the
  grounded review as a trailing system message
- [x] 2.5 The `added_scope` channel in `state.py` and field in `snapshot.py`, seeded on a fresh and a
  resumed run
- [x] 2.6 The `[ADDED SCOPE]` debug stage: the emitter through `build_research_graph` and the runner,
  and `DialStageAddedScopeFormatter`

## 3. Reviews by the writer's rules

- [x] 3.1 `VIOLATION_ITEMS` in both reviews' prompts; the blind review's output field and the grounded
  review's answer format point to it
- [x] 3.2 The grounded review judges the client rules' writer parts, reports a missing value that a
  rule requires, and asks for supporting context only when a client rule requires it
- [x] 3.3 The revision request: when an item conflicts with a rule, follow the rule
- [x] 3.4 Move the sentences that settle what a rule means from blind parts into the terms: the
  described period of a year column, the merged values of a figure that relates values, and a
  statement about the evidence meeting the rule that asks for the item

## 4. Rule texts

- [x] 4.1 "Tables of one source" absorbs "Table titles and citations", with the Key Findings, section
  and opening rules, and sets no grounded part; the citation rules point to it
- [x] 4.2 The scenario terms, the near-match series term and Rule 9's scenario exception
- [x] 4.3 The blind check that every requested fact is given moves to "Every requested fact, each on
  its own"
- [x] 4.4 "Glossary terms and source terms" moves into `GLOSSARY_TERMINOLOGY_RULE`
- [x] 4.5 The preparation plan rules: one item of related context for each topic, and no qualifier
  from a data source's description

## 5. Tooling and docs

- [x] 5.1 `scripts/render_prompts.py` renders every call, the added-scope call included, and refuses
  an output folder inside the checkout
- [x] 5.2 `docs/architecture.md` describes the added-scope call

## 6. Checks

- [x] 6.1 `make format`, `make lint` and `make test` pass
- [x] 6.2 The eval covers the placement of what only the approved plan asks for, and the added-scope
  call's errors
- [x] 6.3 Sync the deltas into the main specs and archive the change
