# Spec Delta

## MODIFIED Requirements

### Requirement: Every preparation LLM call's inputs and outputs are specified

The preparation flow makes exactly four kinds of LLM call, and each one's inputs SHALL be
exactly what is listed here — nothing else reaches a model, and adding an input SHALL require
updating this requirement.

**1. The preparation agent's model call** (one per agent step)

- System prompt: the preparation instructions, filled with the instance's `agent_name`, today's
  date, the spans of years computed from that date, and the turn's data-sources string. The spans
  are the examples of a span counted back from today, and the default span of forecasts, the three
  years after the current one. The data-sources string holds the configured servers' descriptions,
  the document statistics block, the datasets section and the rendered glossary, each when its
  condition holds (see **data-sources-discovery**). When the list of datasets failed, it also
  carries the instruction to plan around the failure (see **data-sources-discovery**). When a
  client rule sets a preparation-agent part, it also carries those parts in a `<client_rules>`
  block (see **source-selection**, "Client rules reach the preparation agent in a tagged block").
  It carries no generic quality rule and no other part of a client rule. It carries neither the instruction
  to request missing definitions nor the instruction about the dataset tools, because this agent
  has no MCP tools.
- Messages: the **full** conversation history reconstructed from the DIAL request — every user
  message as text, and for every prior assistant turn its persisted preparation agent messages
  (its `AIMessage`s and `ToolMessage`s), and directly after every prior assistant turn whose state
  carries the failure flag one fixed failed-turn note as a system message (**research-resume**) —
  followed by the current turn's accumulated messages. No research record is part of it: neither
  research-agent's messages nor a report draft. No image content is part of it, because the
  preparation agent has no MCP tools. There SHALL be no truncation, windowing, or
  summarization; a turn that outgrows the model's context SHALL fail rather than silently drop
  history.
- Tools bound: the four preparation control tools.
- Output: assistant text and/or tool calls. The text is the user-visible answer, except on a
  turn where research starts (see the silent hand-off rule below).

**2. The query clarity check** (one per `update_query` call)

- System prompt: the intake-check instructions, filled with today's date, the same spans of years
  computed from that date as the preparation agent receives, and the turn's data-sources string,
  the same one the preparation agent receives, with no instruction about a failed list of
  datasets and no client rule.
- Messages: one human message carrying the rendered conversation so far and the candidate query.
  The rendering SHALL include only natural-language user and assistant text, and the
  failed-turn note as a `System note:` line at its position in the conversation; tool calls,
  tool results, and any other system message SHALL be dropped. No image content SHALL be
  included.
- Output: a structured `QueryReviewResponse` — a per-dimension assessment, then the clarifying
  questions (empty when the query is ready). The tool result carries the questions; the whole
  response is saved in the turn's `preparation.query_reviews` (**research-resume**).

**3. The plan approval check** (one per `approve_plan` call)

- System prompt: the plan-approval instructions, filled with today's date only — no server
  descriptions, no document statistics block, no datasets section, no glossary and no client
  rule.
- Messages: one human message carrying the recorded plan as a numbered list and the rendered
  conversation, filtered exactly as in the clarity check. No image content.
- Output: a structured `PlanReviewResponse` — the assessment, whether the recorded plan matches
  the one last discussed, whether the user approved it, and a user-facing failure reason. The tool
  result carries the outcome and, on a refusal, the failure reason; the whole response is saved in
  the turn's `preparation.plan_reviews` (**research-resume**).

**4. The phrase guard** (at most two rounds per `update_query` or `update_plan` call, and only
on a channel whose client rules forbid a phrase, when the query or a step uses one)

- Its system message and human message are specified by **forbidden-phrases** ("The guard call's
  system message", "The guard call's human message" and "The guard call's sources and output").
  Its sources are the turn's data-sources string, and its known source names are the client rules'
  allowed names and the catalogue's dataset names that hold a phrase.
- It receives the parts of the query or of the steps that use a phrase, never the conversation,
  the rest of the query or the plan, or any image.
- Output: a structured answer per part. The tool records the query or the steps as the guard
  returns them; nothing of the answer is saved in the turn's state.

#### Scenario: The agent sees the whole conversation, the checks see only its prose

- **WHEN** a preparation turn runs on a conversation whose earlier turns contain preparation tool
  calls and tool results, and an earlier research turn whose research-agent messages hold page
  images
- **THEN** the preparation agent's model call SHALL receive the preparation tool calls and results
  and no image, while the clarity check and the approval check SHALL receive only the user and
  assistant text

#### Scenario: All three calls see the failed-turn note in place

- **WHEN** a preparation turn runs on a conversation that holds a failed turn followed by the
  user's request to continue
- **THEN** the preparation agent's model call SHALL receive the failed-turn note as a system
  message between the failed turn's messages and the user's request, and the clarity check and the
  approval check SHALL each receive it as a `System note:` line at the same position in their
  rendered conversation, and none of the three SHALL receive the failed run's research transcript.
  The phrase guard SHALL receive neither the note nor the transcript

#### Scenario: History is never silently shortened

- **WHEN** the reconstructed history is long
- **THEN** the preparation agent SHALL receive every reconstructed message, with no truncation or
  summarization applied

#### Scenario: The agent and the clarity check see the glossary, the approval check does not

- **WHEN** a preparation turn runs on a channel whose glossary listed terms
- **THEN** the preparation agent's system prompt and the clarity check's system prompt SHALL carry
  the same data-sources string ending in the rendered glossary, and the approval check's system
  prompt SHALL carry no part of the data-sources string

#### Scenario: The agent and the clarity check see the datasets section

- **WHEN** a preparation turn runs on a channel whose dataset server names a dataset-structure tool
- **THEN** the preparation agent's system prompt and the clarity check's system prompt SHALL carry
  the same data-sources string, including the datasets section with its structures block, and the
  approval check's system prompt SHALL carry no part of it

#### Scenario: The agent and the clarity check receive the spans of the current year

- **WHEN** a preparation turn runs on 20 November 2025
- **THEN** the preparation agent's system prompt and the clarity check's system prompt SHALL each
  give the last 10 years as 2016–2025 and the next 3 years as 2026–2028

#### Scenario: Only the preparation agent receives the client rules

- **WHEN** a channel configures a client rule with a preparation-agent part
- **THEN** the preparation agent's system prompt SHALL carry that part, and the clarity check's and
  the approval check's prompts SHALL NOT carry it
