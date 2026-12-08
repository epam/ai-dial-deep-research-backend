# Spec Delta

## Purpose

Keep the phrases a channel's client rules forbid out of the text Deep Research shows its user —
the delivered report, the research query and the research plan — while a phrase that names a
source stays as the source writes it.

## ADDED Requirements

### Requirement: The guard checks the delivered report

On a channel whose client rules forbid a phrase (see **application-config-schema**), the app SHALL
check the report once per turn, on the draft the report loop settled on, before the citation step
(see **report-citations**), which receives the checked text. The check SHALL run on an approved
draft, on the last permitted version that went unreviewed, and on the previous draft after a failed
revision. The research record's drafts SHALL stay as the writer wrote them.

#### Scenario: The last permitted version is checked

- **WHEN** a channel forbids "jobless rate", and the last permitted version, which no review saw,
  says "The jobless rate rose to 4.2%"
- **THEN** the delivered report SHALL say "The unemployment rate rose to 4.2%", as the rule's
  writer part says, and the research record's last draft SHALL still say "jobless rate"

#### Scenario: The draft kept after a failed revision is checked

- **WHEN** a revision call fails and the loop delivers the previous draft, which uses the phrase
- **THEN** the delivered report SHALL carry the checked text of that draft

### Requirement: The guard checks the recorded query and plan

On such a channel, `update_query` SHALL record the checked query, and its clarity check SHALL judge
the checked query. `update_plan` SHALL record the checked steps, and its returned block SHALL show
them, so the plan the agent presents verbatim is the checked plan. The steps of one `update_plan`
call SHALL be checked together. The query and the plan SHALL use the channel's term also when the
user wrote the phrase.

#### Scenario: The recorded plan is the checked plan

- **WHEN** the user asks about the jobless rate and the agent calls `update_plan` with the step
  "Retrieve the jobless rate for 2024."
- **THEN** the recorded plan and the returned block SHALL carry "Retrieve the unemployment rate
  for 2024."

#### Scenario: A plan step that names a source

- **WHEN** the rule's `allowed_names` hold "Jobless rate index" and the agent calls `update_plan`
  with the step "Retrieve the Jobless rate index for 2024."
- **THEN** the recorded plan SHALL carry the step as given, with no guard call

### Requirement: What the guard does not check

The guard SHALL NOT check the preparation agent's own messages, which the client rule's
`preparation_agent` part alone governs. It SHALL NOT check the research agent's tool calls or the
research reviews, since research must search the sources under the words they use. It SHALL NOT
run inside the report loop: the reviews alone judge a draft under review. A channel whose client
rules forbid no phrase SHALL get no check and no model call.

#### Scenario: A channel without forbidden phrases

- **WHEN** no client rule of a channel forbids a phrase
- **THEN** the report, the query and the plan SHALL reach the user with no guard call

### Requirement: How a forbidden phrase is found

A phrase SHALL be found as whole words, in any case, with any white space, a line break, a hyphen,
a soft hyphen or a Unicode hyphen or dash between its words. Markdown emphasis and code marks
between or around its words, and `&nbsp;`, SHALL NOT hide it. A longer word that starts with the
phrase's last word SHALL NOT match. A match that crosses from one part into the next is not a use.

#### Scenario: Case, separators and emphasis

- **WHEN** a channel forbids "jobless rate" and a text writes "Jobless Rate", "jobless-rate",
  "jobless–rate", "**jobless** rate" or "jobless" at the end of a line with "rate" on the next
  line of the same paragraph
- **THEN** each SHALL be a use

#### Scenario: A longer word

- **WHEN** a channel forbids "jobless rate" and a text writes "jobless rates"
- **THEN** it SHALL NOT be a use

#### Scenario: A heading's last word and the next line

- **WHEN** a heading ends with "jobless" and the paragraph after it starts with "Rate"
- **THEN** it SHALL NOT be a use

### Requirement: A link address holds no use

A match inside a link address SHALL NOT be a use. A link address is the parentheses of a Markdown
link, with the title they hold, or a bare web address.

#### Scenario: A link address

- **WHEN** a channel forbids "jobless rate" and a text links to
  `https://example.org/jobless-rate/2024`
- **THEN** it SHALL NOT be a use

### Requirement: Only the parts that use a phrase reach the model

A text SHALL be split into parts: each heading, each table cell, and each sentence of a paragraph,
of a list item or of a quotation block. A code block SHALL hold no part. Only a part that uses a
phrase outside a known source name SHALL reach the model, and every other character of the text
SHALL come back unchanged. A call SHALL carry at most 20 parts, and the calls of one check SHALL
run in parallel.

#### Scenario: The rest of the report is untouched

