# logging-policy

## Purpose
The service's logging policy: what each log level means (with a single-writer ownership rule
for ERROR), the metadata-only INFO request skeleton that makes a request's lifecycle readable
during incidents, the content allowlist that keeps message bodies, tool arguments, response
bodies, header values, and URL query strings out of log records at every level, and the
`LOG_PAYLOADS` opt-in that is the only path to payload-bearing records.

## Requirements
### Requirement: Log level semantics and ERROR ownership

The service SHALL emit log records according to these level semantics — DEBUG: developer
diagnostics (control flow, intermediate values, structure summaries); INFO: the operational
narrative (startup/configuration summaries plus the request skeleton), metadata-only; WARNING:
unexpected conditions the service handled, after which the request continues, possibly degraded;
ERROR: failures that affected the request outcome. A failure SHALL be logged at ERROR exactly
once, by the layer that owns its final handling (`raise_dial_error` in `error_resolution`);
layers that hand a failure onward — to a fallback path or by raising for an upstream handler —
SHALL log at most WARNING. Routine, expected per-request outcomes SHALL log at DEBUG.

#### Scenario: Failed request produces exactly one ERROR

- **WHEN** a turn fails with an unhandled exception
- **THEN** exactly one ERROR record is emitted (by `raise_dial_error`), carrying the stack trace
  and an 8-character `error_reference`

#### Scenario: Handled degraded condition logs WARNING, not ERROR

- **WHEN** a persisted assistant message's `custom_content.state` fails `PreparationDialState` validation
  and the turn falls back to visible-text history
- **THEN** the record is WARNING, and no ERROR is emitted for the condition

#### Scenario: Routine history fallbacks log at DEBUG

- **WHEN** an assistant message carries no custom content, or custom content whose state is not
  a dictionary (a legacy or plain-text turn)
- **THEN** the fallback records are DEBUG, not WARNING

#### Scenario: Chat-model construction logs at DEBUG

- **WHEN** a chat model is constructed for a request
- **THEN** the construction-parameters record is DEBUG, not INFO

### Requirement: LLM call logging

Every direct LLM call the service makes — a `create_agent` model call or a raw chain invocation
in a node or tool — SHALL log an INFO record carrying that call's message count and, when
available, its token usage including the cached-input-token count. A call's duration SHALL be
measured as wall-clock time around the call alone: the timer starts immediately before the model
is invoked and stops immediately after it returns or raises, so it excludes prompt assembly,
response parsing, and any other work the owning node performs before or after the call.

Where the same node also reports a broader duration to the user — a DIAL stage covering the whole
node, not just the call — that stage duration is a separate measurement and SHALL NOT be the
value logged for the call. A call that raises SHALL still be logged with its duration and message
count wherever the owning node already logs a record for that path, since both are known before
the call resolves; only token usage is unavailable.

#### Scenario: Duration excludes surrounding node work

- **WHEN** a node builds its prompt, invokes the model, and computes further state before logging
- **THEN** the logged duration reflects only the model invocation, not the prompt assembly or the
  later computation

#### Scenario: A node's own stage duration stays independent

- **WHEN** a node's LLM call feeds both a DIAL stage and an INFO log record
- **THEN** the stage's duration may cover the whole node while the log record's duration covers
  only the call

#### Scenario: A failed call is still logged

- **WHEN** report-review's LLM call, or a report revision's LLM call, raises
- **THEN** the record for that attempt still carries the call's duration and message count, with
  token usage marked unavailable

### Requirement: INFO request skeleton

