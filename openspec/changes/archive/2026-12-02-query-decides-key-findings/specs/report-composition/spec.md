## ADDED Requirements

### Requirement: Both report reviews judge by the writer's rules and write a violation the same way

The blind review and the grounded review SHALL judge a draft only against the writer's rules, with
their terms and exceptions: the writer applies each item as written, so an item that a writer rule
does not back asks for what the writer was never told to do. The blind review, which does not see
the sources, judges these rules as far as the draft shows them. A sentence that settles what a rule
means SHALL be in that policy's terms or its writer part, which the writer and both reviews read,
never in a blind part alone.

Both reviews SHALL receive the same instruction on how to write a violation:

- one item for each violation, which gives the name of the rule that the passage breaks, the passage
  quoted exactly, what is wrong, and the one change that makes the passage meet the rule;
- the smallest change that keeps the values and the answer, and no choice of changes;
- never a request to remove or move content that a rule requires, and never a request for content
  that a rule excludes;
- for an item that asks to add values, the section and the form that the rules require.

The blind review's output field and the grounded review's answer format SHALL NOT repeat that
instruction: the output field says to write each entry as the instructions say, and the answer
format sets only the shape of the numbered list. The revision request makes the writer follow a rule over an item
that conflicts with it (see "A revision applies the listed changes and keeps the rest of the
draft").

#### Scenario: Both reviews carry the same item format

- **WHEN** the blind review's and the grounded review's prompts are rendered
- **THEN** both SHALL carry the same "How to write a violation" instruction

#### Scenario: A review item offers no choice

- **WHEN** a draft gives three values of one data query in sentences
- **THEN** the review item SHALL ask for one change, a table of that data query in the section that
  the values belong to, and SHALL NOT offer to put them in a table or to remove them

## MODIFIED Requirements

### Requirement: Reports follow the configured report structure

The report SHALL be organized into the sections configured for the application instance
(`default_report_structure`, see the **application-config-schema** capability), in the
configured order, each rendered as a Markdown heading carrying the configured section name.

**The references section is the one section the writer does not write.** The application builds it
after the report loop settles and appends it to every report (see **report-citations**, which owns
what it contains), and no configured section is ever that section. So nothing has to be subtracted
from the structure the writer is given, from the structure the review step is given, or from the
list of headings the app's own structure check expects: all three are the configured structure
itself. Everything below about sections applies to the sections the writer writes; a delivered
report still carries the references section, and still
carries it last.

**Heading levels are fixed.** Every configured section SHALL be a `##` heading carrying exactly
its configured name — never `#`, never `###`, and never bold text standing in for a heading. A
report SHALL carry no `##` heading that is not a configured section, and sub-headings within a
section SHALL be `###` or deeper. The report writer SHALL be given this rule, and the app SHALL
check it itself over the finished draft (see the app-checked-rules requirement below). The level
is not decoration: DIAL chat renders the report from its heading structure, and a report whose
sections sit at differing levels reads as several documents. The app's own References section is
written to the same levels — its heading at `##`, its per-server tables at `###`.

The writer SHALL also be told to keep each sub-heading short, a few words. It SHALL be told that a
table's title is not a sub-heading, and that it writes a table's title in the line above the table.
The app checks the heading levels only. It checks neither of these two rules.

A section's configured **description is the single home for that section's rules**. Everything about
what the section contains — its purpose, what to put in it, how to render it, any table columns it
carries — SHALL live in that description and SHALL be passed verbatim to both the report writer and
the review step. No prompt, model, or spec SHALL carry per-section content instructions of its own,
so there is exactly one place to change a section's behavior and exactly one place a reader has to
look. There are two exceptions: the source-selection rules, which name the default Overview section
(see **source-selection**), and the report-format rule "Tables of one source", which says that a
table in Key Findings holds only values for what the query asks for (see "A table in the report
gives the values of one source"). Both exceptions rest on the assumption that a report has the
default Overview, Key Findings and Additional context sections; the app does not check that a
configured structure has them. A references section is the exception that proves it: nothing about
its content is instructions to anyone, so its description carries the text the section itself shows
when the report cited no source (see **application-config-schema**).

Report-wide rules are not section rules and stay out of the descriptions: the word ceiling, the
prohibited meta-annotations, and the inline citation format (which applies to every section's
body, not to one section) are defined by this capability and by **research-execution**. The inline
citation format in particular SHALL remain non-configurable — DIAL chat will render citations
from it, so it is an interface every instance shares, not a per-deployment preference.

The default structure, used by an instance that configures none, SHALL be **Overview → Key
Findings → Additional context**, with Key Findings protected. The References section is not part of
any configured structure: the application appends it to every report after the loop settles
(**report-citations**).

The default sections' own rules live in their descriptions (see **application-config-schema**). In
short: the Overview states the question as research understood it and the kinds of source that
research covered, and it does not give the answer. Key Findings gives the direct answer to what the
query in `<research_question>` asks for, whatever kind of ask it is, and the nearest answer when the
sources give no exact one. Key Findings opens with the answer to the query in one to three
sentences, then gives the values and details behind the answer; when the answer needs no details,
the section holds only the opening. When the query asks about more than one topic, the details of
each topic go under a `###` sub-heading of their own. Key Findings gives no context. What only the
approved plan asks for is not part of the answer: the Key Findings description sends it to
Additional context, never to Key Findings. Additional context gives the content from the sources
that the query does not ask for, but that helps the reader read the answer, and it does not give the
answer. Its description says that what only the approved plan asks for goes there. The added-scope
call names that scope for the writer and both reviews (see **research-execution**). No defined term
of the source-selection rules decides which section an item goes to. When the user asks only for a
forecast, the baseline forecast is the answer and the scenario values are context; when the user
asks only for scenarios, it is the other way round, and a query that asks for both gets both as the
answer. Each default section is a section like any other: the report-wide inline citation rule and
the writer's formatting rules apply to it.

Every configured section the writer writes SHALL be present in the report. A section SHALL NOT be
filled with text the findings do not support in order to make it appear; a section the findings
leave nothing to say about SHALL say that plainly instead of being dropped.

A report that cites no source at all SHALL still carry the References section, saying so, rather
than omitting it: that outcome is a failure of the research to find citable evidence, and hiding it
as a missing section would misrepresent the report as unsourced by choice. The application writes
that statement, from `references_section_empty_text`. No configuration SHALL be able to switch the
section off, and no section of a configured structure SHALL be a references section.

#### Scenario: Default structure applies when nothing is configured

- **WHEN** a research turn runs on an instance that does not configure a report structure
- **THEN** the delivered report SHALL carry the sections Overview, Key Findings and Additional
  context as Markdown headings in that order, written by the report writer, followed by the
  References section the app appends

#### Scenario: Scenario values are context when the user asks for a forecast

- **WHEN** a research turn runs on an instance that does not configure a report structure, the
  findings hold an `IMF:WEO` baseline forecast and scenario values that deviate from it, and the
  user asks for the forecast
- **THEN** the writer's instructions SHALL put the baseline forecast in Key Findings and the
  scenario values in Additional context

#### Scenario: The baseline is context when the user asks for scenarios

- **WHEN** the same turn runs, and the user asks how the scenarios compare
- **THEN** the writer's instructions SHALL put the scenario values in Key Findings and the
  baseline forecast in Additional context

#### Scenario: Scope that the plan adds is context

- **WHEN** a research turn runs on an instance that does not configure a report structure, the user
  asks for the `IMF:WEO` forecast of a country's GDP growth, and the approved plan adds a step on
  the country's unemployment forecast
- **THEN** the writer's instructions SHALL put the GDP growth forecast in Key Findings and the
  unemployment forecast in Additional context

#### Scenario: Key Findings opens with the answer

- **WHEN** a research turn runs on an instance that does not configure a report structure, and the
  user asks about two topics, such as the `IMF:WEO` forecasts of GDP growth and of inflation
- **THEN** the writer's instructions SHALL have Key Findings open with the answer in one to three
  sentences, and give the details of each topic under a `###` sub-heading of its own

#### Scenario: Configured structure replaces the default

- **WHEN** an instance configures a structure of `Summary`, `Evidence`, `Outlook`, with `Evidence`
  marked protected (some section must be, so the structure validates)
- **THEN** the report SHALL carry exactly those three section headings in that order followed by the
  appended References section, no Overview, Key Findings or Additional context heading SHALL
  appear, and each written section's content SHALL follow its configured description

#### Scenario: A section's rules come only from its description

- **WHEN** a deployment changes what belongs in a configured section
- **THEN** editing that section's `description` SHALL be sufficient, and no prompt text outside
  the configured structure SHALL have to change with it

#### Scenario: Neither prompt offers a references section to write

- **WHEN** the report writer's prompt and the review step's prompt are rendered from the configured
  structure
- **THEN** the rendered structure SHALL be exactly that structure, with no section subtracted from
  it, and both prompts SHALL state that the application appends the References section itself — the
  writer's forbidding it to write one, the review step's making one in the draft a violation, from
  which its never asking for one follows

#### Scenario: A report with nothing to cite still carries the section

- **WHEN** research ends without a single citable source
- **THEN** the delivered report SHALL still carry the references section, carrying the configured
  text that states no source was cited, rather than being omitted or filled with invented entries

#### Scenario: A references heading the writer wrote is a violation

- **WHEN** a draft writes `## References` while no configured section carries that name
- **THEN** the app's own structure check SHALL report it as a `##` heading that is not one of the
  configured sections, and a revision SHALL be required while the version budget allows

#### Scenario: A section written at the wrong heading level is a violation

- **WHEN** a draft writes a configured section as `# Conclusion`, or as `## **Conclusion**`
- **THEN** the app's own structure check SHALL report it, naming the heading the section must
  carry, and a revision SHALL be required while the version budget allows

#### Scenario: A section the findings do not support is not padded

- **WHEN** the findings leave a configured section with nothing substantive to say
- **THEN** that section SHALL say so plainly and SHALL NOT be filled with text the findings do
  not support

#### Scenario: The writer is told to keep sub-headings short

- **WHEN** the report writer's system prompt is rendered
- **THEN** its structure rule SHALL tell the writer to keep each sub-heading short, a few words, and
  to write a table's title in the line above the table rather than as a sub-heading

### Requirement: A table in the report gives the values of one source

The report-format rule on tables and on the order of values SHALL be a generic policy of its own,
"Report format", that applies to every section. It is the one place that says when values go in a
table, what a table holds and how it is cited, so the other rules point to it for tables. The
writer's Formatting section SHALL tell it to prefer short paragraphs and bullet lists inside a
section, and SHALL point to "Report format" for figures and tables. The policy SHALL have one rule,
"Tables of one source". Its writer part SHALL say:

- one place is one page of a publication or one dataset; an indicator value is the value of an
  indicator for a geography, a period or a scenario;
- when a section gives three or more indicator values of one place, they go in a table of that
  place; one or two indicator values of one place, and a finding in words, go in a sentence;
- a table holds the values of one place only, because two pages can give values of different dates
  or conditions; a table of a dataset can hold the values of several data queries of that dataset;
- each value stands in the section that its fact belongs to, also in a table; a table in Key
  Findings holds only values for what the query asks for; when the values of one place belong to
  two sections, each section gets its own table or sentence;
- values that a source quotes from another organisation belong to another place;
- the title of a table names its source by the dataset name or the publication title, gives the
  stated date of the source, and cites the page, or each data query, that gives the values of the
  table; the cells carry no citation;
- a value of a table is not repeated outside the table in the same section, except in the opening
  sentences that give the answer to the query; a sentence next to the table can say what the table
  gives, such as the indicator and the period, without its values;
- a table has no row, column or cell for a value that another rule omits;
- the values for one requested fact follow the order of their stated dates, the latest first, and
  the near matches from the nearest, in sentences and in tables;
- a table that combines two or more places is the exception: only the query or the approved plan
  can ask for it, and then a sentence right before or right after the table says which source gives
  which values and cites each source, and the cells carry no citation.

Its blind-review part SHALL make the blind review report: three or more indicator values in one
section, outside a table, that cite the same page or the same data query; a value in a Key Findings
table for something that the query does not ask for; a table with one or two indicator values; a
table title that does not name its source or gives no stated date; a table title that does not cite
the page or the data queries of the table's values; a table title that cites two or more pages; a
table cell with a citation; and a sentence that repeats a value of a table in the same section,
except the opening sentences that give the answer to the query.

The rule SHALL set no grounded-review part: the grounded review judges the draft against its writer
part, because the place that each value comes from shows only in the findings (see
**faithful-relay**). The section descriptions say what content each section holds, and carry no
table rules.

#### Scenario: The writer is told the table rule for every section

- **WHEN** the report writer's system prompt is rendered
- **THEN** it SHALL carry the "Report format" rule, which says that it applies to every section

#### Scenario: Each review receives its part of the table rule

- **WHEN** the blind review's and the grounded review's prompts are rendered
- **THEN** the blind review SHALL receive the blind-review part of "Tables of one source", and the
  grounded review its writer part

#### Scenario: A table in Additional context follows the same rule

- **WHEN** a draft gives context from one `IMF:WEO` data query in a table in Additional context
- **THEN** the writer's instructions SHALL have the table's title name the dataset, give its
  stated date and carry the data query's citation, and SHALL have the cells carry no citation

#### Scenario: One or two values of one place go in a sentence

- **WHEN** a draft gives the 2026 and 2027 GDP growth forecasts of one `IMF:WEO` data query in a
  table of two rows
- **THEN** the blind review SHALL report the table

#### Scenario: A table of a publication holds the values of one page

- **WHEN** a draft gives in one table growth forecasts from page 2 and inflation forecasts from
  page 5 of `Market Outlook 2025`, and the title cites both pages
- **THEN** the blind review SHALL report the title

#### Scenario: A Key Findings table holds only what the query asks for

- **WHEN** the query asks for the `IMF:WEO` forecast of a country's GDP growth, the approved plan adds
  the country's unemployment forecast, and the draft's Key Findings table gives both
- **THEN** the blind review SHALL report the unemployment row, and the writer's instructions SHALL
  give the unemployment forecast in Additional context

#### Scenario: The opening may repeat a value of a table

- **WHEN** Key Findings opens with "GDP is forecast to grow by 3.2% in 2026" and a table below gives
  the same value
- **THEN** the blind review SHALL NOT report the repetition

### Requirement: A review ↔ revise loop enforces the report rules before delivery

A finished draft SHALL be judged by an independent review step before it is delivered. That step's
first call, the **blind review**, SHALL read the draft, the configured report structure, the
protected sections, and the research question and plan — the last two because they are where a
user's formatting instruction lives, and without them the step cannot tell a legitimately-followed
instruction from an override of a protected rule. It SHALL judge the draft against the section
content rules, the protected sections and their rules, the prohibited meta-annotations, well-formed
Markdown, the citation format rules the **research-execution** capability defines, and the
blind-review part of every quality rule: the generic rules of every policy and the channel's client
rules (see **source-selection** and **faithful-relay**). These parts judge only
what the draft shows — how two values for one fact are presented, whether a value states its
described period, whether a near match says how it differs, whether a claim carries a citation —
because the blind review never sees the sources.

The review step SHALL make a second call beside it, the **grounded review**, which sees the
research transcript and judges the draft against the source-selection, faithful-relay and
report-format rules' writer parts, the writer's "No calculation by research or the report" rule,
the grounded-review part of every other quality rule, generic and client, and the writer parts of
the client rules (see **faithful-relay**). Both reviews judge the draft only against the writer's
rules, and write each violation the same way (see "Both report reviews judge by the writer's rules
and write a violation the same way"). The two calls SHALL run concurrently, and
the grounded review's items SHALL be appended to the blind review's violations, so the loop below
treats every item alike.

The section structure, the word ceiling, the absence of hyperlinks and the absence of emojis are not
the review step's to judge — the app checks those itself (see the
requirement above). The citation-format check becomes load-bearing with this change: the app parses
those markers out of the delivered report (see **report-citations**), so a draft that adopted
numbered footnotes would yield no pills at all, and this step is what pushes it back to the defined
form. It SHALL NOT be given the measured word
count or the ceiling: length needs no model — the app measures it and adds the length violation
itself (see the ceiling requirement).

The blind review's structured output SHALL be the violations alone, one entry per violation,
written as both reviews' instruction on how to write a violation says (see "Both report reviews
judge by the writer's rules and write a violation the same way"); the grounded review answers with
a numbered list of the same kind. There SHALL be no separate approval field: an empty list SHALL
mean the draft is approved, so a remark that is not meant to block delivery cannot be expressed —
every returned violation forces a revision.

The blind review SHALL NOT receive the research findings: every criterion it judges is decidable
from the draft, the configuration, and the query and plan. Only the grounded review receives them.

**A failing review SHALL NOT cost the report.** If the blind review fails — an unparseable
structured response, a provider error, exhausted transient-drop retries — the turn SHALL NOT fail
and the failure SHALL be logged as a warning. The same holds for the grounded review: a failed
grounded review adds no item, and the blind review's violations still stand, as the grounded
review's items still stand when the blind review fails. This departs deliberately from
research-review, which is fail-loud because a broken verdict there means research of unknown
completeness; here the report already exists, and discarding a finished multi-minute run over a
formatting check is the worse outcome.

When both calls fail, the app has no verdict, so the two rules compose in one order, which SHALL
be: the measured count still applies. An over-ceiling draft whose review failed SHALL be revised on
the app-rendered length instruction alone; a draft within the ceiling SHALL be delivered as the
answer. A reviewed draft always has a rewrite in budget — the review is gated on the budget below —
so a failed review never has to reason about an exhausted budget.

**A swallowed revision failure ends the loop, overriding the count gate.** It is the third delivery
case beside "within the ceiling" and "budget exhausted": an over-ceiling draft MAY therefore ship
with
version budget still remaining, and that unresolved length SHALL be recorded in the logs exactly as
an exhausted budget is. The count gate above applies while revisions are still being written
successfully, not after one has failed.

**A failed revision SHALL NOT cost the report either.** Once a draft exists, no later failure in the
loop may discard it: if a revision's own model call fails — after its transient-drop retries, or on
a
non-retryable error such as an exceeded context length, which a revision is likelier to hit than the
first draft was because its request is strictly larger — the **previous** draft SHALL be delivered
and the failure logged as a warning. The turn SHALL NOT fail. Before this loop existed the report
was
written once and a failure had nothing to discard; adding revisions must not turn a finished report
into a failed turn.

When the review returns revision instructions, the report SHALL be rewritten against them and
judged again. The loop SHALL be bounded by a configured version budget (`max_report_versions`,
default 3, counting the first draft and every rewrite as one version each): a draft SHALL be
reviewed only while another version may still be written, so the last permitted version is
delivered as the answer without a further review. That final review is deliberately not run
because its verdict would be non-actionable — no rewrite may follow it — so the review would spend
a review's time and cost only to log problems the loop can no longer fix. An imperfect report is
delivered, the turn is never failed and the work is never discarded over a formatting verdict,
and the unreviewed delivery SHALL be announced (see the stage requirement above). A budget of one
SHALL mean the first draft is delivered with no review at all.

The review step SHALL judge the report as written. It SHALL NOT re-open evidence coverage or
request further research — that judgement belongs to research-review — and it SHALL NOT be able to
route control back to research-agent. The blind review's prompt SHALL still list, among what it does
not judge, whether a claim is true and whether the research was thorough, and SHALL NOT list whether
a source was the right one to use: how the draft presents the values of several sources is a
source-selection check it does judge. The grounded review's instructions SHALL list whether
the research was thorough among what it does not judge, and SHALL NOT list whether a claim is true
to its source, which is what it judges.

Once the loop has settled on the draft to deliver, that draft's wording is final: no later step may
rewrite, shorten, reorder, or reformat it. The one permitted exception is the citation step, which
replaces each citation marker it converts into an inline citation annotation with that citation's
marker tag and changes nothing else (see the **report-citations** capability). The review step
judges
the draft with its markers in place, which is the form the citation rules are written against.

#### Scenario: Approved first draft is delivered as judged

- **WHEN** the review step approves the first draft
- **THEN** that draft SHALL be delivered as the answer with no revision written and no rewording,
  its only permitted difference from the judged text being the citation markers the citation step
  replaced with marker tags

#### Scenario: Rejected draft is revised and judged again

- **WHEN** the review step returns revision instructions for the first draft and the version
  budget is 3
- **THEN** a revision SHALL be written against those instructions and SHALL itself be judged by
  the review step before delivery

#### Scenario: A violation always forces a revision, with no way to leave it merely informative

- **WHEN** the review step returns one violation on a draft it would otherwise consider fine to
  ship
- **THEN** the draft SHALL still be treated as not approved and a revision SHALL be written
  against that violation, because the schema has no field to mark a violation non-actionable

#### Scenario: Exhausted budget delivers the latest draft

- **WHEN** every review demanded a rewrite and the last permitted version has been written
- **THEN** the latest draft SHALL be delivered as the answer without a further review, the
  turn SHALL complete successfully, and the unreviewed delivery SHALL be recorded in the logs

#### Scenario: A failed blind review delivers a draft that is within the ceiling

- **WHEN** the blind review raises, or returns output that cannot be parsed into its verdict schema,
  after its transient-drop retries are exhausted, the draft is within the word ceiling, and the
  grounded review reports no item or fails too
- **THEN** the current draft SHALL be delivered as the answer, the turn SHALL complete
  successfully, and the failure SHALL be logged as a warning

#### Scenario: A failed blind review still shortens an over-long draft

- **WHEN** the blind review fails on a draft measuring 3,900 words against a ceiling of 2,750 and
  the version budget is not exhausted
- **THEN** a revision SHALL be written against the app-rendered length instruction, together with
  any item the grounded review reports, and the failure SHALL be logged as a warning

#### Scenario: A failed revision call delivers the previous draft

- **WHEN** a revision's model call fails — its transient-drop retries exhausted, or a non-retryable
  error such as an exceeded context length — after a first draft was already written
- **THEN** the previous draft SHALL be delivered as the answer, the turn SHALL complete
  successfully,
  and the failure SHALL be logged as a warning

#### Scenario: An over-long draft ships when the budget runs out

- **WHEN** the version budget is exhausted and the latest draft still measures above the ceiling
- **THEN** that draft SHALL be delivered as the answer, the turn SHALL complete successfully, and
  the
  unresolved length SHALL be recorded in the logs

#### Scenario: A forced revision carries an instruction even with nothing from the model

- **WHEN** the review step approves an over-long draft, so Python forces the revision
- **THEN** the report node SHALL receive the previous draft, its measured count, the ceiling, and a
  direction to shorten by rewriting, and SHALL NOT be invoked as if writing a first draft

#### Scenario: Version budget of one skips the review

- **WHEN** an instance configures a version budget of one
- **THEN** the first draft SHALL be delivered as the answer and no review SHALL be made

#### Scenario: Review cannot reopen research

- **WHEN** the review step judges a draft whose Key Findings rest on thin evidence
- **THEN** it SHALL confine its instructions to the report text and SHALL NOT cause another
  research iteration

#### Scenario: Review reports two differing values merged into a range

- **WHEN** a draft states "global GDP is forecast to grow by 3.3% to 3.5% in 2026" and cites two
  sources, each of which gives one end of the range
- **THEN** the review step SHALL report a violation asking for each value to be stated on its own,
  with its own citation, and SHALL NOT ask for the reason for the difference unless the query or
  the approved plan asks for it

#### Scenario: A failed blind review leaves the grounded review's items standing

- **WHEN** the blind review fails and the grounded review reports two violations
- **THEN** the draft SHALL be revised against those two violations, and the blind review's failure
  SHALL be logged as a warning

#### Scenario: The grounded review's item forces a revision the blind review would not

- **WHEN** the blind review approves a draft and the grounded review reports that a figure is
  not on the page cited for it
- **THEN** the draft SHALL be revised against that item

### Requirement: A revision applies the listed changes and keeps the rest of the draft

When the review returns items, the revision call SHALL change the draft only where an item asks
for a change, and SHALL keep every other sentence, table row and citation of the draft as it is. The
loop's last draft is delivered without a review, so a passage that a revision changes without an
item asking for it reaches the user unchecked.

The revision call SHALL receive the report writer's system prompt, the research transcript with the
image content it holds and without the status calls, the first draft's report request and, when the
added-scope call named scope, the added-scope note — the same prefix as the first draft's call —
followed by one revision request. The revision request
SHALL carry:

- the instruction to apply each listed change and to change nothing else;
- that an item asking to add a value is applied by adding the value with its citation where the
  item says;
- that an item asking to correct or remove a passage changes only that passage;
- that when an item conflicts with a rule in the writer's instructions, the writer follows the rule;
- the previous draft's measured word count, the count's exemptions and the word ceiling;
- the review items, inside a `<revision_instruction>` tag;
- the previous draft, inside a `<draft>` tag.

The revision call SHALL bind no tools and SHALL return free text: the whole revised report, and
only the report. It does not receive the review's reasoning, only its items.

A length violation is one of the listed changes, and it asks to condense the whole report (see the
ceiling requirement), so a revision for length MAY restate every section.

#### Scenario: A review asks for two small fixes

- **WHEN** a review returns two items, each naming one passage to correct
- **THEN** the revision request SHALL tell the writer to change only those passages and to keep
  every other sentence, table row and citation of the draft as it is

#### Scenario: An item asks to add a value

- **WHEN** a review item asks to add a value that the draft leaves out
- **THEN** the revision request SHALL tell the writer to add that value with its citation, where
  the item says

#### Scenario: The revision still outputs the whole report

- **WHEN** a revision is written
- **THEN** its output SHALL be the whole revised report, not a list of edits, so the loop can review
  it or deliver it as the answer

#### Scenario: A revision for length condenses the report

- **WHEN** the only item is the app's length violation
- **THEN** the revision SHALL condense the report as the length violation asks, which MAY change
  every section, and SHALL still drop no value to fit

### Requirement: A report uses the glossary's terminology

On a channel that configures a glossary (see **data-sources-discovery**), the report SHALL use the
glossary's terminology: where the report refers to a concept that a glossary term names, it SHALL
use that term, spelled as the glossary spells it, rather than a synonym or a paraphrase. A glossary
term that the report has no reason to mention is not required.

**A glossary term may be written in any of the forms the glossary gives it.** A term that lists
several names separated by a slash, such as "Workforce/Labour force", MAY be written as any one of
those names, and the whole slash form SHALL NOT be required. A term that gives a full form with its
abbreviation in parentheses, such as "Harmonised Index of Consumer Prices (HICP)", MAY be written in
either form; where the report uses the abbreviation, its first use SHALL be written as the full form
followed by the abbreviation in parentheses. In mid-sentence, a glossary term's first letter MAY
be written in lower case. A `[glossary <term>]` citation still writes the whole term, as the
glossary spells it. Both calls receive this in the rule's shared wording.

**The glossary is the only source of glossary terms and definitions.** A phrase counts as a
glossary term only when it is a term of the glossary: a `term` in the data-sources string's
`Glossary terms:` list, or a term in the research agent's glossary tool results. A phrase found
anywhere else, such as a dataset description or structure, a document, a data-query result or
the knowledge-base descriptions, is not a glossary term, however much it reads like one. The rule
governs only the concepts the glossary names: a term the glossary does not list, such as "trade
balance" taken from a document or a dataset description, may be used freely, unless it names a
concept that a glossary term names, in which case the glossary term applies. The writer SHALL NOT
present such a phrase as a glossary term or cite it with `[glossary <term>]`, and the reviewer
SHALL NOT ask for it as a glossary term. The same holds for definitions: a definition cited as a
glossary definition comes from the glossary. A source's term names the concept of a glossary term
only when both name exactly the same concept; when this is not certain, the report keeps the
source's term. Both calls receive this in the rule's shared wording.

The rule is named "Glossary terms": the writer's prompt carries it under that heading, and the
blind review's prompt carries it as the check of that name. The rule SHALL be given to two calls,
in the same wording of what it requires:

- **The report writer**, on every turn of such a channel. Its system prompt SHALL carry the rule
  next to the other report-wide rules. The glossary reaches the writer in two ways: the app's fetch
  through its data-sources string, and whatever terms and definitions the research agent obtained
  with its own tool calls through the transcript (see **research-execution**). The writer's rule
  SHALL say that the glossary in the data-sources string may lack terms or definitions, because the
  app's fetch may have failed in part or in whole, and that the terms and definitions in the
  research's tool results count as glossary terms too.
- **The report reviewer**, on a turn whose glossary fetch listed at least one term, or whose
  research agent obtained at least one successful result from a configured glossary tool. Its
  system prompt SHALL carry the check as one of the review model's own checks. The glossary reaches
  the reviewer in two ways: the app's fetch through its data-sources string, and the research
  agent's successful glossary tool results, which the app selects from the transcript by the
  configured tool names (see **research-execution**). A passage that names a glossary concept by
  another word SHALL be reported as a violation, written as every review item is.

**Both calls know the glossary citation form.** The writer's instructions state the form
`[glossary <term>]` and when to use it (see **research-execution**). The reviewer's instructions
state the same form, so the review model treats a glossary marker as a well-formed citation and
reports a malformed one, such as a different keyword or a term written in parentheses, under the
citation-format check. The readable form the delivery produces never reaches the reviewer. Both hear of the form only on a channel that configures a glossary.

This is a check for the review model, not for Python: whether a phrase in the draft refers to the
concept a glossary term names needs a reader, so no app-owned rule decides it.

A term whose definition is `null` SHALL still count for the rule, judged by its name.

On a channel without a glossary, neither call SHALL carry the rule. On a turn whose list-terms call
failed, the writer SHALL carry the rule, and the reviewer SHALL carry the check only when the
research agent obtained a successful glossary tool result, because otherwise the reviewer has no
terms to judge against. Both still receive the data-sources string, which on a
failed list ends in the failure text.

#### Scenario: The writer is told to use the glossary's terms

- **WHEN** the report writer runs on a turn whose glossary listed terms
- **THEN** its system prompt SHALL carry the "Glossary terms" rule, and its data-sources string
  SHALL carry the glossary

#### Scenario: The reviewer reports a synonym

- **WHEN** the glossary lists `Primary Commodity Prices`, and a draft refers to the same concept as
  "raw material price levels"
- **THEN** the review model SHALL report a violation that names the passage and the glossary term

#### Scenario: A term found only outside the glossary is not demanded

- **WHEN** the `Datasets:` part describes `IMF:WEO` as covering the "unemployment rate", no glossary
  term is "unemployment rate", and a draft writes "the share of the labour force without a job"
- **THEN** the review model SHALL NOT report a "Glossary terms" violation for that passage

#### Scenario: A term the glossary does not list may be used

- **WHEN** a document page the research read uses the term "trade balance", and no glossary term
  names that concept
- **THEN** the report writer MAY use "trade balance", and the review model SHALL NOT report its use
  as a violation

#### Scenario: The reviewer accepts a glossary citation and reports a malformed one

- **WHEN** a draft on a glossary channel cites `[glossary World Economic Outlook]` in one place and
  `(World Economic Outlook - glossary term)` in another
- **THEN** the review model SHALL NOT report the first, and SHALL report the second as a citation
  that does not follow the glossary form

#### Scenario: A failed list still gives the writer the rule

- **WHEN** the list-terms call failed three times, and the research agent obtained the terms with
  its own list-terms call
- **THEN** the report writer's prompt SHALL carry the "Glossary terms" rule, saying that the
  data-sources glossary may lack terms and that the terms in the research's tool results count,
  and the report reviewer's prompt SHALL carry the check and the research agent's list-terms
  result

#### Scenario: A failed list and no agent result give the reviewer no check

- **WHEN** the list-terms call failed three times, and the research agent obtained no successful
  result from either glossary tool
- **THEN** the report reviewer's prompt SHALL NOT carry the "Glossary terms" check

#### Scenario: One name of a slash term is enough

- **WHEN** the glossary lists `Workforce/Labour force`, and a draft uses only the name "labour
  force", in mid-sentence
- **THEN** the review model SHALL NOT report a "Glossary terms" violation for it

#### Scenario: A glossary abbreviation is spelled out at its first use

- **WHEN** the glossary lists `Harmonised Index of Consumer Prices (HICP)`, and a draft writes
  "HICP" at its first mention and at every later one
- **THEN** the review model SHALL report a violation for the first mention, which SHALL give the
  full form "Harmonised Index of Consumer Prices (HICP)", and SHALL NOT report the later mentions