- **WHEN** one sentence of a paragraph uses the phrase
- **THEN** only that sentence SHALL reach the model, and the other sentences SHALL be delivered
  byte for byte

### Requirement: Known source names keep a phrase without a call

The known source names SHALL be the `allowed_names` of every client rule, and the names the turn
knows that hold a phrase: the catalogue's dataset names and, for the report, the titles of the
documents it cites. A use inside a known source name, written in the name's own case, SHALL keep
the phrase without a call. A known name SHALL keep the phrase of every rule, not only the phrase of
the rule that lists it.

#### Scenario: An allowed name in its own case

- **WHEN** a rule forbids "jobless rate" and allows "Jobless rate index", and a part says "The
  Jobless rate index rose to 104.2"
- **THEN** the part SHALL NOT reach the model and SHALL be delivered as written

#### Scenario: An allowed name in another case

- **WHEN** the part says "The jobless rate index rose to 104.2"
- **THEN** the part SHALL reach the model, which decides whether it names the index

### Requirement: The guard call's system message

Each call SHALL go to `gpt-5.6-luna`, with no reasoning. Its system message SHALL say what the text
is, a research report or a research query and plan, and carry each client rule that forbids a
phrase, under its name, with its phrases and the part that says what to write instead. It SHALL say
that a rewording keeps every number, citation marker and Markdown mark.

#### Scenario: The rule's part for the report

- **WHEN** a rule sets both `report_writer` and `preparation_agent`
- **THEN** the report's call SHALL carry the `report_writer` part, and the query and plan's call
  SHALL carry the `preparation_agent` part

### Requirement: The part that says what to write instead

For the report, the call SHALL carry the rule's `report_writer` part, or its `preparation_agent`
part when the rule has no writer part. For the query and the plan, it SHALL carry the rule's
`preparation_agent` part, or its `report_writer` part when the rule has no preparation part.

#### Scenario: A rule with a writer part only

- **WHEN** a rule forbids "jobless rate" and sets only `report_writer`
- **THEN** the query and plan's call SHALL carry the `report_writer` part

### Requirement: The system message says where a phrase stays

The system message SHALL say that a phrase stays only in a source name: the name of a publication,
a publication series, a dataset or a data series. It SHALL say that a phrase in a quotation is
changed and the quotation marks stay, also when a source or the user wrote the phrase.

#### Scenario: A quotation

- **WHEN** a channel forbids "jobless rate"
- **THEN** the system message SHALL tell the model to change the phrase in a quotation and to keep
  the quotation marks

### Requirement: The guard call's human message

The human message SHALL carry the known source names that hold a phrase, when there are any, then
the parts. Each part SHALL carry its number, its location, the sources it cites, the names the
sources give that it uses in any case, up to three excerpts of the sources that use a phrase, and
its text. A second ask about a part SHALL also carry what the last answer got wrong and that
answer's text.

#### Scenario: The model sees why the phrase is there

- **WHEN** a part says "The jobless rate index rose to 104.2 [data_query q3]" and a tool result
  of the research gives a series named "Jobless rate index"
- **THEN** the part SHALL carry that name under the names the sources give, and the excerpt of the
  tool result around it

### Requirement: The context of a part

A part's location SHALL be a heading, a table cell with its whole row, or a sentence with its
section's heading and the sentence before it. The sources a report part cites SHALL be its
citation markers, each with the cited publication's title or dataset's name when the turn knows
it. A name the sources give SHALL be a whole quoted value or a list item's label in a source, of
at most 12 words, that holds a phrase. The excerpts SHALL be those sharing most words with the part.

#### Scenario: A long source value is not a name

- **WHEN** a tool result's `"text"` value is a 20-word sentence that uses the phrase
- **THEN** it SHALL NOT be listed among the names the sources give

### Requirement: The guard call's sources and output

The sources SHALL be, for the report, the data-sources string and each successful tool result of
the research transcript, and for the query and the plan, the data-sources string. The call SHALL
NOT receive the rest of the text, the conversation, any other part of
the research or any image. It SHALL return, per part: its number, its source names that hold a
phrase, an action (`keep` or `reword`), and for `reword` the whole part reworded.

#### Scenario: The call never sees the whole report

- **WHEN** a report of ten paragraphs uses the phrase in one sentence
- **THEN** the call SHALL carry that sentence and its context, and no other sentence of the report
  outside that context

### Requirement: A source name the guard accepts

A source name SHALL count when it holds a known source name, or when it holds more words than the
phrase, at most 12 words, and a source writes it word for word, in the same case. When the part
writes a source name that counts in another case, the app SHALL change the case of the name's
letters to the source's. It SHALL keep the Markdown marks and the separators inside the name, and
a capital letter that opens the part.