At INFO level the service SHALL emit a metadata-only request lifecycle skeleton, each event a stable
message prefix plus `key=value` fields: (1) request received — deployment, message count, owned by
the chat completion; (1a) datasets fetched — server name, list-datasets attempts, dataset count
(absent when the list failed), structures requested, obtained and not obtained, and duration, owned
by the data-sources fetch and fired on every turn of a channel with a dataset server; (1b) glossary
fetched — the fields **data-sources-discovery** lists for it, owned by the same fetch and fired on
every turn of a channel that configures a glossary; (2) preparation completed — duration,
`research_started`, plan step count, outstanding question count, owned by `DeepResearchCompletion`;
(3) model call completed — agent name, duration, message count, finish kind, requested tool names,
content length, token usage when available including the cached-input-token count, owned by a
model-call logging middleware attached to every `create_agent` graph (preparation, research-agent,
playground); (4) tool call completed — tool name, tool_call_id, duration, outcome
(`success`/`error`), owned by the runner choke point that creates the DIAL stage; (5) query clarity
checked — duration, message count, outstanding question count, token usage when available including
the cached-input-token count, owned by the `update_query` preparation tool; (6) plan approval
checked — duration, message count, approval outcome, token usage when available including the
cached-input-token count, owned by the `approve_plan` preparation tool; (7) research iteration
reviewed — iteration number, duration, message count, verdict (`continue`/`report`), next-plan step
count, token usage when available including the cached-input-token count, owned by the
research-review node; (7a) research iteration budget exhausted — iteration count and the configured
cap, owned by the research router: the last permitted iteration gets no review call, so no
research-iteration-reviewed event can carry the hand-off, and both numbers are needed to read the
event without knowing the channel's configuration; (7b) added scope checked — duration, message
count, whether the plan adds scope (`added`), and token usage when available including the
cached-input-token count, owned by the report node, which makes the added-scope call once before the
first draft (see **research-execution**); a failed call logs a WARNING instead (see "A failed
added-scope call is one WARNING"); (8) report generated — draft ordinal (1 for the first draft,
incrementing per revision), duration, message count, which counts the added-scope note when the
writer received it, report length in characters and in measured words, token usage when available
including the cached-input-token count, owned by the report node; (8a) report reviewed — draft
ordinal, the review's duration, the `outcome` (`deliver`/`revise`), the draft's measured word count,
the configured ceiling, and the **number** of violations recorded against the draft, owned by the
report-review node. That number counts one combined list — the app's own rule violations, then the
blind review's, then the grounded review's items — because that list is what a revision acts on;
(8a') report blind-reviewed and (8a'') report grounded-reviewed — one record per review call (see
**faithful-relay**): draft ordinal, the call's duration, message count, which counts the added-scope
note when the call received it, the **number** of items the call returned, an `error` field naming
the exception kind when the call failed and nothing when it succeeded, and token usage when
available including the cached-input-token count, owned by the report-review node, which makes the
two calls concurrently, so each logs its own duration. The violations themselves, the grounded
review's items included, are LLM response text and SHALL NOT appear in these records or any other,
at any level — they are carried to the user in a DIAL stage instead (see **report-composition**);
(8b) report delivered without review — draft ordinal, the configured version budget, the draft's
measured word count, owned by the report router: an exhausted budget makes no review call, so no
report-reviewed event can carry it, and the router that decides the hand-off is where its research
counterpart (7a) is owned too; (8b') forbidden phrases replaced — the target (`report`, `query`,
`plan` or `status`), the number of candidates, of candidates that stayed as written and of
candidates replaced, and the duration, owned by the phrase replacement (see **forbidden-phrases**)
and fired, for a text that holds at least one candidate, during preparation once per
`update_query` call and once per `update_plan` call (counted over all its steps), during research
once per status, and at delivery once for the report; its number places it with the report events,
but its query, plan and status records come earlier in the turn; (8c) report citations resolved — the number of distinct document ids
the step requested, which is the documents cited where a pill can be drawn rather than every
document the report names, the number of those the file-sharing tool returned a URL for, the number
of those a publication title resolved for through the document-metadata resource, the number of
distinct dataset ids the step requested and the number of those the list-datasets tool reported a
usable page URL for, the number of distinct query ids the step requested and the number of those the
turn captured as queries with an explorer link — a usable data explorer URL — the number of
citations converted into annotations — which leaves out the annotations of References rows that
became pills, since a row is not a citation — the number of citation markers left in the delivered
text as written, the number of hyperlinks the step removed from the draft — links, images, autolinks
and bare URLs counted together, since the same pass removes them all and a delivered report may
reach a reader having had one taken out with no review record behind it — and the step's duration,
owned by the citation step (see **report-citations**), and fired on every turn that delivers a
report, including one that converted nothing. The titled count is bounded by the resolved count
rather than by the requested one. The step asks the metadata resource about every cited document, so
that read need not wait on the file-sharing call, and then counts only the titles of documents that
resolved a URL — so what this count reports is titles actually shown on pills, rather than every
title the answer carried. The two being equal is the ordinary case, and a gap between them is how a
channel with incomplete metadata reads. The step is shared with the annotations demo completion, so
the event fires there too; its resolved-document count means documents a URL was obtained for, by
whatever means that caller uses, and its titled count means documents a title was obtained for, the
demo taking each title from the caller's attachment rather than from the metadata resource; (9)
request completed — outcome (`completed`/`failed`), total duration, and on failure the same
`error_reference` as the ERROR record. Neither the `finish_iteration` sentinel tool nor the
`update_status` tool SHALL produce a tool-call event above DEBUG: neither performs research, and
`update_status` is surfaced to the user as the activity stage instead (see **dial-agent-with-mcp**).

Each event's message-count and duration fields follow the LLM-call-logging requirement above.

One `outcome` field carries the decision because the review model has no verdict field of its own:
an empty violation list is its approval (see **report-composition**), and the app folds its own
rule violations into that list before the decision is taken. The record therefore states that a
revision was required and how many violations it acts on, not whether the app's rules or the
review model raised them.

A report delivered with the review still unsatisfied SHALL be visible in the logs: an exhausted
version budget fires the report-delivered-without-review event, and a populated `error` field on
the report-blind-reviewed or report-grounded-reviewed event marks a review call that did not produce
a verdict; such a call SHALL additionally log a WARNING naming the failure kind.

