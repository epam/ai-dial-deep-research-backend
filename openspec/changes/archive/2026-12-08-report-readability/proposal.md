## Why

Reports are harder to read than they need to be:

- They name their sources and give stated dates in the running text, although each citation pill
  already shows the source and its stated date.
- Table titles start with the source and its date instead of saying what the table shows.
- A near-match statement can list every geography that a dataset gives.
- An empty section can say that "the findings hold no such context", which speaks about the
  research process instead of to the reader.
- Key Findings can open with a summary that the sub-sections below repeat, and a multi-topic answer
  can give its first topic only in that summary.
- The same statement can appear twice in one report.
- An answer about a change or a trend can give only the end value, because research queried only
  the period that the plan names, so the reader cannot see the change.

## What Changes

- Source selection, "Stated date and described period": a value usually needs no stated date in
  the text. The writer avoids it, with an example, and gives it only when the answer needs it, such
  as a revision, or two values for the same requested fact that differ. A date that the writer gives
  comes only from the document metadata or the data-source descriptions. A finding in words with no
  period of its own, from a source older than the period that the query asks about, carries the
  year of its source.
- A new Language and style rule, "Source names in the text": the citation shows the source, so a
  sentence usually needs no source name. The writer names a source when the reader needs it, for
  example when two values for the same requested fact differ, by the publication's kind and stated
  date or by the dataset's name, and never by an id. The blind review reports a source named by an
  id, and two differing values whose sources the reader cannot tell apart.
- The naming text leaves Source selection, "Every current value, with its own source", and
  Language and style, "Datasets by name, cited once". The examples of "Datasets by name, cited
  once" and Faithful relay, "Forecasts named as such", no longer name a source on a value.
- Faithful relay, "Forecasts named as such": the date test decides how a value is named, and the
  writer does not write the test or its dates in the report.
- Report format, "Tables of one source": a table title says what the table shows, such as the
  indicator, the geography and the period, stands right above the table, and ends with its
  citations. It names no publication or dataset, and gives a stated date only when the answer needs
  it. A table that combines places cites each source in the header of its column or row, and a cell
  only when its column and its row hold values of different sources; the blind review accepts such
  a table. The rule no longer carries its own exception for repeating a table value in the opening.
- A new Report format rule, "Each statement said once": in the whole report, the writer avoids
  saying the same thing twice, and the blind review reports a statement said again in words. A table
  that gives the values behind a sentence is not a repeat.
- The default Key Findings description: when the query asks about two or more topics, each topic
  gets a `###` sub-section, the first one too, which starts with its answer. A short answer to the
  whole query can come before the sub-sections only when it helps the reader, and it answers no
  single topic. A one-topic answer starts with the most direct answer.
- Source selection, "Nearest matches when no exact match exists": a statement of what a dataset
  gives names only the parts nearest to the requested fact, such as the member countries of a
  requested region, not every part.
- Source selection, a change or a trend: at least two values are requested facts, the first at the
  start of the change (the terms "Requested fact" and "Asks how a value was revised"). The research
  agent queries a matching series for the period at the start too ("Searching the datasets", "Other
  periods and earlier values only when asked"). The research review keeps the gap open until the
  series itself is queried for that period; a value from another source does not close it.
- The report structure instruction: a section that the findings leave with nothing to say holds a
  sentence that tells the reader so, such as "This report has no additional context for this
  answer." The Additional context description loses its own sentence on this case.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `source-selection`: the terms "Requested fact" and "Asks how a value was revised"; rules 2 "Every
  current value, with its own source", 4 "Searching the datasets", 5 "Other periods and earlier
  values only when asked", 8 "Stated date and described period" and 9 "Nearest matches when no
  exact match exists" change as listed above.
- `language-and-style`: a new rule 5 "Source names in the text"; rule 4 "Datasets by name, cited
  once" loses its naming bullet and changes its example.
- `report-composition`: the default Key Findings description and the empty-section sentence; the
  requirement on tables changes the title, the blind checks and the combined table; a new
  requirement for the rule "Each statement said once".
- `faithful-relay`: rule 5 "Forecasts named as such" changes its example of the source's own word,
  and the date test stays out of the report.

## Impact

- Prompt text only: `src/dial_deep_research/app/research/source_selection.py`, `language_style.py`,
  `report_format.py`, `faithful_relay.py`, `report_rules.py`, `prompts.py` (the Report format
  headings), and the default Key Findings and Additional context descriptions in
  `src/dial_deep_research/app_properties.py`, with `docs/generated-app-schema.json`. Tests that pin
  the changed text change with it.
- Every research turn: the research agent and the research review get the start-value text; the
  writer, the blind review and the grounded review get the changed report rules.
- An instance that configures its own report structure keeps its own section descriptions.
- No settings, schema field, API or dependency change.