#### Scenario: A series name a tool result writes

- **WHEN** a part says "The youth jobless rate, total series rose", a tool result names the series
  "Youth jobless rate, total", and the model gives that name
- **THEN** the delivered part SHALL say "The Youth jobless rate, total series rose"

#### Scenario: Emphasis inside a name

- **WHEN** a part says "The **youth jobless rate**, total series rose", and the model gives the
  name "Youth jobless rate, total" that a tool result writes
- **THEN** the delivered part SHALL say "The **Youth jobless rate**, total series rose"

#### Scenario: A name that opens a sentence

- **WHEN** a tool result names a series "youth jobless rate, total", a part starts with "Youth
  jobless rate, total rose", and the model gives the name
- **THEN** the part SHALL keep its capital letter, and the name SHALL count

#### Scenario: A claimed name of more than 12 words

- **WHEN** the model gives, as a source name, a 16-word sentence that a tool result holds word for
  word
- **THEN** the name SHALL NOT count

### Requirement: A quotation does not keep a phrase

A use inside quotation marks SHALL be a use like any other, also when a source holds the quoted
words word for word, and when the user wrote them. The guard SHALL NOT accept an answer that keeps
such a use outside a source name.

#### Scenario: A quotation the sources hold

- **WHEN** a part says: The bulletin says: "the jobless rate is likely to fall", a tool result
  holds those words, and the model keeps the part
- **THEN** the guard SHALL ask again, and SHALL accept only a rewording that removes the phrase

#### Scenario: The user's words in quotation marks

- **WHEN** a part says: The query asks for "the jobless rate by region", and the model rewords it
  to: The query asks for "the unemployment rate by region"
- **THEN** the guard SHALL accept the rewording

### Requirement: An answer the guard accepts

After an answer, every use of a phrase in the part SHALL stand inside a known source name or a
source name that counts. A rewording SHALL keep every number in its
order, every citation marker in its order, every link address, every table bar, and the part's
lines: it adds no line break and no blank line. It SHALL also keep each known source name and each
source name that counts, as many times as the part writes it in the name's own case.

#### Scenario: A rewording that drops a citation marker

- **WHEN** a rewording drops "[doc 3, page 2]"
- **THEN** the guard SHALL NOT accept it

#### Scenario: A rewording that moves a number

- **WHEN** a rewording turns "rose 5% in 2024" into "rose 2024% in 5"
- **THEN** the guard SHALL NOT accept it

#### Scenario: A rewording that changes a link address

- **WHEN** a part uses the phrase in its prose and links to an address that holds the phrase, and
  a rewording changes the address
- **THEN** the guard SHALL NOT accept it

#### Scenario: A rewording that changes a known source name

- **WHEN** a part writes the allowed name "Jobless rate index" and uses the phrase outside it, and a
  rewording writes "Unemployment rate index"
- **THEN** the guard SHALL NOT accept it

### Requirement: A failed answer is asked about once more

A part whose answer fails a check SHALL be asked about once more, with the failure. A part that
fails again, or that a failed call left, SHALL be delivered as written and counted as unresolved.

#### Scenario: A rewording that changes a number

- **WHEN** a rewording turns 4.2% into 4.3%
- **THEN** the guard SHALL ask again, and SHALL deliver the part as written if the second answer
  fails too

### Requirement: The guard never fails a turn

A failed guard call SHALL leave its parts as written, and the report, the query or the plan SHALL
go on. A failure of the report's check as a whole SHALL deliver the settled draft as the loop
settled it and log one WARNING naming the step. No stage SHALL be shown for the check.

#### Scenario: A failed call

- **WHEN** the guard call raises on the report's check
- **THEN** the report SHALL be delivered as the loop settled it, the turn SHALL complete, and the
  WARNING SHALL carry the exception kind and no text

### Requirement: Parts with the same text are asked about once

Within one check, parts with the same text SHALL be asked about once and SHALL get the same
wording.

#### Scenario: The same cell in two tables

- **WHEN** two tables of a report each hold the cell "Jobless rate"
- **THEN** one part SHALL reach the model, and both cells SHALL be delivered with the same wording

### Requirement: The guard's log records

Each check that finds a part with a phrase SHALL log one INFO record with the target, the counts of
parts, kept, reworded and unresolved parts, the calls, the duration and the token usage. A check that
leaves an unresolved part SHALL log one WARNING with the target, the unresolved count and the failed call's
exception kind. No record SHALL carry a part's text, a name, a title or any source text (see
**logging-policy**).

#### Scenario: An unresolved part

- **WHEN** a part stays unresolved
- **THEN** the WARNING SHALL carry `unresolved=1` and no text of the part