A **failed revision** is recorded differently, because neither of the two report events can carry it:
the report-review node never runs for it (the graph leaves the loop instead, see
**research-execution**), and the report-generated event SHALL NOT fire for a draft that was never
produced. Its record SHALL therefore be a WARNING owned by the report node, naming the failure kind,
the ordinal of the revision that failed, the ordinal of the draft delivered in its place, and —
per the LLM-call-logging requirement — the failed call's duration and message count. The
delivered report is the one an earlier report-generated event already recorded.
None of these SHALL log report text — counts, outcomes, and durations only, per the content
allowlist.

A **citation that could not be resolved** is recorded as one WARNING owned by the citation step,
naming the failure kind — a tool the server does not advertise, a failed call, an unreadable
response, or ids the response omitted — beside the (8c) event, which fires either way. The warning
does not wait for the step to resolve nothing: a response that answered two of three ids still cost
the third document its pills, and the (8c) counts alone would leave that reading as a report that
happened to cite less. The one case in that family that is **not** a warning is an instance naming
no file-sharing tool at all, which only a deployment with no document server can be: it has no
document citations to convert, so this is a routine expected outcome of every turn it serves and is
recorded at DEBUG (see **report-citations**).

A **dataset that could not be resolved** is recorded the way an unresolved document is, because it
costs the same thing — a pill. The list-datasets call raising, an answer carrying no structured
result, and an answer that cannot be read as a list of dataset records SHALL each be one WARNING
naming the failure kind, beside the (8c) event. A channel that configures **no dataset server**, and so no
list-datasets tool, SHALL be recorded at DEBUG, for the reason the absent file-sharing tool is:
such a channel cites no dataset, so warning on every report it delivers would report its
configuration as a fault. A
**dataset the catalogue reports without a page URL** SHALL NOT warn at all — whether a dataset has a
portal page is the channel's own data rather than a fault — and the gap between the requested and
resolved dataset counts on the (8c) event is the whole record of it. A **dataset the list-datasets
tool reports without an explorer link**, and a list-datasets result whose `_meta` payload is
missing or unreadable, SHALL NOT warn either: the dataset then opens its page, which costs the
reader nothing a missing pill would, and whether a channel enables the payload is its own
configuration. Neither is recorded above DEBUG.

A **data-query citation that could not be resolved** is recorded at the citation step, because the
records it resolves against are captured throughout the research turn and only the citation step
knows which of them the report cites. Capturing a record SHALL log nothing above DEBUG: a data-query
tool is called many times per turn, and most of what it reports is never cited. Three outcomes
SHALL each be one WARNING, beside the (8c) event, and only on a turn whose report cites at least
one query id. Each SHALL have a message of its own that states the outcome in words, rather than a
shared message told apart by a token: these are outcomes of the turn, not failures of one call.

- **nothing captured** — the turn captured no data-query record at all. It has three causes: a
  `client_meta_key` that matches nothing the server sends, a server that does not emit the
  payload, and a turn whose research ran no data query while the report still cites a query id. The
  first two are configuration faults that cost every data-query pill; the third is a writer that
  invented ids and a review that did not catch them, its version budget spent. The message cannot
  tell them apart, so the code that logs it SHALL document all three. The warning carries how many
  query ids the report cites.
- **ids not captured** — the turn captured at least one record, and the report cites one or more
  query ids that match none of them. That is a writer that cited an id no tool reported, past the
  review's check. The warning carries how many such ids the report cites, never an id. It SHALL NOT
  be emitted on a turn that warns **nothing captured**: every cited id is then uncaptured, and one
  cause SHALL yield one warning.
- **unreadable payloads** — one or more tool results carried a payload under the configured
  `_meta` key that carries a `queries` field and could not be read as a list of query records. A
  payload without a `queries` field, which is what the list-datasets tool sends under the same key,
  is not a data-query payload and SHALL NOT count. The warning carries how many tool
  results did, never the payload.

A cited query id that the turn captured SHALL NOT warn, whether or not the query has an explorer
link and whether or not it returned data. A query without a link — a candidate, or a query that was
constructed but did not run — is cited only by a writer that broke its instructions past the
review's check, and the gap between the requested and resolved query counts on the (8c) event is
the whole record of it.

A **lookup the report review makes for its identifier checks** — the catalogue call, or a
document-metadata read — SHALL, when it fails, be one WARNING naming the same failure kind the
delivery would report, marked as made during review, and SHALL NOT be repeated for every draft: a
failed lookup is retried by the next check, and each failure is one record. The review's records
name how many ids a check found unknown, never an id.

The dataset counts keep counting **dataset markers** alone. A dataset reached only through a cited
query is read from the catalogue and listed in the References section, but it SHALL NOT be counted
among the dataset ids requested or resolved, so the two dataset counts keep describing the report's
`[dataset <urn>]` citations and the two query counts describe its `[data_query <id>]` ones.

A **title that could not be resolved** is graded one step lower throughout, because it costs a label
and never a pill. The document-metadata read raising, and an answer that cannot be read as an
id-to-metadata object, SHALL each be one WARNING naming the failure kind, beside the (8c) event. A
channel that configures no document server, and so no document-metadata resource, SHALL be recorded
at DEBUG, for the reason the absent file-sharing tool is: it has no document citations to label. A **document that simply carries no title** SHALL NOT
warn at all — a channel's metadata schema is its own and a key missing there is data variance rather
than a fault — and the gap between the resolved count and the titled count on the (8c) event is the
whole record of it.

