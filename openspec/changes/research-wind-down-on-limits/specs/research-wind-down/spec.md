# Spec Delta

## Purpose

Lets a research run that reaches its time limit or the model's context limit stop researching and
deliver a report from the findings so far, instead of failing the turn or running without end.

## ADDED Requirements

### Requirement: Research stops at a time limit

Research SHALL stop when it has run for `max_research_minutes` in the current turn. The
`max_research_minutes` application property SHALL be an integer of at least 1, with a default
of 60. The clock SHALL start when the research graph starts in the turn. A run resumed from a
snapshot SHALL start its own clock, and the time of the failed run SHALL NOT count.

#### Scenario: Research that runs past the time limit stops

- **WHEN** a channel sets `max_research_minutes` to 60, and research-agent is about to make a model
  call 61 minutes after the research graph started in the turn
- **THEN** research SHALL stop, and the graph SHALL go to the report node

#### Scenario: The time limit default

- **WHEN** a channel omits `max_research_minutes`
- **THEN** research SHALL stop once it has run for 60 minutes in the turn

#### Scenario: A resumed run starts its own clock

- **WHEN** a run failed after 50 minutes of research, and a later turn resumes it at research-agent
- **THEN** the resumed run SHALL stop at the time limit only after 60 minutes of its own research

### Requirement: Research stops at a context limit

Research SHALL stop when research-agent's next model call would send at least
`max_research_context_fraction` of the model's context window. The
`max_research_context_fraction` application property SHALL be a number greater than 0 and less
than 1, with a default of 0.75. The rest of the window is the margin for the report calls, which
add their own instructions and the draft to the findings.

#### Scenario: Research that fills the context stops

- **WHEN** the model's context window is 1,000,000 tokens, the channel omits
  `max_research_context_fraction`, and research-agent's next model call would send 760,000 tokens
- **THEN** research SHALL stop before that call is made, and the graph SHALL go to the report node

#### Scenario: Research below the context limit continues

- **WHEN** the model's context window is 1,000,000 tokens, the fraction is 0.75, and research-agent's
  next model call would send 600,000 tokens
- **THEN** research-agent SHALL make the call

### Requirement: The model's context window comes from DIAL Core

Once per research run, before the research graph starts, the app SHALL read the limits of the model
that the research calls use from DIAL Core (`GET openai/models/{deployment}`). The context window
SHALL be the model's `max_prompt_tokens` when DIAL Core reports it, and its `max_total_tokens`
otherwise. When DIAL Core reports neither, or the read fails, the context check SHALL be off for the
run, the app SHALL log one WARNING, and the time check SHALL still apply.

#### Scenario: DIAL Core reports a prompt limit

- **WHEN** DIAL Core reports `max_prompt_tokens` 900,000 and `max_completion_tokens` 100,000 for the
  model
- **THEN** the context window SHALL be 900,000 tokens

#### Scenario: DIAL Core reports a total limit only

- **WHEN** DIAL Core reports only `max_total_tokens` 1,000,000 for the model
- **THEN** the context window SHALL be 1,000,000 tokens

#### Scenario: DIAL Core reports no limit

- **WHEN** DIAL Core reports no token limit for the model
- **THEN** research SHALL run with no context check, the app SHALL log one WARNING, research SHALL
  still stop at the time limit, and the turn SHALL NOT fail for this reason

#### Scenario: The read of the model's limits fails

- **WHEN** the request to DIAL Core for the model's limits fails
- **THEN** the turn SHALL continue as for a model with no reported limit

### Requirement: The size of research-agent's next call is estimated from the provider's count

The size of research-agent's next model call SHALL be the prompt tokens plus the completion tokens
that the provider reported for research-agent's latest model call in the transcript, plus an
approximate count of the messages after that call. When no model call in the transcript carries a
reported count, the size SHALL be an approximate count of the whole request: the system prompt, the
tool schemas and the messages. A reported count of 0 prompt tokens SHALL count as no count.

#### Scenario: Tool results after the last call are added to its count

- **WHEN** research-agent's latest model call reported 500,000 prompt tokens and 2,000 completion
  tokens, and its tool calls then returned results of about 40,000 tokens
- **THEN** the size of the next call SHALL be about 542,000 tokens

