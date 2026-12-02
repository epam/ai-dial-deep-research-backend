## Why

The approved plan may add related context that the query does not ask for, and the default
section descriptions send such context to Additional context. The writer could still put it in
Key Findings, because nothing told the writer which part of the plan the query does not ask for,
and the reviews judged by rules that the writer had not been given.

## What Changes

- **Only the query decides Key Findings.** The Key Findings description answers what the query in
  `<research_question>` asks for, and says that what only the approved plan asks for is not part
  of the answer and goes in Additional context, never in Key Findings; the Additional context
  description says that such content goes there. The report request asks to cover the research
  question and the approved plan, following the section, formatting and citation rules.
- **The added-scope call.** Before the first draft, the report node makes one LLM call over only the
  query and the approved plan, at reasoning effort `high`, which names what the plan asks for and
  the query does not, or answers "None". It errs towards "None", because naming a requested item
  would move part of the answer out of Key Findings. When it names scope, the writer of every
  draft and both report reviews get the answer in a note after their request, so each call keeps
  its cached prefix; the note names no section and points to the section descriptions. A failed
  call, or one with no answer within 30 seconds, gives no note, logs one WARNING, and the report
  goes on. The answer is kept in the research state and the research record (`added_scope`), and a
  debug stage, `[ADDED SCOPE]`, shows it or the error.
- **The reviews judge by the writer's rules.** Both reviews judge a draft only against the writer's
  rules, with their terms and exceptions, and receive one instruction on how to write a violation:
  the rule's name, the quoted passage, what is wrong and one change, with no choice of changes,
  never a request to remove or move required content or to add excluded content. The grounded
  review judges the draft against the client rules' writer parts, reports a missing value when a
  rule requires it and the findings hold it, and asks for supporting context only when a client
  rule requires it. The revision request makes the writer follow a rule over an item that
  conflicts with it. A sentence that settles what a rule means moves from the blind parts into the
  policy's terms, which every step reads.
- **One table rule.** "Table titles and citations" merges into "Tables of one source", which the
  blind review checks by its blind part and the grounded review by its writer part. A table in Key
  Findings holds only values for what the query asks for, each value stands in the section of its
  fact, and the opening sentences of Key Findings may repeat a value of a table. Three or more
  values of one place outside a table become a blind-review violation. The citation rules point to
  the table rule for how a table cites its values.
- **Scenario terms.** When the query and the approved plan ask for a forecast and name no scenario,
  the baseline forecast is the exact match, and another scenario's value is supporting context, or a
  near match when no baseline exists; a series that differs only in its scenario is not a
  near-match series.
- **Preparation.** The plan asks for at most one item of related context for each topic of the
  query, instead of at most one step, and adds no qualifier that a data source's description uses,
  such as "baseline", to a requested item.
- **Smaller moves.** The blind check that every requested fact is given or declared unavailable
  moves from the faithful-relay rule "The limitation stated where evidence is missing" to the
  source-selection rule "Every requested fact, each on its own". The terminology rule "Glossary terms
  and source terms" moves into the rule "Glossary terms", which the blind review also receives. The
  research agent's seed instruction labels its plan as the approved plan.
- **A prompt render script.** `scripts/render_prompts.py` renders every LLM prompt of the app as the
  model receives it.

## Capabilities

### New Capabilities

### Modified Capabilities

- `research-execution`: the report node's added-scope call (new requirement), its inputs and the
  note's place in every research LLM call, and the citation exception for a table.
- `report-composition`: the default sections' summary, the one table rule, the review loop, the
  revision request, the glossary rule, and a new requirement on how both reviews judge and write a
  violation.
- `faithful-relay`: the term "Statement about the evidence", the table cells of Rule 1, the blind
  parts of Rules 4 and 8, and the grounded review's instructions and messages.
- `source-selection`: the report-format policy joins the policies that the grounded review judges
  by their writer parts; the terms on scenarios, near-match series, merged values and the described
  period; Rule 1's new blind part; the table text of Rules 2 and 8; Rule 9's scenario exception; and
  Rule 10's blind part.
- `clarification-and-plan-alignment`: the related context the plan may add, and qualifiers from a
  data source's description.
- `prohibited-content`: how the removal rule holds against a review.
- `terminology`: where the sentence on glossary terms and source terms lives.
- `debug-stages`: the `[ADDED SCOPE]` stage.
- `research-resume`: the `added_scope` field of the research record.
- `prompt-caching`: the note's place after each call's request.
- `logging-policy`: a failed added-scope call is one WARNING (new requirement), and the INFO
  request skeleton gains the added-scope event.
- `dev-environment`: the prompt render script (new requirement).

## Impact

- `src/dial_deep_research/app/research/nodes.py`: the added-scope call, its timeout and outcome,
  and the note in the report and report-review nodes. `prompts.py`: the added-scope prompts and
  note, the item format of both reviews, the grounded review's instructions, the report request and
  the revision request. `state.py` and `snapshot.py`: the `added_scope` channel and field.
  `graph.py` and `runner.py`: the stage emitter. `utils/dial_stages.py`: the stage formatter.
- `src/dial_deep_research/app/research/report_format.py`, `source_selection.py`,
  `faithful_relay.py`, `terminology.py` and `prohibited_content.py`: the rule texts.
  `src/dial_deep_research/app_properties.py`: the default section descriptions, with
  `docs/generated-app-schema.json`. `app/preparation/prompts.py`: the plan rules.
- `docs/architecture.md`: the added-scope call in the report node.
- A deployment that configures its own report structure keeps its section descriptions; the note
  points to them, so they decide where what only the plan asks for goes. Client rules that quote
  the old rule names "Table titles and citations" or "Glossary terms and source terms" must name
  the rules that hold them now.
