## Why

The default Key Findings description put the scenario values there even when the user did not ask
for scenarios, so they could bury the answer. Its table rule put each indicator of one source in a
table of its own, which gives many one-row tables. The table rules sat in the description of Key
Findings, so they did not reach a table in another section, and the descriptions mixed rules on
presentation with rules on content. The trigger "where a table makes them easier to read" left the
choice open, so the same research gave a table in one run and sentences in another, and a table that
combined pages of one publication did not show which page gave which cell. The approved plan may add
helpful scope that the query does not ask for, and nothing kept that scope out of the answer.

## What Changes

- Each default section description states the content that its section holds, in the same way for
  both sections, and uses no defined term to decide a section:
  - Key Findings gives the direct answer to what the query asks for, whatever kind of ask it is,
    such as a value, a trend, a comparison, a cause or a list, and the nearest answer when the
    sources give no exact one. It opens with the answer to the query in one to three sentences,
    then gives the values and details behind the answer; when the answer needs no details, the
    section holds only the opening. When the query asks about more than one topic, the details of
    each topic go under a `###` sub-heading of their own. It gives no context.
  - Additional context gives the content from the sources that the query does not ask for, but
    that helps the reader read the answer. Scope that the approved plan adds beyond the query is
    such content. It does not give the answer.
  - Each description gives one example: when the user asks for a forecast, the baseline forecast
    is the answer, and when the user asks only for a forecast, the scenario values are context.
    When the user asks for scenarios, the scenario values are the answer, and when the user asks
    only for scenarios, the baseline forecast is context. So a query that asks for both gets both
    as the answer.
- The table rules and the order of values by stated date move out of the description of Key
  Findings into a generic policy of their own, "Report format", which applies to every section and
  has two rules:
  - "Tables of one source": in each section, three or more indicator values from one place go in a
    table, and one or two outside a table; an indicator value is the value of an indicator for a
    geography, a period or a scenario; one place is one page of a publication, or one dataset, whose
    table can cite several of its data queries; figures that a source quotes from another
    organisation belong to another place; a figure of a table is not repeated outside it in the same
    section; a table has no row, column or cell for a value that another rule omits; the values for
    one requested fact follow the order of their stated dates. The grounded review checks it against the findings,
    and does not ask for a table where the draft gives values in sentences.
  - "Table titles and citations": the title of a table names its source and stated date and cites
    its page or each data query; the cells carry no citation. The blind review checks it on the
    draft, together with a title that cites two or more pages, a table of one or two figures, and a
    figure of a table repeated in the same section.
  The writer's Formatting section keeps only the preference for short paragraphs and bullet lists,
  and points to "Report format".
- The source-selection term "Requested fact" stays the unit for choosing between sources that state
  the same figure or finding, and no longer decides a section: the blind review accepts a near
  match "that the draft gives as context, not as the answer", instead of naming Additional context.
- The writer's part of the source-selection rule "Every requested fact, each on its own" drops its
  example phrase. The phrase named what to find, not where or how to search, and its words "or
  context" made the values found as context an answer to the plan item.

## Capabilities

### New Capabilities

### Modified Capabilities

- `source-selection`: the blind review's sentence on a near match next to an exact match, in the
  requirement that carries the rule "Nearest matches when no exact match exists".
- `report-composition`: the summary of the default sections in "Reports follow the configured
  report structure", and "A table in the report gives the values of one source", which moves the
  table rules from the section descriptions to the policy "Report format" and its review checks.

## Impact

- `src/dial_deep_research/app_properties.py`: `DEFAULT_REPORT_STRUCTURE`, the descriptions of Key
  Findings and Additional context; `docs/generated-app-schema.json` follows.
- `src/dial_deep_research/app/research/report_format.py` (new): the rules of the policy "Report
  format". `src/dial_deep_research/app/research/prompts.py`: the policy object, its place in the
  generic policies, and the "Formatting" section of the writer's system prompt.
- `src/dial_deep_research/app/research/source_selection.py`: the writer's part of one rule, and one
  sentence of the blind review of another.
- Both reviews receive the policy "Report format": the blind review its check of table titles and
  citations, and the grounded review its check of one source per table and of the order by stated
  date.
- A deployment that configures its own report structure keeps its own section descriptions, and
  the table rules now apply to it too. Client rules that quote the default descriptions must quote
  the new wording.