Every record
of this step describes what it cites by count alone: the service's own call sites SHALL NOT log a
returned URL or any part of one, a file name taken from one, a document title, a cited document's
id, a dataset's name, a dataset's page URL, a cited dataset's id, a query id, a data explorer URL,
or a filter value of a query, at any level. Each of the four
answers — the file-sharing mapping, the document-metadata object, the dataset catalogue and the
data-query records captured from tool results — is a tool or resource response body, which the content allowlist keeps out of
every record, and how many ids a response omitted says everything a reader of the logs can act on.

#### Scenario: Successful research turn reads as a skeleton at INFO

- **WHEN** a turn runs preparation, hands off to research, and delivers a report on an instance
  whose version budget is above one, with all log levels at INFO
- **THEN** the log contains the request-received, preparation-completed, model-call, tool-call,
  research-iteration-reviewed, report-generated, report-blind-reviewed, report-grounded-reviewed,
  report-reviewed, and request-completed events, none
  carrying message bodies or tool arguments

#### Scenario: Tool failure is visible in the skeleton

- **WHEN** an MCP tool execution returns a `ToolMessage` with `status == "error"`
- **THEN** the tool-call event fires at INFO with `outcome=error`

#### Scenario: finish_iteration stays out of the INFO skeleton

- **WHEN** research-agent calls the `finish_iteration` sentinel
- **THEN** no INFO tool-call event is emitted for it

#### Scenario: update_status stays out of the INFO skeleton

- **WHEN** research-agent calls `update_status`
- **THEN** no INFO tool-call event is emitted for it

#### Scenario: Failed turn closes the narrative

- **WHEN** a turn fails after the request-received event
- **THEN** the request-completed event fires with `outcome=failed` and the same
  `error_reference` carried by the ERROR record

#### Scenario: Cached input tokens are visible in token usage

- **WHEN** a model response reports cached input tokens (LangChain
  `usage_metadata.input_token_details["cache_read"]`)
- **THEN** the corresponding model-call, query-clarity-checked, plan-approval-checked,
  research-iteration-reviewed, report-generated, report-blind-reviewed or report-grounded-reviewed
  event's token-usage field includes the cached count (counts only — no payload content)

#### Scenario: Usage absent stays graceful

- **WHEN** a model response carries no usage metadata
- **THEN** the event still fires, with its token-usage field marked unavailable

#### Scenario: An exhausted iteration budget is readable without the configuration

- **WHEN** an instance permits 10 iterations and the tenth finishes, so no review call is made
- **THEN** one INFO record SHALL carry both the iteration reached and the cap of 10, and no
  research-iteration-reviewed event SHALL fire for that iteration

#### Scenario: Model-call message count reflects the actual request

- **WHEN** a `create_agent` graph's model-call-completed event fires for a call whose assembled
  request carried the system message plus 12 conversation messages
- **THEN** the event's message count is 13, and no message body appears in the record

#### Scenario: Single-turn calls report a fixed message count

- **WHEN** research-review, report-review, `update_query`, or `approve_plan` makes its
  independent LLM call — a system message plus one rendered request message, regardless of how
  much the research transcript, report draft, or conversation has grown
- **THEN** the corresponding event's message count is 2, and the record contains no message body

#### Scenario: Report-generated message count includes the transcript

- **WHEN** the report node assembles its request — a system message, the research transcript, a
  report request, and (for a revision) a revision request — and invokes the model
- **THEN** the report-generated event's message count equals the length of that assembled list

#### Scenario: The citation step is readable in the skeleton

- **WHEN** a turn delivers a report citing three documents, the file-sharing tool resolves two of them, both of those resolve a title, and nine citations are annotated
- **THEN** the (8c) event SHALL state three document ids requested, two resolved, two titled, nine annotations emitted however many References rows became pills, the number of markers left in the text, the number of hyperlinks removed, and the step's duration — and SHALL carry no URL, no document title and no report text

#### Scenario: A citation step that resolved nothing still reports

- **WHEN** the file-sharing tool call fails and the report is delivered with every marker in place
- **THEN** the (8c) event SHALL fire with zero resolved documents, zero titled documents and zero annotations, and one WARNING SHALL name the failure kind

#### Scenario: A partial response warns even though the other pills were drawn

- **WHEN** the file-sharing tool answers with URLs for two of the three cited documents
- **THEN** the (8c) event SHALL state three document ids requested and two resolved, and one WARNING SHALL name the failure kind and the number of ids the response omitted — one — because that document's citations lost their pills; it SHALL NOT carry the id itself, the file name, or the URL

#### Scenario: An instance with no citation tool does not warn on every turn

- **WHEN** an instance configured with no document server — and so with no file-sharing tool — delivers a report carrying dataset citation markers
- **THEN** the (8c) event SHALL fire with zero resolved documents and zero annotations, the record naming the absent configuration SHALL be DEBUG, and no WARNING SHALL be emitted for it

