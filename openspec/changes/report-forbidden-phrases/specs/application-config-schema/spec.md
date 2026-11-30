# Spec Delta

## ADDED Requirements

### Requirement: A channel may list its forbidden phrases

`ApplicationProperties` SHALL carry an optional `forbidden_phrases` field: a list, empty by
default. Each entry SHALL have a `phrase` (a string with at least one word) and an optional
`allowed_names` list of strings, empty by default, and SHALL reject unknown fields. The committed
`applications-template.json` SHALL NOT set the field (see **local-stack**). **report-composition**
specifies what the app does with the list.

#### Scenario: A channel without forbidden phrases validates

- **WHEN** the properties set no `forbidden_phrases`
- **THEN** validation SHALL succeed and `forbidden_phrases` SHALL be an empty list

#### Scenario: A phrase without a word is rejected

- **WHEN** an entry's `phrase` is empty, or holds only spaces or hyphens
- **THEN** validation SHALL raise a pydantic `ValidationError` identifying the field

#### Scenario: An unknown field of an entry is rejected

- **WHEN** an entry carries a field `replacement`
- **THEN** validation SHALL raise a pydantic `ValidationError` naming the unknown field

### Requirement: Forbidden-phrase entries are consistent

Validation SHALL reject an allowed name that does not contain its entry's phrase, since such a
name exempts nothing, and SHALL reject two entries with the same phrase, since they could give it
different allowed names. Both comparisons SHALL ignore case and treat spaces and hyphens between
words alike. Each error SHALL name the offending name or phrase.

#### Scenario: An allowed name without the phrase is rejected

- **WHEN** an entry forbids "jobless rate" and allows the name "Wage index"
- **THEN** validation SHALL raise a pydantic `ValidationError` naming "Wage index"

#### Scenario: A duplicate phrase is rejected

- **WHEN** two entries forbid "jobless rate" and "Jobless-rate"
- **THEN** validation SHALL raise a pydantic `ValidationError` naming the duplicated phrase
