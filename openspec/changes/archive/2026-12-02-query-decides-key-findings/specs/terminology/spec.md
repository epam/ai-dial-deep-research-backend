## MODIFIED Requirements

### Requirement: Rule 2 — terms are accurate and consistent

The report SHALL use each technical term with the meaning its source gives it, SHALL NOT replace a
term with a synonym that changes its meaning, and SHALL use one term for one concept in all
sections. Where two sources use different terms for one concept, the report SHALL use one of them
in all sections. A full form and the abbreviation it introduces SHALL count as one term. A glossary
term SHALL replace a source's term only when both name exactly the same concept; when that is not
sure, the source's term SHALL stay, because a substitution can change the meaning.

- **Report writer:** keeps the source's term; uses no synonym that changes the meaning, such as
  "exports" for "net exports" or "unemployment" for "the unemployment rate"; uses one term for one
  concept in all sections. That a glossary term replaces a source's term only when both name
  exactly the same concept, and that the source's term stays when this is not certain, is said by
  the report-composition rule "Glossary terms", which the writer and the blind review receive on a
  channel that configures a glossary (see **report-composition**).
- **Grounded review:** a term used with another meaning than its source gives it, a synonym that
  changes the source's meaning, and two different terms for one concept are violations; the
  violation names the term and the source's term. One source's term used for a concept that
  another source names differently, a full form with the abbreviation it introduces, and a term
  inside a verbatim name, such as a publication title or a quotation, are not violations. The
  grounded review judges this rule, because only it sees the sources, and a rule is
  judged by one review.

#### Scenario: A synonym changes the meaning

- **WHEN** a source gives a figure for net exports and the draft calls it "exports"
- **THEN** the grounded review SHALL report it, naming both terms

#### Scenario: Two sources name one concept differently

- **WHEN** one source says "jobless rate" and another "unemployment rate" for the same figure, and
  the draft uses "unemployment rate" throughout
- **THEN** the grounded review SHALL NOT report it

#### Scenario: An abbreviation introduced with its full form

- **WHEN** a draft writes "gross domestic product (GDP)" once and "GDP" afterwards
- **THEN** the grounded review SHALL NOT report two terms for one concept

#### Scenario: Two terms for one concept

- **WHEN** a draft calls the same figure "unemployment rate" in one section and "jobless rate" in
  another
- **THEN** the grounded review SHALL report the inconsistency