#### Scenario: A missing title is a count, not a warning

- **WHEN** three documents resolve URLs and the metadata answer carries a usable title for two of them
- **THEN** the (8c) event SHALL state three resolved and two titled, and no WARNING SHALL be emitted for the third, whose citations keep their marker label

#### Scenario: A channel serving no documents does not warn on every turn

- **WHEN** an instance configured with no document server — and so with no document-metadata resource — delivers a report carrying dataset citations
- **THEN** the (8c) event SHALL fire with zero documents requested and zero titled, the record naming the absent configuration SHALL be DEBUG, and no WARNING SHALL be emitted for it

#### Scenario: A link removed from an unreviewed draft is still visible in the logs

- **WHEN** an instance whose version budget is 1 delivers its first draft and the deterministic pass removes a bare URL from it
- **THEN** the (8c) event SHALL report one hyperlink removed, so the removal is readable even though no report-reviewed event exists for that draft

#### Scenario: A turn citing datasets reads the dataset counts in the skeleton

- **WHEN** a turn delivers a report citing two documents and three datasets, the file-sharing tool
  resolves both documents, and the list-datasets tool reports a page URL for two of the three
  datasets
- **THEN** the (8c) event SHALL state three dataset ids requested and two resolved, beside the
  document counts, and SHALL carry no dataset name, no page URL and no dataset id

#### Scenario: A channel serving no datasets does not warn on every turn

- **WHEN** an instance configured with no dataset server — and so with no list-datasets tool —
  delivers a report that carries a dataset citation marker all the same
- **THEN** the (8c) event SHALL fire with zero datasets resolved, the record naming the absent
  configuration SHALL be DEBUG, and no WARNING SHALL be emitted for it

#### Scenario: A dataset with no portal page is not a warning

- **WHEN** the list-datasets tool answers with a record for every cited dataset, one of which
  carries no URL
- **THEN** no WARNING SHALL be emitted for that dataset, and the gap between the requested and
  resolved dataset counts on the (8c) event SHALL be the only record of it

#### Scenario: A turn citing data queries reads the query counts in the skeleton

- **WHEN** a turn delivers a report citing three distinct query ids, two of which the turn captured
  with a data explorer URL
- **THEN** the (8c) event SHALL state three query ids requested and two resolved, and SHALL carry no
  query id, no URL and no filter value

#### Scenario: A meta key matching nothing warns once

- **WHEN** a report cites two query ids and the turn captured no data-query record under the
  configured key
- **THEN** one WARNING SHALL state that nothing was captured, beside the (8c) event, no WARNING
  SHALL state that cited ids match no captured query, and the event SHALL state zero query ids
  resolved

#### Scenario: Ids the writer invented warn once with their count

- **WHEN** a report cites one query id the turn captured with an explorer link and two it never
  captured
- **THEN** the (8c) event SHALL state three requested and one resolved, and one WARNING SHALL state
  that cited ids match no captured query and carry the count `2`, with no query id

#### Scenario: A captured query without a link is a count, not a warning

- **WHEN** a report cites one query id the turn captured with an explorer link and one it captured
  without one
- **THEN** the (8c) event SHALL state two requested and one resolved, and no WARNING SHALL be
  emitted about the second id

#### Scenario: A report citing only data queries counts no datasets

- **WHEN** a report cites two queries with an explorer link run against one dataset and no
  `[dataset <urn>]`
  marker, and the catalogue reports a page URL for that dataset
- **THEN** the (8c) event SHALL state zero dataset ids requested and zero resolved, and two query
  ids requested and two resolved

#### Scenario: A failed review-time lookup is one warning

- **WHEN** the report review's document-metadata read fails for a draft, and the next draft's read
  succeeds
- **THEN** exactly one WARNING SHALL name the failure kind and say that the read was made during
  review, and it SHALL carry no document id

#### Scenario: Both reviews are readable in the skeleton

- **WHEN** report review judges draft 1, and the blind review returns two violations and the
  grounded review three items
- **THEN** one `Report blind-reviewed` record SHALL carry draft 1, the blind review's duration, its
  message count, an item count of 2 and its token usage; one `Report grounded-reviewed` record
  SHALL carry the same fields for the grounded review, with an item count of 3 and the cached input
  tokens; and the `Report reviewed` record SHALL carry a violation count that includes all five
  items; no record SHALL carry any item text

### Requirement: Status-tool misuse is logged as a warning

Two ways of calling `update_status` waste a model round trip or produce nothing the user can act
on, and the service SHALL record each as a WARNING so the pattern is diagnosable without reading
payloads: an assistant message whose only tool call is `update_status`, and an assistant message
carrying more than one `update_status` call.

Each record SHALL be emitted once per assistant message rather than once per tool call, and SHALL
carry counts only — how many tool calls the message held and how many of them were status calls.
The announced status text is a tool-call argument value and SHALL NOT appear in these records or
in any other, at any level, per the content allowlist.

#### Scenario: A status-only message warns once

