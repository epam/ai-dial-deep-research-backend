## MODIFIED Requirements

### Requirement: update_query sets the working query and runs an independent clarity check

The `update_query(query)` tool SHALL, atomically: set the working query, with each forbidden phrase
of the channel's client rules replaced (see **forbidden-phrases**); reset any recorded plan together
with its plan id, and clear the plan-approved flag; and run an independent LLM check that judges
whether the request is specific enough to research, recording the resulting clarifying questions (an
empty list meaning the request is clear). The clarity check SHALL consider the conversation history
together with the query as it is recorded. Every material dimension — intent, region, time period,
and focus — SHALL be settled before the request passes, and the check SHALL NOT inject assumed
defaults into the query. A material dimension that was previously asked but not addressed by the
user SHALL be asked again rather than dropped. The check SHALL NOT assess data-source availability,
and SHALL NOT ask obvious or low-value questions.

The check SHALL resolve the time period itself, without a question, in each of these cases:

- an open or one-sided bound, such as "from 2020" or "until now";
- a span counted back from today, such as "the last 10 years" (see "A span of years counted back
  from today ends with the current year");
- an event or an era that it recognizes (see "A period named by an event or an era is written with
  its years");
- "the latest" or "the most recent" publication, which selects a document and needs no period;
- the latest, most recent or current value of an indicator, which is its latest actual value and
  needs no period;
- a time choice that the user handed over or declined.

The check SHALL ask for the time period in each of these cases:

- The query names no time period and no event or era. Words such as "outlook", "overview",
  "trends" or "current state" do not name a time period.
- A bare "latest", "recent" or "lately" has nothing else to anchor it.
- The query names an event or an era that the check does not recognize.

A question about how a value was revised, such as how a forecast changed over time, needs a date
range for the revisions: the dates between which the forecasts were made. When the query gives no
such range, the clarity check SHALL ask for it. This question comes in addition to the period that
the value is about.

When clarifying questions are produced, the agent SHALL present them to the user in
natural language and end the turn awaiting an answer. When the user answers, the
agent SHALL fold the answer into a refined query and call `update_query` again,
supporting multiple rounds until the check returns no questions. There SHALL be no
sentinel answer string.

The restated query SHALL keep the user's formatting requests, such as a unit, because the report
writer and report review see the user's request only as this query restates it (see
**faithful-relay**). The agent SHALL add no formatting request of its own. The exception is a
request to calculate, round or convert a figure: the query follows "The plan never asks to convert
or round a figure" and "The plan never asks for a calculation". The `update_query` tool's
description SHALL refer to the prompt section "Unsupported operations" for such a request, because
the agent writes the query when it makes that call.

#### Scenario: Under-specified query yields clarifying questions
- **WHEN** `update_query` runs on a query missing a material dimension (e.g. region or period)
- **THEN** it SHALL record clarifying questions, and the agent SHALL present them and end the turn without recording a plan

#### Scenario: A query with no period gets a question
- **WHEN** the user asks for "the labour market outlook for Germany" and names no time period and no
  event or era
- **THEN** the clarity check SHALL record a question that asks for the time period, and SHALL NOT read "outlook" as a time period

#### Scenario: Vague time reference is clarified
- **WHEN** the request uses a bare "latest" or "recent" with nothing else to anchor it
- **THEN** the clarity check SHALL record a question asking the user for the time period, and SHALL NOT resolve it itself

#### Scenario: A recognized event or era settles the period
- **WHEN** the request anchors the time period to an event or an era that the check recognizes, such
  as "since the 2008 financial crisis"
- **THEN** the clarity check SHALL treat the time period as settled and SHALL record no question about it

#### Scenario: The current value of an indicator needs no period
- **WHEN** the request asks for the current unemployment rate of Canada, with no period given
- **THEN** the clarity check SHALL record no question about the time period

#### Scenario: A previously unanswered dimension is re-asked
- **WHEN** a material dimension was asked in a prior round and the user's reply did not address it
- **THEN** the clarity check SHALL ask about that dimension again rather than treating it as settled

#### Scenario: A clear query yields no questions
- **WHEN** `update_query` runs on a query that is specific enough to research
- **THEN** it SHALL record an empty question list, marking the clarification resolved, and the agent MAY proceed to draft a plan

#### Scenario: Changing the query invalidates the plan
- **WHEN** `update_query` is called after a plan was recorded (and possibly approved)
- **THEN** the recorded plan and its plan id SHALL be cleared and the plan-approved flag SHALL be reset to false

#### Scenario: A unit request survives the restatement

- **WHEN** the user asks for the exports of Mexico "in euros"
- **THEN** the query the agent records with `update_query` SHALL keep "in euros", and SHALL add no
  formatting request that the user did not make, such as a number of decimals

#### Scenario: A question about revisions needs the dates of the revisions

- **WHEN** the user asks how the IMF forecast of 2026 GDP growth for Germany changed, and gives no
  dates between which the forecasts were made
- **THEN** the clarity check SHALL record a question asking for that date range

#### Scenario: The recorded query uses the channel's term

- **WHEN** a client rule forbids "jobless rate" with the replacement "unemployment rate", and the
  agent calls `update_query` with "What is the jobless rate of France in 2025?"
- **THEN** the working query SHALL be "What is the unemployment rate of France in 2025?", and the
  clarity check SHALL receive that query

### Requirement: update_plan records the plan; the agent presents the query and plan verbatim after each edit

The `update_plan(steps)` tool SHALL record the agent-authored research plan, with each forbidden
phrase of each step replaced (see **forbidden-phrases**), into `CrossTurnPrepState` with a fresh plan id, and reset the plan-approved flag. The plan id is
renewed on every call, even when the steps equal the recorded ones, so a snapshot
saved for an earlier plan never matches a plan recorded after it
(**research-resume**). The plan SHALL be stored as an
ordered list of step strings. `update_plan`'s returned message SHALL include the
working query and the recorded plan as one labelled block: the query after the label
"Research query:", then the label "Plan:" and the steps as a numbered list. The labels
let the user tell the query from the plan, and the numbers let the user refer to a step.
It SHALL fail with an informative error
when the clarifications are not yet resolved (no clarity check has run, or it
returned outstanding questions), so a plan cannot be recorded for an unclear query.

After each `update_plan` call — the initial draft and every subsequent revision —
the agent SHALL present the labelled block, with BOTH the working query and the recorded
plan, to the user verbatim, unchanged in labels, wording, order, and numbering, so what the user
sees always
matches the recorded query and plan, and SHALL then ask whether the user approves or
wants changes. (Rendering the recorded query and plan programmatically into the
assistant message, rather than relying on the agent to echo them, is a deferred
follow-up.)

#### Scenario: Recorded query and plan are presented to the user verbatim
- **WHEN** the agent presents a recorded plan to the user for review
- **THEN** it SHALL present both the working query and the recorded `CrossTurnPrepState.plan` steps verbatim (same labels, wording, order, and numbering)

#### Scenario: The query and the plan are labelled
- **WHEN** `update_plan` records a plan
- **THEN** its returned message SHALL give the query after the label "Research query:" and the numbered steps after the label "Plan:"

#### Scenario: Every plan revision re-presents the query and plan
- **WHEN** the agent revises the plan and calls `update_plan` again
- **THEN** it SHALL present the working query and the updated plan to the user verbatim once more before seeking approval

#### Scenario: Plan recorded once clarifications are resolved
- **WHEN** the agent calls `update_plan` after the clarity check returned no questions
- **THEN** the plan SHALL be recorded with a fresh plan id and the plan-approved flag SHALL be false

#### Scenario: Recording the same steps again renews the plan id
- **WHEN** the agent calls `update_plan` with exactly the steps already recorded
- **THEN** the plan id SHALL differ from the one it replaced

#### Scenario: Plan rejected while clarifications are outstanding
- **WHEN** the agent calls `update_plan` while clarifying questions are still outstanding (or no clarity check has run)
- **THEN** the call SHALL fail with an error indicating clarifications must be resolved first, and no plan SHALL be recorded

#### Scenario: The recorded plan uses the channel's term

- **WHEN** a client rule forbids "jobless rate" with the replacement "unemployment rate", and the
  agent calls `update_plan` with the step "Find the jobless rate of France"
- **THEN** the recorded step and the step in the returned block SHALL be "Find the unemployment
  rate of France"