#### Scenario: A transcript with no reported count

- **WHEN** a run resumes from a snapshot whose messages carry no reported token count
- **THEN** the size of research-agent's next call SHALL be an approximate count of its system
  prompt, its tool schemas and its messages

### Requirement: Research checks the limits before every research step

Research SHALL check both limits before every research-agent model call, and when the research-review
node starts, before it opens its activity stage. When a limit is reached, no further research-agent
model call and no research-review call SHALL start in the turn, and the graph SHALL go to the report
node. The tool results that research-agent already has SHALL stay in the transcript. The report loop
SHALL route and count versions as it does when research is complete.

#### Scenario: A stop inside an iteration keeps the results of the last tool calls

- **WHEN** research-agent's tool calls return their results and the next model call would reach the
  context limit
- **THEN** the iteration SHALL end with no further model call, the transcript SHALL keep those
  results, and every tool call in the transcript SHALL have its result

#### Scenario: A stop skips research review

- **WHEN** research-agent calls `finish_iteration`, another iteration is permitted, and the time
  limit has passed
- **THEN** no research-review call SHALL be made, no research-review activity stage SHALL open, and
  the graph SHALL go to the report node

#### Scenario: The report loop runs after a stop

- **WHEN** research stops at a limit
- **THEN** the report node SHALL write the first draft, and report review and revisions SHALL follow
  within `max_report_versions` as on any other run

#### Scenario: Research that reaches no limit is unchanged

- **WHEN** research finishes before it reaches either limit
- **THEN** the graph, the prompts and the delivered report SHALL be the same as on a run with no
  wind-down

#### Scenario: The check costs no step of the step budget

- **WHEN** research reaches neither limit, and an iteration runs until `max_research_graph_steps`
  stops it
- **THEN** research-agent SHALL have made as many model calls in that iteration as on a run with no
  wind-down

### Requirement: The graph state records the limit that stopped research

The research graph state SHALL record which limit stopped research, `time` or `context`, and no value
while research has not stopped. The first limit reached SHALL be the one recorded. The routers SHALL
read this record, not the clock, so that a report written after research finished in time never
counts as stopped. The research record SHALL persist it (see **research-resume**).

#### Scenario: A resumed report keeps the stop

- **WHEN** research stopped at the time limit and the report call then failed, and a later turn
  resumes the run at the report
- **THEN** the resumed report call SHALL receive the stop instruction, and the delivered report SHALL
  start with the channel's note

#### Scenario: A report written after the time limit is not a stop

- **WHEN** research-review finds research complete at 59 minutes, and the report loop runs past 60
  minutes
- **THEN** the state SHALL record no stop, and the report calls SHALL NOT receive the stop
  instruction

#### Scenario: A stop on the last permitted iteration

- **WHEN** research stops at a limit inside the last iteration that `max_research_iterations`
  permits
- **THEN** the state SHALL record the stop, the turn SHALL show the stop and no exhausted-budget
  announcement, and the logs SHALL carry the research-stopped record and no budget-exhausted record

### Requirement: The report writer is told that research stopped

After a stop, every report call of the run SHALL use the stop variant of the writer's system prompt.
The variant SHALL say that research stopped before it finished, where the base prompt says that the
research is complete. It SHALL carry the writer's stop instruction, and SHALL say that the report
does not say why research stopped. A run whose research did not stop SHALL use the base prompt.

#### Scenario: Every draft of the run gets the same prompt

- **WHEN** research stopped, and the report node writes a first draft and a revision
- **THEN** both report calls SHALL use the same stop variant of the system prompt, so the
  revision's prompt still begins with the first draft's prompt

#### Scenario: A stopped run's writer is not told that research is complete

- **WHEN** research stopped at a limit
- **THEN** the writer's system prompt SHALL NOT say that the research is complete

#### Scenario: The report does not give the reason for the stop

- **WHEN** research stopped at the time limit
- **THEN** the draft SHALL NOT name the time limit, the elapsed time or a token count

### Requirement: After a stop, the report says what it does not cover

The writer's stop instruction SHALL say that, where a rule tells the writer to say that no source
gives an item, the report says instead that it does not cover the item, because research may not
have searched for it. A statement of what a retrieved source states or does not state SHALL keep
its wording. The report SHALL still say what the reader therefore cannot conclude, as Faithful
relay, rule 8 "The limitation stated where evidence is missing" asks.