- **WHEN** research-agent produces an assistant message whose only tool call is `update_status`
- **THEN** the service SHALL emit one WARNING naming the condition and the tool-call counts, and
  the record SHALL NOT contain the announced status text

#### Scenario: Repeated status calls in one message warn once

- **WHEN** research-agent produces an assistant message carrying three `update_status` calls
- **THEN** the service SHALL emit one WARNING for that message rather than one per call, carrying
  the number of status calls

#### Scenario: Correct usage is silent

- **WHEN** research-agent calls `update_status` exactly once alongside at least one research tool
- **THEN** no misuse WARNING SHALL be emitted for that message

### Requirement: A References section that could not be built is one WARNING

The citation step builds the report's References section from the metadata it has already resolved
(see **report-citations**). A failure of that build SHALL be recorded as **one WARNING** owned by
the citation step, naming the failure kind, beside the (8c) event, which fires either way.

It is a WARNING rather than an ERROR because it costs the section and nothing else: the report is
delivered, every pill the conversion earned is delivered with it, and no citation is lost. It is a
WARNING rather than a DEBUG because, unlike an absent file-sharing tool or an absent
list-datasets tool, it is never a configuration a deployment chose — the build reads data the
step already holds, so a failure in it is a fault in this application.

The record SHALL carry the failure kind and nothing drawn from a source: a row's cell values are
server-reported content, and a document title, a dataset's name, a cited id and a URL are each
already outside the content allowlist at every level. How many sources the section would have listed
is already readable from the requested-document and requested-dataset counts on the (8c) event, so
the warning adds no count of its own.

**A build that succeeded SHALL NOT be recorded at all**, at any level. The section is built on
every turn that delivers a report, so a record of the ordinary case would fire on every report and
say nothing the (8c) event does not already carry.

#### Scenario: A failed build warns once and delivers the report

- **WHEN** the citation conversion has finished and building the References section raises
- **THEN** exactly one WARNING SHALL name the failure kind, the (8c) event SHALL fire with its
  counts unchanged, the report SHALL be delivered with its pills and without the section, and the
  turn SHALL complete successfully

#### Scenario: The warning names no source

- **WHEN** a References build fails for a report citing three documents and two datasets
- **THEN** the WARNING SHALL carry the failure kind and SHALL NOT carry a document title, a dataset
  name, a cited id, a URL, or any cell value

#### Scenario: A built section is recorded nowhere of its own

- **WHEN** the References section is built and appended successfully
- **THEN** no record about it SHALL be emitted at any level, the (8c) event's requested-source
  counts already saying how many sources it listed

### Requirement: Content allowlist for log records

The service's own call sites SHALL NOT emit user/system/assistant/tool message bodies, tool-call
argument values, tool or LLM response bodies, attachment content, header values, or URL query
strings and fragments in log records at any level. Allowed values are structure: roles, counts,
sizes and lengths, durations, tool/deployment/model/agent names, identifiers, statuses and
outcome enums, error codes and types, finish reasons, MIME types, HTTP status codes, header
names, and URLs stripped to scheme, host, and path (DIAL relative `files/...` paths are allowed
once any query string is stripped). Stack traces and third-party exception text are allowed, but
the service's own exceptions SHALL NOT embed payload content in their messages, and a pydantic
`ValidationError` over content-bearing input (persisted conversation state, application
properties) SHALL be logged as its error count plus `loc` paths and error types — never its
rendered text or traceback.

#### Scenario: Image download failure logs a stripped URL

- **WHEN** an image download from DIAL files fails and the failure is logged
- **THEN** the logged URL contains no query string or fragment

#### Scenario: State validation failure logs structure only

- **WHEN** `PreparationDialState` validation of a persisted assistant state fails
- **THEN** the record carries the error count and the failing `loc` paths with error types, and
  no fragment of the persisted messages

#### Scenario: Application-properties validation failure logs structure only

- **WHEN** an instance's application properties fail validation
- **THEN** the WARNING carries the error count and the failing `loc` paths with error types, and
  no property values

### Requirement: Payload-debugging switch

Payload-bearing log records SHALL exist only behind the `LOG_PAYLOADS` opt-in: when it is
`false` (the default), the service SHALL emit no payload content at any level; when `true`, the
prompt-logging middleware SHALL be attached to every `create_agent` graph and SHALL log the
assembled LLM request (system message, messages, tool names) at DEBUG, with every string
truncated to `LOG_PAYLOADS_MAX_LENGTH` characters and an ellipsis marker recording the original
length. The switch SHALL be additive to the level: payload records are DEBUG-level, so
`LOG_PAYLOADS=true` alone (with levels at INFO) reveals nothing.

#### Scenario: Switch off means no payload records anywhere

- **WHEN** `LOG_PAYLOADS` is unset and every log level is DEBUG
- **THEN** no record contains prompt or message-body content from the service's own call sites

#### Scenario: Switch on emits truncated payload records at DEBUG

