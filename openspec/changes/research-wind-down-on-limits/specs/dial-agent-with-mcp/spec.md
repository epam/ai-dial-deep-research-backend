# Spec Delta

## MODIFIED Requirements

### Requirement: Research progress surfaced as one open activity stage

From the moment the research graph starts until the report is delivered, the app SHALL keep exactly one DIAL stage open at all times, whose title names what the turn is doing at that moment. The app SHALL open the first such stage before the graph starts, and SHALL replace it — closing the open one, then opening a new one — each time research-agent announces a step through `update_status`, each time research-review, report or report-review is entered, and once more when the graph has finished and the citation step begins (see **report-citations**), whose server-side copies can take a moment while the turn would otherwise look finished. Replacement SHALL be the only way the title changes, since a DIAL stage name can be appended to but never rewritten.

The activity stage SHALL carry a title only: no stage content, no bracketed prefix of the kind result stages use, and no elapsed time or timestamps. A closing activity stage means a new step has started, not that the closed step finished — work announced earlier may still be running — so the app SHALL NOT stamp it with any duration, and SHALL NOT open and close an activity stage at the same instant, which would render as a completed step.

One assistant message SHALL change the activity stage at most once. When a message carries several `update_status` calls, the app SHALL join their texts into one title and open a single stage. When a message calls `update_status` together with `finish_iteration`, the app SHALL leave the activity stage untouched.

The app SHALL close the open activity stage before the turn ends, on both the success and the failure path, using the failed status when the run is ending in an error. No activity stage SHALL be left open when the response completes. The citation step's stage SHALL be closed before the report text is appended, so the content never arrives under an open stage.

A step with nothing to do SHALL open no stage. The citation step on a turn whose draft cites nothing and carries no hyperlink finishes in microseconds, and opening a stage there would open and close it at the same instant — the thing this requirement forbids two paragraphs above. The app SHALL therefore open the citation step's stage only once it has work: a file-sharing call to make, or edits to apply to the draft. Research-review, when it starts
after research stopped at a limit, is also a step with nothing to do: it makes no call and SHALL open
no stage, and the report node's stage replaces the open one (see **research-wind-down**).

#### Scenario: A status announcement replaces the open stage

- **WHEN** research-agent calls `update_status` while an activity stage is open
- **THEN** the app SHALL close the open stage and open a new one titled with the announced status, so exactly one activity stage is open before and after

#### Scenario: An activity stage stays open across the tool calls it covers

- **WHEN** research-agent announces a step and then runs several research tools
- **THEN** the activity stage SHALL remain open while those tools run and their result stages are emitted, and SHALL close only when the next announcement or node entry replaces it

#### Scenario: Several announcements in one message yield one stage

- **WHEN** one assistant message carries more than one `update_status` call and no `finish_iteration`
- **THEN** the app SHALL open exactly one activity stage whose title carries every announced status, and no activity stage SHALL be opened and closed at the same instant

#### Scenario: An announcement ending the iteration is ignored

- **WHEN** one assistant message carries both `update_status` and `finish_iteration`
- **THEN** the app SHALL neither close the open activity stage nor open a new one

#### Scenario: A node entry replaces the open stage

- **WHEN** research-review, report or report-review begins, and research-review does not begin
  after research stopped at a limit
- **THEN** the app SHALL replace the open activity stage with one naming that node's work, so no LLM call in the research graph runs without a stage describing it

#### Scenario: A research-review entry after a stop opens no stage

- **WHEN** research-review starts after research stopped at a limit
- **THEN** the app SHALL open no research-review activity stage, and the report node's stage SHALL
  replace the open one

#### Scenario: The activity stage carries no timing and no body

- **WHEN** an activity stage is closed
- **THEN** its title SHALL be unchanged from when it was opened, carrying no elapsed time, start time or end time, and the stage SHALL have received no content

#### Scenario: A failing run closes the open stage

- **WHEN** the research graph raises and the turn is delivered as a DIAL error
- **THEN** the app SHALL close the open activity stage with the failed status before the error is raised, and SHALL NOT leave a stage whose status is still unset

#### Scenario: The citation step is announced while it works

- **WHEN** the research graph has finished and the citation step has cited documents to resolve through the file-sharing tool
- **THEN** the app SHALL replace the graph's last activity stage with one naming the citation work, and SHALL close it before the report text is appended to the assistant content

#### Scenario: A citation step with nothing to do opens no stage

- **WHEN** the settled draft cites no document and carries no hyperlink, so the citation step has neither a call to make nor an edit to apply
- **THEN** the app SHALL open no activity stage for it, rather than one that opens and closes at the same instant

