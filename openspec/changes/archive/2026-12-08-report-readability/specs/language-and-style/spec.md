## ADDED Requirements

### Requirement: Rule 5 — sources are named in the text only when the reader needs it

The rule is named "Source names in the text". It SHALL have a report-writer part and a blind-review
part. Each citation shows the reader the source, its name and its stated date, so a sentence
usually needs no source name.

- **Report writer:**
  - Avoids naming the source of a value or a statement when its citation is enough. The prompt
    shows a right example without the source name and a wrong one with it.
  - Names a source when the reader needs it. Two examples: two values for the same requested fact
    differ, and the writer names a publication by its kind and its stated date and a dataset by its
    name; the query asks which sources cover a topic.
  - Names a source by the name in the document metadata or the data-source descriptions, never by
    an id, such as a dataset id or a document id.
- **Blind review:** these are violations: a source named by an id, such as a dataset id or a
  document id; two values for the same requested fact that differ, where the reader cannot tell
  which source gives which value. No check reports a source name as unnecessary, so that no review
  asks to remove a name that the reader needs.

#### Scenario: A value with its citation and no source name

- **WHEN** a dataset gives the unemployment rate forecast for 2026
- **THEN** the writer's part SHALL have asked for "The unemployment rate is forecast at 5.1% in
  2026" with its citation, not "The World Economic Outlook dataset forecasts the unemployment rate
  at 5.1% in 2026"

#### Scenario: Two differing values name their sources

- **WHEN** a publication of 1 June 2025 forecasts growth of 2.1% for a year, and the World Economic
  Outlook dataset forecasts 2.4% for the same year
- **THEN** the writer's part SHALL have asked to name each source: "A publication of 1 June 2025
  forecasts growth of 2.1%" and "The World Economic Outlook dataset forecasts 2.4%", each with its
  citation

#### Scenario: A source named by its id is sent back

- **WHEN** a draft writes "IMF:WEO(1.0.0) forecasts growth of 2.4%"
- **THEN** the blind review SHALL report a violation

#### Scenario: The rule reaches only the writer and the blind review

- **WHEN** the prompts of a research turn are rendered
- **THEN** the writer and the blind review SHALL carry the rule "Source names in the text", and the
  grounded review and the research steps SHALL NOT

## MODIFIED Requirements

### Requirement: Rule 4 — datasets are named by their names and cited once

The rule is named "Datasets by name, cited once". It SHALL have a report-writer part and a
blind-review part. The report SHALL refer to a dataset by its name, never by its id. A dataset id
SHALL appear only inside a citation marker, which the app replaces with a pill labelled by the
dataset's name. The report SHALL cite a value from a dataset only by the data query that gave it.

- **Report writer:**
  - Refers to a dataset by its name, such as "World Economic Outlook", not by its id, such as
    `IMF:WEO(1.0.0)`. A dataset id appears only inside a citation marker.
  - Cites a value from a dataset only with the `[data_query <id>]` marker of its query. The pill of
    that marker names the dataset. The writer adds no `[dataset <urn>]` marker to the same
    statement.
  - Uses `[dataset <urn>]` only to cite a general statement about the dataset, or about its series,
    that no data query supports. Examples: when the dataset was last updated, which periods the
    dataset as a whole covers, or what the dataset gives for each part in which its series differs
    from a requested fact.
  - Cites the periods that one series covers with the `[data_query <id>]` marker of the query that
    gave them. When no data query gave them, for example when an availability query showed them,
    the writer cites the dataset.
  - Names the dataset that a statement comes from in plain text, without a marker. The prompt
    shows a right example and a wrong one, in which a `[dataset <urn>]` marker is the subject of
    the sentence.
  - Puts each citation marker after the statement that it supports.
- **Blind review:** a figure that has no citation to a publication or a `[data_query <id>]` marker
  is a violation. A `[dataset <urn>]` marker alone does not cite a figure.

#### Scenario: A dataset value carries only its query marker

- **WHEN** a draft states that inflation in the United States is 2%, cited
  `[data_query dq_0123abcd45] [dataset IMF:WEO(1.0.0)]`
- **THEN** the writer's part SHALL have asked for the `[data_query dq_0123abcd45]` marker alone

#### Scenario: A figure cited only by a dataset marker is sent back

- **WHEN** a draft states a growth rate and cites it only as `[dataset IMF:WEO(1.0.0)]`
- **THEN** the blind review SHALL report it as a violation

#### Scenario: A marker is not the subject of a sentence

- **WHEN** a draft writes "[dataset IMF:WEO(1.0.0)] gives the inflation rate of 190 countries"
- **THEN** the writer's part SHALL have asked for "The World Economic Outlook dataset gives the
  inflation rate of 190 countries [dataset IMF:WEO(1.0.0)]"

#### Scenario: A dataset's last update cites the dataset

- **WHEN** a draft states when the World Economic Outlook dataset was last updated, and no data
  query gave that date
- **THEN** the writer's part SHALL have asked to cite the statement as `[dataset IMF:WEO(1.0.0)]`

#### Scenario: The grounded review carries no part of the rule

- **WHEN** the grounded review's instructions are rendered
- **THEN** they SHALL NOT carry the rule "Datasets by name, cited once"