- **WHEN** `LOG_PAYLOADS=true` and `DEEP_RESEARCH_LOG_LEVEL=DEBUG`
- **THEN** each agent model call logs the assembled request with strings longer than
  `LOG_PAYLOADS_MAX_LENGTH` truncated and marked with the original length

#### Scenario: Switch alone reveals nothing

- **WHEN** `LOG_PAYLOADS=true` and all log levels are INFO
- **THEN** no payload record reaches any handler

### Requirement: Research snapshot events are part of the INFO skeleton

The INFO request skeleton SHALL carry four events of **research-resume**, each a stable message
prefix plus `key=value` fields. Snapshot saved and failure recorded (next requirement) are owned by
the failed turn's persistence. Snapshot reused and snapshot discarded are owned by the snapshot
lookup when research starts. Their fields SHALL be ids, names, counts and sizes only, per the
content allowlist.

#### Scenario: A saved snapshot is recorded before the turn's error

- **WHEN** a research run fails and its snapshot is persisted
- **THEN** one INFO "snapshot saved" record SHALL carry the plan id, whether the snapshot is
  resumable, the resume point, the iteration count, the number of research-agent messages, the
  latest draft number, the number of data-query records, and the sizes in bytes of the snapshot and
  of the whole state
- **AND** for a snapshot that is not resumable it SHALL also carry the reason it names,
  `repeating_failure` or `image_upload_failed`, and for `repeating_failure` the failure class,
  `input_rejected` or `step_budget_exhausted`, and nothing about the failure's content
- **AND** it SHALL precede the turn's single ERROR record and its failed "request completed" record

#### Scenario: A reused snapshot is recorded with the facts of its stage

- **WHEN** research resumes from a snapshot
- **THEN** one INFO "snapshot reused" record SHALL carry the same facts as the "[DEBUG] reusing
  snapshot" stage: the plan id, the resume point, the iteration count, the number of research-agent
  messages, the latest draft number, and the restored model calls of the interrupted iteration or
  the report-review round where the resume point has one

#### Scenario: A discarded snapshot is recorded with its reason

- **WHEN** research starts and the latest snapshot will not be resumed
- **THEN** one INFO "snapshot discarded" record SHALL carry the snapshot's plan id when it reads as
  a string, the current plan id, and the reason, `plan_changed`, `not_resumable`, `image_missing`,
  `version_unsupported` or `unreadable`, for `not_resumable` the reason the record names when that
  reads as a known reason, and the resume point the snapshot names when that reads as a known
  resume point

#### Scenario: No snapshot record carries research content

- **WHEN** any of the four records is written
- **THEN** it SHALL NOT carry message text, the query, a plan step, draft text, a query id, a URL or
  any part of a tool result, at any level

### Requirement: A failure record without a snapshot is one INFO record

When a failed turn persists its failure record without a snapshot (**research-resume**), the app
SHALL write one INFO "failure recorded" record that names the reason no snapshot was saved:
`preparation_failed` for any failure before the research runner was created, `no_graph_state` or
`snapshot_failed`. It SHALL carry
nothing about the failure's content, and SHALL precede the turn's single ERROR record, so the logs
say why a failed turn left no snapshot.

#### Scenario: A snapshot image that cannot be downloaded is recorded as no_graph_state

- **WHEN** research starts, a matching resumable snapshot is found, and one of its images still
  fails with HTTP 503 after its last attempt
- **THEN** the logs SHALL hold one INFO "failure recorded" record with reason `no_graph_state`, not
  `preparation_failed`, followed by exactly one ERROR record

#### Scenario: A failure in preparation is recorded

- **WHEN** the approval check fails with a quota error
- **THEN** the logs SHALL hold one INFO "failure recorded" record with reason `preparation_failed`
  and no "snapshot saved" record, followed by exactly one ERROR record, for the quota error

### Requirement: A snapshot or failure record that could not be saved is one WARNING

When building, encoding or saving a snapshot raises, or building, encoding or saving the failure
record raises, the app SHALL log one WARNING that names the exception's class: one WARNING per
state that could not be saved. It SHALL NOT log this at ERROR: the turn's single ERROR record
belongs to the original failure, which the turn still raises.

#### Scenario: The snapshot fails while a quota error is handled

- **WHEN** research-agent fails with a quota error and building the snapshot then raises
- **THEN** the logs SHALL hold one WARNING naming the snapshot failure's exception class, one INFO
  "failure recorded" record with reason `snapshot_failed` and no "snapshot saved" record, followed
  by exactly one ERROR record, for the quota error

### Requirement: A failure after the report is written is one WARNING

When a step fails after the report loop settled a draft (**research-resume**), the app SHALL log
one WARNING that names the step and the exception's class, and SHALL log no ERROR record for it,
because the turn completes. The citation step's own failure records keep their existing form. When the full
state of the final save cannot be built, encoded or written, the WARNING SHALL also say what was
saved instead: `saved=closing_state`, or `saved=nothing` when no state could be written.

#### Scenario: The final save falls back to the closing state

- **WHEN** research delivered its report and the turn's full state cannot be encoded
- **THEN** the logs SHALL hold one WARNING naming the save, the exception's class and
  `saved=closing_state`, no ERROR record, and the turn's "request completed" record SHALL carry
  `outcome=completed`