### Requirement: Assistant message content contains only model text
The DIAL response message content SHALL, in chronological order, contain only the
natural-language assistant text that each component is specified below to forward — never tool
calls, tool results, or structured non-text content blocks (e.g. Anthropic-style `thinking`
blocks, image blocks); those are conveyed via stages (for tool execution UI display) and via
the turn's persisted state (for observability, and for cross-turn replay of the preparation
agent's messages). Coverage differs by
component: preparation forwards its own text, while the research graph forwards none of
research-agent's, research-review's, or report-review's text — only the settled report — as the
next paragraph specifies.

**Preparation and research populate this content by entirely different means.** Preparation
streams its own `AIMessage` text token-by-token as the model produces it, including text on an
intermediate `AIMessage` that also carries `tool_calls` — not just the final text-only
`AIMessage` — and each of its tool calls becomes a DIAL stage alongside that streamed text. The
research graph SHALL NOT stream, or otherwise forward, any `AIMessage`'s text into
`message.content`: research-agent's own reasoning is discarded, whatever text accompanies its
tool calls, and its tool calls become DIAL stages only, as does each report review (see
**report-composition**). The research graph's sole contribution to `message.content` is the one
report the review loop settles on, appended once the loop ends (see **Streaming response path**
for the append-once cadence) — never streamed, and no other text of its own. After research stopped
at a limit, the channel's `research_stopped_note` comes before that report, as a paragraph of its
own. Besides the report, whose References section the app builds, it is the one text of the app's
own in `message.content` (see **research-wind-down**).

Text streamed from **distinct assistant messages** SHALL be separated by a `"\n\n"` in
`message.content`, so the segments render as separate paragraphs rather than running together;
the tokens of one message SHALL be concatenated untouched. The boundary is the message, not the
tool round: two segments SHALL be separated whether or not a tool ran between them — including
the same model call re-streamed after a transient failure, whose already-streamed fragment cannot
be retracted. The first segment of a turn SHALL take no leading separator. A streamed chunk
carries the id of the message it belongs to (the provider's response id, or one langchain_core
stamps per LLM run), which is what makes the boundary observable.

#### Scenario: Preparation's tool-using turn streams intermediate text alongside the final answer
- **WHEN** the preparation agent produces an intermediate `AIMessage` carrying both
  natural-language text (e.g. `"Plan: ..."`) and `tool_calls`, the tool call returns a result,
  and the agent then produces a final `AIMessage` with the answer
- **THEN** the DIAL response `message.content` SHALL contain the intermediate text followed by
  the final text, in that order, with a `"\n\n"` separator between them; tool stages SHALL still
  render between the two segments via the stage channel; the response content SHALL NOT contain
  serialized tool calls, tool result payloads, or `messages_to_dict` blobs

#### Scenario: Preparation's text-only turn (no tool calls)
- **WHEN** the preparation agent answers without invoking any tool, producing a single
  text-only final `AIMessage`
- **THEN** the DIAL response `message.content` SHALL equal that message's text, with no leading
  or trailing separator, streamed token-by-token

#### Scenario: Research-agent's tool-calling text never reaches content
- **WHEN** research-agent produces an `AIMessage` carrying both natural-language text and
  `tool_calls`
- **THEN** the tool call SHALL become a DIAL stage as usual, and the message's text SHALL NOT
  appear in `message.content` at any point in the turn — not streamed, not appended later

#### Scenario: A research turn's content is the report alone
- **WHEN** a turn hands off to research, the review loop settles on a report, and research did not
  stop at a limit
- **THEN** `message.content` SHALL gain exactly one addition from the research phase — that
  report, appended once — and no text from research-agent, research-review, or report-review
  SHALL appear in it at any point

#### Scenario: Structured content blocks flattened to text
- **WHEN** an `AIMessageChunk` carries `content` as a list of content blocks (e.g. `[{type: "text", text: "..."}, {type: "thinking", thinking: "..."}, {type: "image", ...}]`) instead of a bare string
- **THEN** the app SHALL append the concatenation of every `text`-typed block's `text` payload to `choice` and SHALL silently skip every non-text block (no append, no error, no stage)

#### Scenario: Cross-turn replay of tool messages
- **WHEN** a follow-up chat completion request arrives after an earlier turn in which the preparation agent called tools
- **THEN** the second turn's preparation agent SHALL receive the prior turn's preparation agent `AIMessage(tool_calls=…, content=…)` and `ToolMessage(...)` messages plus its final `AIMessage` as conversation history, reconstructed from the prior assistant message's `preparation.agent_messages` field, in the original order, instead of being limited to prior assistant text

#### Scenario: A new assistant message starts a new paragraph with no tool round between
- **WHEN** two text segments from distinct assistant messages reach the choice with no tool result between them
- **THEN** the app SHALL still insert a `"\n\n"` between them, because the boundary is the change of message

#### Scenario: Tokens of one message are not separated
- **WHEN** one assistant message streams as many chunks
- **THEN** the app SHALL append them with nothing inserted between, producing one paragraph
