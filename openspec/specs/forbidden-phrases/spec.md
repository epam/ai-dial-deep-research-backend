# forbidden-phrases Specification

## Purpose
Keeps a client rule's forbidden phrases out of the text Deep Research writes for its user, the
delivered report, the recorded research query, the recorded plan and the research status lines, by
replacing each use with the rule's replacement. What the citation step adds from source metadata
after the replacement, such as the citation pills and the References section, is outside its reach.

## Requirements

### Requirement: Phrases are replaced in the report, the query, the plan and the status lines

On a channel whose client rules set `forbidden_phrases` (see **application-config-schema**), the
app SHALL replace the forbidden phrases in four texts:

- the delivered report: once per turn, on the draft the report loop settled on, before the
  citation step (see **research-execution**). This is the approved draft, the last permitted
  version that went unreviewed, or the earlier draft kept after a failed revision;
- the query that `update_query` records, before the clarity check reads it;
- each plan step that `update_plan` records (see **clarification-and-plan-alignment**);
- each status that research-agent announces through `update_status`, before the activity stage
  that shows it opens (see **dial-agent-with-mcp**, "Research progress surfaced as one open
  activity stage"). When one message joins several statuses into one title, the joined title is
  the text.

In each text, the app SHALL find the **candidates** (requirement "Which text is a candidate"),
leave out the ones that stay (requirement "Candidates that stay as written"), and replace every
other candidate (requirement "How a candidate is replaced"). The replacement is deterministic and
makes no model call.

The **replaced draft** is the settled draft after the replacement. When the channel forbids no
phrase, or when the replacement fails, the replaced draft is the settled draft unchanged. The
citation step runs on the replaced draft. The drafts that the research record stores SHALL stay as
the writer wrote them. A channel whose client rules set no `forbidden_phrases` SHALL get every
text unchanged.

Example rule for the scenarios of this capability: the phrase "jobless rate" with the replacement
"unemployment rate".

#### Scenario: The last permitted version is replaced

- **WHEN** the report loop ends on its last permitted version, which no review saw, and that draft
  writes "The jobless rate rose."
- **THEN** the delivered report SHALL write "The unemployment rate rose.", and the research record
  SHALL keep the draft as the writer wrote it

#### Scenario: The recorded plan uses the replacement

- **WHEN** the agent calls `update_plan` with the step "Find the jobless rate of France"
- **THEN** the recorded plan and the block that `update_plan` returns SHALL hold "Find the
  unemployment rate of France"

#### Scenario: A status line uses the replacement

- **WHEN** research-agent calls `update_status` with "Checking jobless rate data"
- **THEN** the activity stage SHALL open with the title "Checking unemployment rate data"

#### Scenario: A channel without forbidden phrases

- **WHEN** no client rule of the channel sets `forbidden_phrases`
- **THEN** the report, the query, the plan and the status lines SHALL be recorded and shown exactly
  as before

### Requirement: Only client rules forbid phrases

A generic rule that sets `forbidden_phrases` SHALL fail when the application starts, because what
the channel never says is the channel's own rule.

#### Scenario: A generic rule with forbidden phrases

- **WHEN** a generic policy holds a rule that sets `forbidden_phrases`
- **THEN** the application SHALL fail to start with an error that names the rule

### Requirement: Text that the replacement does not reach

The replacement SHALL NOT change:

- the preparation agent's own messages, which the client receives while the model writes them;
- what research searches or reads: the research agent's tool calls and the tool results;
- the debug stages (see **debug-stages**), which a deployment shows only when `SHOW_DEBUG_STAGES`
  is set;
- what the citation step adds after the replacement: the citation pills, which show a cited
  publication's title as its metadata gives it, the data-query cards, the References section, and
  the glossary group and the glossary table, with each glossary term and its definition.

#### Scenario: The glossary group keeps its term

- **WHEN** the settled draft cites `[glossary jobless rate]` on a channel that configures a
  glossary
- **THEN** the citation step SHALL deliver the glossary group and the glossary table with the term
  "jobless rate" as the glossary writes it

### Requirement: Which text is a candidate

A **candidate** SHALL be a piece of text that holds all the words of one forbidden phrase, in their
order, and meets each of these criteria:

- **Case.** Each word SHALL match in any case.
- **Whole words.** Once the Markdown marks listed below are left out, no letter or digit SHALL
  stand directly before the first word or directly after the last word. A word that only begins
  with the phrase's last word, such as a plural, is therefore no candidate.
- **Separators.** Between two words there SHALL be one or more of these characters, in any mix:
  - white space: any white space character other than a line break, such as a space, a tab or a
    non-breaking space, also written as the entity `&nbsp;`;
  - at most one line break, when the line before it is not a heading (`#`), because a heading is
    one line, and when the line after it does not start a list item (`-`, `*`, `+` or a number
    with `.` or `)`, followed by a space or a tab), a quotation line (`>`), a heading (`#`), a
    table row (`|`) or a code fence (```` ``` ```` or `~~~`);
  - a hyphen, a soft hyphen, or a Unicode hyphen or dash (U+2010 to U+2015).
- **Markdown marks.** The emphasis and code marks `*`, `_`, `~` and `` ` `` SHALL be allowed
  anywhere between and around the words, in any number.

Any other character between two words SHALL make the text no candidate, for example a slash, a
full stop, a Markdown link (`[jobless](url) rate`) or an HTML tag. The **span** of a candidate SHALL
run from its first letter to its last letter, so a mark run before the first word or after the
last word is outside the span.


#### Scenario: Candidates in different forms

- **WHEN** the text holds "Jobless rate", "JOBLESS RATE", "jobless-rate", "jobless&nbsp;rate",
  "jobless\nrate" inside a paragraph, "**jobless** rate" and "_jobless rate_"
- **THEN** each SHALL be a candidate

#### Scenario: Two list items hold no candidate

- **WHEN** one list item ends with "jobless" and the next list item starts with "rate"
- **THEN** the text SHALL hold no candidate

#### Scenario: A heading and the next line hold no candidate

- **WHEN** a heading ends with "Jobless" and the line after it starts with "rate"
- **THEN** the text SHALL hold no candidate

#### Scenario: A longer word holds no candidate

- **WHEN** the text holds "jobless rates" or "2020_jobless rate"
- **THEN** it SHALL hold no candidate, and it SHALL stay as written

### Requirement: Candidates that stay as written

No name keeps a forbidden phrase. A name that holds the phrase SHALL be replaced like any other
text: a publication title, a dataset name, a data series or indicator name, a publication series
name and an organisation name. A changed title is a smaller harm than a forbidden phrase that stays.

A candidate SHALL stay as written only when its span stands wholly inside a piece of markup, found
in the original text before any replacement:

- a link address: the destination in the parentheses of a Markdown link, or a bare web address
  that starts with `http://` or `https://`;
- a citation marker, in each form that the citation step reads (see **report-citations**): a
  document marker such as `[doc 12, page 3]`, a dataset marker such as `[dataset IMF:WEO]`, a
  data-query marker such as `[data_query q1]`, and, in the report on a channel that configures a
  glossary, a glossary marker such as `[glossary jobless rate]`.

#### Scenario: A cited publication title is replaced

- **WHEN** the report cites document 3, titled "ACME Jobless Rate Review 2025", and writes
  "*ACME Jobless Rate Review 2025* [doc 3, page 1]"
- **THEN** the report SHALL write "*ACME Unemployment Rate Review 2025* [doc 3, page 1]", and the
  citation pill SHALL still show the title as the metadata gives it

#### Scenario: A dataset name is replaced

- **WHEN** the catalogue holds a dataset named "ACME Jobless Rate Survey" and the text writes that
  name
- **THEN** the name SHALL become "ACME Unemployment Rate Survey"

#### Scenario: A link address

- **WHEN** the text holds `[the release](https://example.org/jobless-rate-2026)`
- **THEN** the address SHALL stay as written

#### Scenario: A glossary marker

- **WHEN** a channel that configures a glossary has a settled draft holding "The jobless rate
  [glossary jobless rate] rose."
- **THEN** the first candidate SHALL be replaced, and the marker SHALL stay as written

### Requirement: How a candidate is replaced

A candidate SHALL be replaced with its rule's replacement so that only the characters of its span
change:

- **Case.** When every letter of the candidate is a capital, and it has at least two letters,
  every letter of the replacement SHALL be a capital. Otherwise only the first letter of a word of
  the replacement SHALL change its case, and every other letter SHALL stay as configured: when the
  candidate has two or more words and each starts with a capital, each word of the replacement SHALL
  start with one; when only the candidate's first word starts with a capital, which includes a
  candidate of one word, the replacement SHALL start with one; otherwise the replacement SHALL be
  written as configured.
- **Hyphen.** The words of the replacement are its parts between white space, so a hyphen
  configured inside the replacement stays. When the candidate has two or more words and every
  separator in it is a hyphen or a dash, the words of the replacement SHALL be joined with a
  hyphen. Otherwise the replacement SHALL keep its configured spacing.
- **Markdown marks.** A mark run inside the span SHALL move to the edge it belongs to, so that every
  mark keeps its partner. When two consecutive runs inside the span hold the same marks, both SHALL
  be deleted, because together they either split one emphasis in two or emphasise only a part of
  the candidate. Of the runs left, a run that directly follows a letter or a digit and stands
  before another character closes an emphasis and SHALL move to the end of the replacement, and a
  run that follows another character opens one and SHALL move to the start. A run inside a word,
  with a letter or a digit on both sides, SHALL close when the same run stands open before the
  candidate on its line, and SHALL open otherwise. Only runs that can be emphasis count there: not
  a run with white space or the line start on its left and white space on its right, such as a
  list bullet, not an underscore inside a word, and not a run inside a link address or a citation
  marker.

Every character outside the spans of the replaced candidates SHALL stay as it is.

#### Scenario: Case is copied

- **WHEN** the text holds "Jobless rate", "Jobless Rate" and "JOBLESS RATE"
- **THEN** they SHALL become "Unemployment rate", "Unemployment Rate" and "UNEMPLOYMENT RATE"

#### Scenario: A replacement with an acronym

- **WHEN** the replacement is "ILO unemployment rate" and the text holds "Jobless rate" and
  "Jobless Rate"
- **THEN** they SHALL become "ILO unemployment rate" and "ILO Unemployment Rate"

#### Scenario: A hyphenated candidate

- **WHEN** the text holds "jobless-rate data"
- **THEN** it SHALL become "unemployment-rate data"

#### Scenario: A one-word candidate and a replacement of several words

- **WHEN** the phrase "jobless" has the replacement "out of work", and the text holds "jobless
  people" and "JOBLESS FIGURES"
- **THEN** they SHALL become "out of work people" and "OUT OF WORK FIGURES"

#### Scenario: Marks inside a candidate

- **WHEN** the text holds "**jobless** rate" or "jobless **rate**"
- **THEN** each SHALL become "**unemployment rate**"

#### Scenario: Emphasis on a part of a word

- **WHEN** the text holds "job**less** rate", "job**less rate**" or "**job**less rate"
- **THEN** they SHALL become "unemployment rate", "**unemployment rate**" and
  "**unemployment rate**"

#### Scenario: Two emphasized words

- **WHEN** the text holds "*jobless* *rate*" or "jobless-**rate**"
- **THEN** they SHALL become "*unemployment rate*" and "**unemployment-rate**"

#### Scenario: The rest of the text is untouched

- **WHEN** a report of many lines has one candidate that is replaced
- **THEN** the replaced draft SHALL differ from the settled draft only in that candidate's span

### Requirement: The replacement never fails a turn

An error in finding, leaving out or replacing candidates SHALL leave the text as given, and SHALL
log a WARNING with the target and the exception kind. The turn SHALL go on as if the channel forbade
no phrase.

#### Scenario: An error in the replacement

- **WHEN** the replacement of the settled draft raises an exception
- **THEN** the settled draft SHALL go to the citation step unchanged, and the report SHALL be
  delivered

### Requirement: The replacement's log records

Each run on a text with at least one candidate SHALL log one INFO record: during preparation one per
`update_query` call and one per `update_plan` call, counted over all its steps, during research one
per status, and at delivery one for the report. The record SHALL give the target (the report, the
query, the plan or the status), the counts of candidates, of candidates that stayed as written and
of candidates replaced, and the duration. No record SHALL carry a phrase, a replacement or any other
text of the report, the query, the plan or the status (see **logging-policy**).

#### Scenario: A report with replaced candidates

- **WHEN** the replacement replaces two candidates of the settled draft and leaves one inside a
  link address
- **THEN** one INFO record SHALL give the target, three candidates, one that stayed, two replaced
  and the duration, and no text