#### Scenario: The writer marks an item research did not reach

- **WHEN** research stopped at the context limit before it searched for a figure that the approved
  plan asks for
- **THEN** the report SHALL say that it does not cover that figure and what the reader therefore
  cannot conclude, and SHALL NOT say that the sources do not give it

#### Scenario: A computed figure after a stop

- **WHEN** research stopped, the approved plan asks for a growth rate that no source states, and the
  findings give the two levels that it is computed from
- **THEN** the report SHALL give both levels with their citations, SHALL say that it does not cover
  the growth rate, and SHALL NOT compute it or say that the sources do not give it

#### Scenario: A statement about one source keeps its wording

- **WHEN** research stopped, and a source that the report cites gives a value but states no unit
  for it
- **THEN** the report SHALL say that the source states no unit, as on a run with no stop

### Requirement: A statement that the report does not cover an item answers the request for it

The writer's stop instruction SHALL say that a statement that the report does not cover an item
answers the report request for that item. The report request asks for every item of the approved
plan, and it is the same as on a run with no stop.

#### Scenario: The writer does not fill an item to answer the request

- **WHEN** research stopped, and the findings give nothing for an item of the approved plan
- **THEN** the report SHALL say that it does not cover the item, and SHALL NOT fill the item from
  its own knowledge to cover it

### Requirement: The stop instructions name the rules they replace

The writer's stop instruction SHALL name each generic rule that tells the writer to say that no
source gives an item. Each review's stop instruction SHALL name only rules that its own prompt
carries: the blind review's names each rule whose blind part accepts that statement, and the
grounded review's names each rule in its instructions that asks for it or builds on it. Each
instruction SHALL say that the replacement also applies to the channel's own rules and to the
section descriptions.

#### Scenario: A generic rule that orders the statement is named

- **WHEN** a generic rule's writer part tells the writer to say that no source gives an item
- **THEN** the writer's stop instruction SHALL name that rule, and so SHALL the grounded review's
  stop instruction when the grounded review's instructions carry that writer part

#### Scenario: A review's instruction names no rule that the review does not carry

- **WHEN** the blind review's stop variant is rendered
- **THEN** its stop instruction SHALL NOT name the rule "Qualifying context next to its value",
  whose blind part does not exist

### Requirement: After a stop, excluded content and lost evidence keep their own statement

The writer's stop instruction SHALL say that two cases keep the statement that they have on a run
with no stop:

- content that a rule excludes stays unmentioned, as the Removal rule asks (see
  **prohibited-content**);
- evidence that a failed tool could not retrieve is still stated as not retrieved (see
  **report-composition**).

#### Scenario: Excluded content stays unmentioned after a stop

- **WHEN** research stopped, and the approved plan asks for an item that a client rule excludes
- **THEN** the report SHALL NOT mention the item, and SHALL NOT say that it does not cover it

#### Scenario: Evidence lost to a failed tool after a stop

- **WHEN** research stopped, and a tool failed for an item that the approved plan asks for, and no
  other result gives the item
- **THEN** the report SHALL state that the evidence could not be retrieved, as on a run with no stop

### Requirement: Both report reviews are told that research stopped

After a stop, every review call of the run SHALL use the stop variant of the blind review's system
prompt and of the grounded review's instructions. Each variant SHALL say that research stopped
before it finished, where the base text says that evidence coverage was judged elsewhere. Each SHALL
carry that review's own stop instruction: the blind review's among its checks, and the grounded
review's among its rules. A run whose research did not stop SHALL use the base texts.

#### Scenario: Every review round of the run gets the same texts

- **WHEN** research stopped, and report review runs two rounds
- **THEN** both rounds SHALL use the same stop variants, and their review requests SHALL be the
  same as on a run with no stop

### Requirement: After a stop, the reviews accept "does not cover" and reject "no source gives"

Each review's stop instruction SHALL say that a statement that the report does not cover an item
takes the place of a statement that no source gives it, so every check that accepts the second
statement accepts the first. It SHALL say that a statement that no source gives an item is a
violation. It SHALL say that a statement of what a retrieved source states or does not state is not
such a statement, as for the writer.