### Requirement: A retried snapshot image download is one WARNING per failed attempt

When a snapshot image download fails and another attempt will follow, the app SHALL log one
WARNING. The record names the attempt number, the exception's class and the file URL stripped of
its query string and fragment. A download whose last attempt fails is not logged here: it fails the
turn, which logs its one ERROR.

#### Scenario: A download that succeeds on its second attempt

- **WHEN** a snapshot image's first download fails with HTTP 502 or 503 and its second succeeds
- **THEN** the logs SHALL hold one WARNING for the first attempt and no ERROR

### Requirement: A snapshot image upload failure is one WARNING per failed attempt

When a snapshot image upload fails and another attempt will follow, the app SHALL log one WARNING
naming the attempt number and the exception's class. When an image still cannot be uploaded after
its last attempt, the app SHALL log one WARNING for that image, naming its MIME type, its size and
the exception's class. A files bucket that cannot be resolved is one failure, logged once as one
WARNING, not once per image. None of these is an ERROR: the turn's single ERROR record belongs to
the original failure, and a snapshot whose upload failed is still saved, marked not resumable
(**research-resume**).

#### Scenario: An upload that succeeds on its third attempt

- **WHEN** a snapshot image's first two uploads fail with HTTP 503 and its third succeeds
- **THEN** the logs SHALL hold two WARNING records for that image, one per failed attempt, and no
  ERROR record for the upload

### Requirement: A snapshot image that is gone is one WARNING

When a snapshot image's download answers 404 and the snapshot is discarded (**research-resume**),
the app SHALL log one WARNING naming the file URL stripped of its query string and fragment, besides
the INFO "snapshot discarded" record with the reason `image_missing`. A WARNING, not an INFO, because
a file of a saved snapshot should not vanish while the snapshot can still be resumed, and a
permission fault can answer 404 too. It is not an ERROR: the turn goes on and runs research.

#### Scenario: A snapshot with a deleted image

- **WHEN** research starts and one image of the matching resumable snapshot answers 404
- **THEN** the logs SHALL hold one WARNING for that image, one INFO "snapshot discarded" record with
  the reason `image_missing`, and no ERROR record for it
### Requirement: A snapshot that cannot be read is one WARNING

When research starts and the latest snapshot is discarded because its format version is not one
this code reads or because it cannot be read (**research-resume**), the app SHALL log one WARNING
besides the INFO "snapshot discarded" record. The WARNING names the discard reason and the cause:

- for `version_unsupported`, the format version found when it is an integer, and otherwise only
  the JSON type found, under a key of its own;
- for `unreadable` in the header, the field that could not be read (the record itself, the plan id
  or the resumable mark) and the JSON type found;
- for `unreadable` in the body, the part that failed (the record's validation, the research-agent
  messages or the data-query records) and the exception's class. For a pydantic `ValidationError`
  it carries only the error count, the `loc` paths and the error types, per the content allowlist,
  never the rendered text or a traceback. For any other exception it carries the stack trace.

A WARNING, not an INFO, because each case means a user's saved progress was thrown away: an
unreadable snapshot is a bug in the code that wrote it or read it, and a version discard means a
rollback or a deploy cost a resume, which whoever ran it needs to see. It is not an ERROR: the turn
goes on and runs research.

#### Scenario: A snapshot that fails validation

- **WHEN** research starts and the matching resumable snapshot fails validation
- **THEN** the logs SHALL hold one WARNING naming the reason `unreadable`, the part that failed,
  the exception's class, the error count, the `loc` paths and the error types, one INFO "snapshot
  discarded" record with the reason `unreadable`, and no ERROR record for it

#### Scenario: A snapshot of another version

- **WHEN** research starts and the matching resumable snapshot carries a format version this code
  does not read
- **THEN** the logs SHALL hold one WARNING naming the reason `version_unsupported` and the version
  found, one INFO "snapshot discarded" record with the reason `version_unsupported`, and no ERROR
  record for it

### Requirement: A failed added-scope call is one WARNING

When the added-scope call fails or gives no answer within its time limit, the report node SHALL log
one WARNING that names the failure kind, the call's duration and its message count, and the request
SHALL go on without the added scope (see **research-execution**). The record SHALL NOT carry the
exception's message, because a message can repeat model or tool content; the debug stage shows it
instead. A call that answers SHALL be one INFO record, the added-scope-checked event of the INFO
request skeleton, and never carries the answer's text. The duration of both records covers the model
call alone.

#### Scenario: A timed-out added-scope call

- **WHEN** the added-scope call gives no answer within 30 seconds
- **THEN** one WARNING SHALL carry `error=TimeoutError` and the duration, no ERROR SHALL be logged
  for it, and the turn SHALL complete with its report

#### Scenario: An answered added-scope call

- **WHEN** the added-scope call answers that the plan adds scope
- **THEN** one INFO record SHALL carry `added=True`, the duration and the token usage, and SHALL NOT
  carry the answer
