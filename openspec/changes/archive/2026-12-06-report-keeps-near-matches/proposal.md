## Why

Some source-selection texts contradicted the rule "Nearest matches when no exact match exists". The
term "Value for another period" said that such a value is not for the requested fact. The writer
part of "Other periods and earlier values only when asked" banned values for other periods that
nobody asked for. The term "Supporting context" excluded them too. A review that followed these
texts could ask to remove a near match that rule 9 requires, and the writer removes what a review
asks. A finding in words about an earlier period, given without its period, reads as current.

## What Changes

- The term "Value for another period" no longer says that such a value is not for the requested
  fact. The term "Supporting context" no longer excludes an earlier value or a value for another
  period: the one-clause test decides.
- The writer part of "Other periods and earlier values only when asked" is removed. The research
  agent and research review parts stay.
- When the query or the approved plan asks about a change, the values that show the change are
  requested facts, the value at the start of the change included.
- When no exact match exists, the writer says plainly that the sources do not give the requested
  fact, not that they "give no exact match".
- One instruction in "Supporting context and omitted content" replaces the term "Account of the
  search", its exemptions, the writer's "Never include" item on how research searched, and the
  rule 10 ban on saying that one source lacks a fact that another source gives: the report does not
  list the sources or the searches that research used, and tells the reader what the sources say.
- Both reviews ask to remove content only when a rule excludes it.
- "Stated date and described period": the writer gives the described period also of a finding in
  words about a period, because without it such a finding reads as current. The report review
  counts a missing period of such a finding as a violation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `source-selection`: the terms "Requested fact", "Value for another period" and "Supporting
  context" change, and the term "Account of the search" goes. Rules 5, 6, 8, 9 and 10 change as
  listed above.
- `report-composition`: the writer's "Never include" list no longer names an account of how
  research searched, and the shared instruction on how to write a violation asks to remove content
  only when a rule excludes it.

## Impact

- Prompt text only: `src/dial_deep_research/app/research/source_selection.py` and
  `src/dial_deep_research/app/research/prompts.py`, with tests in
  `tests/test_source_selection_prompts.py` and `tests/test_output_guardrails.py`.
- Every report turn: the writer, the blind review and the grounded review get the changed rules,
  and the research agent and research review get the changed terms.
- No settings, schema, API or dependency change.