#### Scenario: The reviews accept a statement that the report does not cover an item

- **WHEN** research stopped, and a draft says that the report does not cover an item of the approved
  plan that the findings do not give and that no rule excludes
- **THEN** neither the blind review nor the grounded review SHALL report that statement or the
  missing item as a violation

#### Scenario: The grounded review still asks for a value the findings hold

- **WHEN** research stopped, and a draft says that the report does not cover a value that the
  findings hold for an item of the approved plan
- **THEN** the grounded review SHALL report the missing value and ask for it to be added

#### Scenario: The reviews accept a statement about the publications

- **WHEN** research stopped, IMF:WEO gives the 2025 value of a requested fact, the findings show two
  searches in the publications that found no value, and the draft says "The publications give no
  value for 2025"
- **THEN** neither the blind review nor the grounded review SHALL report that statement

#### Scenario: The reviews reject a claim that the sources lack an item

- **WHEN** research stopped, and a draft says that no source gives an item of the approved plan
- **THEN** the review SHALL report a violation for that statement

### Requirement: After a stop, the blind review also rejects two statements

The blind review's stop instruction SHALL also say that two statements are violations: a statement
that the report does not cover excluded content, under the Removal rule, and a statement of why
research stopped.

#### Scenario: The blind review rejects a reason for the stop

- **WHEN** research stopped, and a draft says that research stopped because it reached a time limit
- **THEN** the blind review SHALL report a violation for that statement

#### Scenario: The reviews still reject a mention of excluded content

- **WHEN** research stopped, and a draft says that the report does not cover an item that a client
  rule excludes
- **THEN** the blind review SHALL report a violation of the Removal rule for that statement

### Requirement: A stopped run's report starts with the channel's note

After a stop, the app SHALL put the `research_stopped_note` application property at the top of the
delivered text, as a paragraph of its own, after the citation step. The property SHALL be a
non-empty string, with a default in English that says the research stopped at a limit and that the
report may not cover the whole request. A reader sees it, so a channel writes it in the language of
its readers. No draft carries the note, so no review judges it.

#### Scenario: The note opens a stopped run's report

- **WHEN** research stopped at a limit and the report loop settles on a draft
- **THEN** the delivered text SHALL start with the channel's `research_stopped_note`, followed by a
  blank line and the settled draft after the citation step

#### Scenario: A complete run has no note

- **WHEN** research finished without reaching a limit
- **THEN** the delivered text SHALL NOT contain the note

#### Scenario: The note follows the channel's configuration

- **WHEN** a channel sets `research_stopped_note` to a sentence in French, and research stops
- **THEN** the delivered report SHALL start with that French sentence

### Requirement: The note carries no hyperlink

The `research_stopped_note` application property SHALL carry no hyperlink, because the delivered
text carries none and the note does not pass through the delivery step. A note with a hyperlink
SHALL fail the validation of the application properties.

#### Scenario: A note with a link is rejected

- **WHEN** a channel sets `research_stopped_note` to a sentence that contains a URL
- **THEN** the channel's application properties SHALL fail validation

### Requirement: The stop is shown as a debug stage

When research stops, the app SHALL emit a `[RESEARCH STOPPED]` stage, before the stages of the
report. Its title SHALL name the limit. Its body SHALL give the measured value beside the limit: the
elapsed minutes and `max_research_minutes`, or the size of the next call, the token limit and the
context window. It SHALL be a debug stage (see **debug-stages**).

#### Scenario: A stop at the context limit is shown with its numbers

- **WHEN** `SHOW_DEBUG_STAGES` is `true`, and research stops because its next call would send
  760,000 tokens against a limit of 750,000 tokens, 0.75 of a 1,000,000-token window
- **THEN** the turn SHALL show a `[RESEARCH STOPPED]` stage that names the context limit and gives
  760,000, 750,000 and 1,000,000

#### Scenario: A stop at the time limit is shown with its numbers

- **WHEN** `SHOW_DEBUG_STAGES` is `true`, and research stops 61 minutes after it started, with a
  limit of 60 minutes
- **THEN** the turn SHALL show a `[RESEARCH STOPPED]` stage that names the time limit and gives 61
  and 60
