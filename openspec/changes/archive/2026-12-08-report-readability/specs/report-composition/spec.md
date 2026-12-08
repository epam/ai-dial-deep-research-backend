## ADDED Requirements

### Requirement: The report says each statement once

The policy "Report format" SHALL have a second rule, "Each statement said once". Its writer part
SHALL tell the writer to avoid saying the same thing twice in the whole report, and SHALL say that
a table that gives the values behind a sentence is not a repeat. Its blind-review part SHALL make a
statement that the report already makes, said again in words, a violation, with the same exception
for a table. The rule SHALL set no grounded-review part: the grounded review judges the draft
against the writer part, as for every rule of the policy.

The rule is broad on purpose: it states the goal, not a list of the forms a repeat takes, so that it
covers repeats that nobody foresaw, such as a Key Findings opening that repeats its sub-sections or
an Additional context sentence that restates the answer.

#### Scenario: A sentence that restates the answer is reported

- **WHEN** a draft's Key Findings says "GDP is forecast to grow by 3.2% in 2026", and its Additional
  context says again that growth of 3.2% is forecast for 2026
- **THEN** the blind review SHALL report the second statement as a repeat

#### Scenario: A table behind a sentence is not a repeat

- **WHEN** a draft says "GDP growth is forecast to slow in each of the three countries", and a table
  below it gives the `IMF:WEO` growth forecasts of the three countries
- **THEN** the blind review SHALL NOT report the table as a repeat

#### Scenario: Each review receives its part of the rule

- **WHEN** the blind review's and the grounded review's prompts are rendered
- **THEN** the blind review SHALL receive the blind-review part of "Each statement said once", and
  the grounded review its writer part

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
sources give no exact one. When the query asks about two or more topics,
Key Findings gives each topic a `###` sub-section, the first topic too, and starts each sub-section
with its answer. A topic is a separate question of the query, such as the level of unemployment and
the causes of its change. Before the sub-sections, Key Findings can give a short answer to the whole
query that no single sub-section gives, only when it helps the reader, and it answers no single
topic there. When the query asks about one topic, Key Findings starts with the most direct answer,
then gives the values and details behind it; when the answer needs no details, it gives only the
answer. Key Findings gives no context. What only the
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
leave nothing to say about SHALL hold a sentence that tells the reader so, such as "This report has
no additional context for this answer.", instead of being dropped. The writer's structure
instruction states this for every section, so no section description repeats it.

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

#### Scenario: Each topic of Key Findings leads with its answer

- **WHEN** a research turn runs on an instance that does not configure a report structure, and the
  user asks about two topics, such as the `IMF:WEO` forecasts of GDP growth and of inflation
- **THEN** the writer's instructions SHALL have Key Findings give each topic a `###` sub-section,
  the first topic too, and start each sub-section with its answer

#### Scenario: One topic starts with its answer

- **WHEN** a research turn runs on an instance that does not configure a report structure, and the
  user asks only for the `IMF:WEO` forecast of a country's GDP growth
- **THEN** the writer's instructions SHALL have Key Findings start with the most direct answer, and
  then give the values and details behind it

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
- **THEN** that section SHALL hold a sentence that tells the reader so, such as "This report has
  no additional context for this answer.", and SHALL NOT be filled with text the findings do not
  support

#### Scenario: The writer is told to keep sub-headings short

- **WHEN** the report writer's system prompt is rendered
- **THEN** its structure rule SHALL tell the writer to keep each sub-heading short, a few words, and
  to write a table's title in the line above the table rather than as a sub-heading

### Requirement: A table in the report gives the values of one source

The report-format rule on tables and on the order of values SHALL be a generic policy of its own,
"Report format", that applies to every section. It is the one place that says when values go in a
table, what a table holds and how it is cited, so the other rules point to it for tables. The
writer's Formatting section SHALL tell it to prefer short paragraphs and bullet lists inside a
section, and SHALL point to "Report format" for figures and tables. The policy SHALL have two rules,
"Tables of one source" and "Each statement said once". The policy's headings SHALL say that these
rules say how the report presents its content. The writer part of "Tables of one source" SHALL say:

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
- each table has a short title that says what the table shows, such as the indicator, the
  geography and the period, and that ends with the citation of the page, or of each data query,
  that gives the values of the table; the title stands in the line right above the table;
- the title keeps to what the table shows; when the reader needs more, such as how the table bears
  on the answer, a sentence before the title says it;
- the title names no publication or dataset, and gives the stated date only when the answer needs
  it, such as when the query asks how a value was revised;
- the cells carry no citation;
- a table has no row, column or cell for a value that another rule omits;
- the values for one requested fact follow the order of their stated dates, the latest first, and
  the near matches from the nearest, in sentences and in tables;
- a table that combines two or more places is the exception: only the query or the approved plan
  can ask for it, and then each source is cited in the header of the column or the row that holds
  its values, and a cell is cited only when its column and its row hold values of different
  sources.

Its blind-review part SHALL make the blind review report: three or more indicator values in one
section, outside a table, that cite the same page or the same data query; a value in a Key Findings
table for something that the query does not ask for; a table with one or two indicator values; a
table title that does not say what the table shows; a table title that names the publication or
the dataset; a table title that does not cite the page or the data queries of the table's values; a
table title that cites two or more pages; and a table cell with a citation. It SHALL also say that a table that combines values of two or
more pages or datasets has its citations in the headers of its columns or rows, so that for such a
table a title without a citation is not a violation, and neither is a cell whose column and row
hold values of different pages or datasets and that cites them.

Repetition of a statement, in a table or in words, is the concern of the rule "Each statement said
once" (see "The report says each statement once").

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
- **THEN** the writer's instructions SHALL have the table's title say what the table shows and
  carry the data query's citation, and SHALL have the cells carry no citation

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

#### Scenario: A table title says what the table shows

- **WHEN** a draft gives a table of `IMF:WEO` GDP growth forecasts for three countries and
  2026-2028, titled "World Economic Outlook, last updated 15 April 2026"
- **THEN** the blind review SHALL report the title, and the writer's part SHALL have asked for a
  title such as "GDP growth forecasts, 2026-2028" followed by the data query's citation

#### Scenario: A combined table cites its sources in its headers

- **WHEN** the query asks for a table that compares `IMF:WEO` forecasts with the forecasts of page 4
  of `Market Outlook 2025`, one column for each source
- **THEN** the writer's part SHALL have asked for the citation of each source in its column header,
  and the blind review SHALL NOT report the header citations or the title
