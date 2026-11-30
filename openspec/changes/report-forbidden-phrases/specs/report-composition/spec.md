# Spec Delta

## ADDED Requirements

### Requirement: The app reports every forbidden phrase in a draft

On a channel that configures forbidden phrases (see **application-config-schema**), the app SHALL
check every reviewed draft for each phrase itself, in Python, with the other rules it checks, and
SHALL add one violation per phrase found. The check runs beside whatever a client rule asks the
reviews to judge. A channel that configures no phrase SHALL get no such rule: nothing is checked
and the writer is told nothing.

#### Scenario: A phrase in prose is caught by the app

- **WHEN** a channel forbids "jobless rate" and a draft says "The jobless rate rose to 4.2%"
- **THEN** the app SHALL add a violation, whatever the reviews returned

#### Scenario: A draft without the phrase passes

- **WHEN** a draft uses none of the channel's forbidden phrases
- **THEN** the check SHALL add no violation

#### Scenario: A channel without forbidden phrases

- **WHEN** a channel configures no forbidden phrase
- **THEN** the writer's prompt SHALL carry no section on forbidden phrases, and no draft SHALL get
  a violation for a phrase

### Requirement: How a forbidden phrase is matched

A phrase SHALL be found as whole words, in any case, and with spaces, line breaks or hyphens
between its words. A longer word that starts with the phrase's last word SHALL NOT match.

#### Scenario: Case, a hyphen and a line break

- **WHEN** a channel forbids "jobless rate" and a draft writes "Jobless Rate" in a heading,
  "jobless-rate figures" in prose, and "jobless" at the end of one line with "rate" on the next
- **THEN** the app SHALL report all three uses

#### Scenario: A longer word

- **WHEN** a channel forbids "jobless rate" and a draft writes "jobless rates"
- **THEN** the app SHALL NOT report it

### Requirement: Allowed names and quotations keep a forbidden phrase

A use of the phrase SHALL NOT be reported when it stands inside one of the phrase's allowed names,
matched the way the phrase is, or inside a quotation in double quotation marks, straight or curly,
on one line. The phrase alone in quotation marks quotes no source, so it SHALL be reported.

#### Scenario: An allowed name

- **WHEN** a channel forbids "jobless rate" and allows the name "Jobless rate index", and a draft
  says "The jobless rate follows the Jobless rate index"
- **THEN** the app SHALL report the first use and SHALL NOT report the name

#### Scenario: A quotation from a source

- **WHEN** a draft says: The bulletin says: "the jobless rate is likely to fall"
- **THEN** the app SHALL NOT report it

#### Scenario: The phrase alone in quotation marks

- **WHEN** a draft says: The so-called "jobless rate" rose
- **THEN** the app SHALL report it

### Requirement: The forbidden-phrase violation and the writer's instruction

The violation SHALL name the phrase, say how many times it is used, quote each line it stands in
once, ask for those lines to be reworded with nothing else in them changed, and say what keeps the
phrase: a quotation in double quotation marks, and the allowed names when there are any. The
writer SHALL be told the phrases, their allowed names and the quotation exception with the other
app-checked rules.

#### Scenario: Several uses of one phrase

- **WHEN** a draft uses a forbidden phrase twice in one line and once in another
- **THEN** the app SHALL add one violation that says three times and quotes each of the two lines
  once

#### Scenario: The writer is told the list

- **WHEN** a channel forbids "jobless rate" and allows the name "Jobless rate index"
- **THEN** the report writer's prompt SHALL name the phrase, the allowed name and the quotation
  exception
