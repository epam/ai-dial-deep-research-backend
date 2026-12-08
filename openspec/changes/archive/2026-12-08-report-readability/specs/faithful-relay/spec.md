## MODIFIED Requirements

### Requirement: Rule 5 — forecasts are named as such

The rule is named "Forecasts named as such". A forecast SHALL be named as a forecast and SHALL NOT
be written as what happened.

- **Report writer:**
  - Names a forecast as a forecast. When its source labels it, the writer uses the source's own
    word, such as "is forecast" or "is projected".
  - When a source labels a value as observed or as a forecast, the writer uses that label. A label
    is an explicit word, such as "actual", "historical", "forecast" or "projection", or an
    observation status of a dataset value that says that the value is observed or a forecast. The
    tense of a sentence is not a label, and the word "estimate" is not a label either.
  - For a value that its source does not label, the date test decides. The value is a forecast
    when its period ends on or after the stated date of its source. When neither the findings nor
    the data sources give a stated date for the source, today's date takes its place. A dataset's
    stated date is its last update, as the source-selection terms define it. The date test decides
    how the writer names a value; the writer does not write the test or its dates in the report.
  - Writes a forecast so that it reads as a forecast, such as "the forecast for 2030", "is
    expected to grow by 3% in 2030" or "the publication expected growth of 3% in 2025". It never
    writes a forecast as what happened, such as "grew by 3% in 2030".
  - Names the type of a forecast, such as "baseline" or "scenario", only when a source names it.
  - Names the values of a table as forecasts in its title, the sentence that introduces it, a
    column label or a note. Each cell then needs no label of its own.

The rule SHALL have no blind-review part. The grounded review judges it against the writer part,
because the label and the stated date of a value show only in the findings.

#### Scenario: A past-tense value for an unfinished period is a forecast

- **WHEN** a publication dated 20 November 2025 says that exports "reached USD 250 billion in
  2025", and a draft says "exports reached USD 250 billion in 2025", citing it
- **THEN** the grounded review SHALL report the sentence as a forecast written as what happened

#### Scenario: A dataset value after its last update is a forecast

- **WHEN** a dataset was last updated on 2026-06-15, its values carry no observation status, and a
  draft says "real GDP grew 3.1% in 2026", citing it
- **THEN** the grounded review SHALL report it, and the writer's part SHALL have asked for wording
  that reads as a forecast, such as "the forecast for 2026"

#### Scenario: An observation status labels a value as observed

- **WHEN** a dataset was last updated on 2026-06-15, and its value for 2026 carries an observation
  status that says that the value is observed
- **THEN** the writer SHALL state the value as observed, and the grounded review SHALL NOT report it

#### Scenario: The date test is not written in the report

- **WHEN** a dataset was last updated on 2026-06-15 and gives an unlabelled value for 2026
- **THEN** the writer SHALL name the value as a forecast, and SHALL NOT write that the period ends
  after the dataset's last update

#### Scenario: The word "estimate" is not a label

- **WHEN** a publication dated 2025-03-10 calls its value for 2025 a "preliminary estimate"
- **THEN** the date test SHALL decide, and the writer SHALL name the value as a forecast

#### Scenario: A forecast table needs no label per cell

- **WHEN** a draft introduces a table as "the publication's forecasts" and its columns are years up
  to 2027
- **THEN** the grounded review SHALL NOT report its cells as values stated as observed

#### Scenario: No baseline that the source does not name

- **WHEN** a publication gives one forecast and does not call it a baseline
- **THEN** the writer SHALL NOT call it "the baseline forecast"

#### Scenario: The blind review carries no part of the rule

- **WHEN** the blind review's system prompt is rendered
- **THEN** it SHALL NOT carry the rule "Forecasts named as such"
