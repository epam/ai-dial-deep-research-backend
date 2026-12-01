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

A section's configured **description is the single home for that section's rules**. Everything
about what the section contains — its purpose, what to put in it, how to render it, any table
columns it carries — SHALL live in that description and SHALL be passed verbatim to both the
report writer and the review step. No prompt, model, or spec SHALL carry per-section content
instructions of its own, so there is exactly one place to change a section's behavior and exactly
one place a reader has to look. The one exception is the source-selection rules, which name the
default Overview section (see **source-selection**). A references section is the exception that proves it: nothing about
its content is instructions to anyone, so its description carries the text the section itself
shows when the report cited no source (see **application-config-schema**).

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
research covered, and it does not give the answer. Key Findings gives the direct answer to what
the query asks for, whatever kind of ask it is, and the nearest answer when the sources give no
exact one. Key Findings opens with the answer to the query in one to three sentences, then gives
the values and details behind the answer; when the answer needs no details, the section holds only
the opening. When the query asks about more than one topic, the details of each topic go under a
`###` sub-heading of their own. Key Findings gives no context.
Additional context gives the content from the sources that the query does not ask for, but that
helps the reader read the answer, and it does not give the answer. Scope that the approved plan
adds beyond the query is such content. No defined term of the source-selection rules decides
which section an item goes to. When the user asks only for a forecast, the baseline forecast is the
answer and the scenario values are context; when the user asks only for scenarios, it is the other
way round, and a query that asks for both gets both as the answer. Each default
section is a section like any other: the report-wide inline citation rule and the writer's
formatting rules apply to it.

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

The report-format rules on tables and on the order of values SHALL be a generic policy of their
own, "Report format", that applies to every section. The writer's Formatting section SHALL tell it
to prefer short paragraphs and bullet lists inside a section, and SHALL point to "Report format"
for figures and tables. The policy SHALL have two rules:

- "Tables of one source". Its writer part SHALL say: one place is one page of a publication or one
  dataset; an indicator value is the value of an indicator for a geography, a period or a scenario;
  in each section, three or more indicator values from one place go in a table, and one or two
  indicator values from one place and a finding in words go outside a table; a table of a
  publication holds the figures of one page, because two pages can give figures of different dates
  or conditions; a table of a dataset holds the figures of that dataset and can hold the figures of
  several of its data queries, because they share one source and one stated date; figures that a
  source quotes from another organisation belong to another place; a figure of a table is not
  repeated outside the table in the same section, and a sentence next to the table can say what the
  table gives, such as the indicator and the period, without its figures; a table has no row,
  column or cell for a value that another rule omits; the values for one requested fact follow the
  order of their stated dates, the latest first, and the near matches from the nearest, in sentences
  and in tables; a table that combines sources, which only the query or the approved plan can ask
  for, is governed by the source-selection rule "Every current value, with its own source". Its
  grounded-review part SHALL make the grounded review report a table with figures from two or more
  places, unless the query or the approved plan asks for a table that combines sources; a row,
  column or cell for a value that another rule omits; and values out of the order of their stated
  dates. It SHALL tell the grounded review not to ask for a table where the draft gives values in
  sentences.
- "Table titles and citations". Its writer part SHALL say: the title of a table names its source by
  the dataset name or the publication title and gives its stated date; the title cites the page, or
  each data query, that gives the figures of the table, and the cells carry no citation. Its
  blind-review part SHALL make the blind review report, for a table of one source, a title without
  its source or stated date, a title without the citations of its figures, a title that cites two
  or more pages, a cell with a citation, a table with one or two figures, and a sentence of the
  same section that repeats a figure of the table.

The section descriptions say what content each section holds, and carry no table rules. How a
table cell is exempt from an inline citation is a citation rule (see **research-execution**).

#### Scenario: The writer is told the table rules for every section

- **WHEN** the report writer's system prompt is rendered
- **THEN** it SHALL carry the "Report format" rules, which say that they apply to every section

#### Scenario: Each review receives its part of the table rules

- **WHEN** the blind review's and the grounded review's prompts are rendered
- **THEN** the blind review SHALL receive the check of "Table titles and citations", and the
  grounded review the check of "Tables of one source"

#### Scenario: A table in Additional context follows the same rules

- **WHEN** a draft gives context from one `IMF:WEO` data query in a table in Additional context
- **THEN** the writer's instructions SHALL have the table's title name the dataset, give its
  stated date and carry the data query's citation, and SHALL have the cells carry no citation

#### Scenario: One or two figures of one place go in a sentence

- **WHEN** a draft gives the 2026 and 2027 GDP growth forecasts of one `IMF:WEO` data query in a
  table of two rows
- **THEN** the blind review SHALL report the table, and ask to give the two figures in a sentence

#### Scenario: A table of a publication holds the figures of one page

- **WHEN** a draft gives in one table growth forecasts from page 2 and inflation forecasts from
  page 5 of `Market Outlook 2025`, and the title cites both pages
- **THEN** the blind review SHALL report the title, and ask for one table or sentence for each page
