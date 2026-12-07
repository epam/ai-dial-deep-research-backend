# Spec Delta

## MODIFIED Requirements

### Requirement: Rule 10 — missing evidence is stated only for what the user asked for

The rule SHALL be named "When to say that evidence is missing", and its parts SHALL tell each step
the following.

- **Research agent:** makes a reasonable attempt to find each item of evidence that a rule asks
  for, qualifying context and dates included. When the attempt finds nothing, it continues without
  that item.
- **Research review:** a gap for an item of evidence stays open until the findings show a
  reasonable attempt to find that item. After that attempt the item is missing, and a missing item
  is not a gap.
- **Report writer:**
  - says that evidence is missing when no retrieved source gives an item that the user asked for
    in the query or in the approved plan, and names that item;
  - when the query or the approved plan asks for a figure that needs the missing item, such as a
    change over time, says that the report cannot give that figure;
  - does not say that other evidence is missing, and does not say that a stated date is missing;
  - when the datasets give a value for a requested fact and the publications give none, says that
    the publications give no value for it, but only when the findings show two or more searches in
    the publications that found no value;
  - never names the datasets as sources that do not give a requested fact, a figure or a finding
    in words. A statement about all the sources together is allowed. A statement of what a dataset
    gives for each part that differs from a requested fact, with the dataset cited, is the
    exception, and rule 9 decides when to give it;
  - when one source gives a requested fact, does not say that another source of the same kind does
    not give it.
- **Report review:** when the draft says that the sources do not give an item, that statement
  satisfies every check that asks for the item. A statement that names the datasets as sources that
  do not give a requested fact is a violation, and a statement about all the sources together is
  not. A statement of what a dataset gives for each part that differs, with the dataset cited, is
  the exception.

After research stopped at a limit, the report writer says that the report does not cover an item
where this rule tells it to say that the sources do not give the item, and report review accepts
that statement in its place. After such a stop, a statement that no source gives an item is a
violation (see **research-wind-down**).

#### Scenario: Missing qualifying context stops being a gap

- **WHEN** the findings show two differently worded searches for the assumptions of a forecast,
  neither of which found them
- **THEN** research review SHALL NOT plan a further search for them

#### Scenario: The publications give no value

- **WHEN** a data query of IMF:WEO gives the 2025 value of a requested fact, and the findings show
  two searches in the publications that found no value for it
- **THEN** the report SHALL say that the publications give no value for 2025

#### Scenario: A draft names the datasets as lacking a value

- **WHEN** a draft says "the datasets do not give the 2025 value", and research did not stop at a
  limit
- **THEN** report review SHALL report a violation, and SHALL NOT report one for "No source gives
  the 2025 value"

#### Scenario: A statement that an item is missing satisfies the check

- **WHEN** a draft says that the sources do not state which definition a value uses
- **THEN** report review SHALL NOT report the missing definition as a violation

### Requirement: Rule 9 — only the nearest matches are given when no exact match exists

The rule SHALL be named "Nearest matches when no exact match exists", and its parts SHALL tell each
step the following.

- **Research agent:** when it finds no exact match for a requested fact, it searches the same
  sources for the nearest matches. For each part that can differ, the nearest match is:
  - for a period, the nearest periods before and after it;
  - for a geography, the smallest region or group of countries that contains it, then a wider
    region, then the world, stopping at the first geography that gives a value;
  - for a group of countries that no source aggregates, a few key member countries;
  - for a scope, the smallest scope that contains it;
  - for a frequency that the query or the approved plan names, the other frequencies that the
    sources give;
  - for a scenario, or for a definition or basis, the other values that the sources give.

  It searches the nearest periods in the same geography before it searches a wider geography, and
  it searches for no other near matches. For a near-match series of a dataset, the list does not
  apply: the agent checks with availability queries what the dataset gives for each part that
  differs, and never queries the data of a near-match series.
- **Research review:** a requested fact without an exact match is a gap until research has searched
  its nearest periods in the same geography and the next wider geography. Research review asks only
  for the nearest matches, which are few, so this search has an end. For the datasets, availability queries that show what a
  dataset gives for each part that differs close this gap. Research review never asks for a data
  query of a near-match series.
- **Report writer:**
  - when the findings hold no exact match for a requested fact, says that the sources give no exact
    match, and then gives only its nearest matches: the nearest periods, the smallest geography
    that gives a value, a few key members of a group that no source aggregates, the smallest scope
    that contains the requested scope, the values for other frequencies when a frequency is named,
    and the values for other scenarios, definitions or bases. After research stopped at a limit,
    it says instead that the report does not cover an exact match (see **research-wind-down**);
  - treats a near match that differs in fewer parts as nearer, and a near match for a different
    period as nearer than one for a wider geography;
  - gives the other near matches in the findings only when none of these nearest matches exists;
  - says how each near match differs from the requested fact;
  - gives no value of a near-match series of a dataset, and instead says what the dataset gives for
    each part that differs, with the dataset cited;
  - when an exact match exists for a requested fact, gives no near match for it, also when the near
    match agrees with the exact match, unless the near match is supporting context (rule 6).
- **Report review:**
  - a near match without a statement of how it differs from the requested fact is a violation;
  - a near match that the draft gives as an answer next to an exact match for the same requested
    fact is a violation, and a near match in Additional context is supporting context, not a
    violation;
  - a value that the draft gives for a requested fact from a dataset series that the draft says
    differs from that fact is a violation. A value of the same series for another requested period
    that the series covers is not a violation, and neither is a named series that the draft
    describes and cites without giving a value from it. A series that differs only in its unit,
    with the unit stated, and a forecast for a period that has ended, labelled as a forecast, are
    not violations either.

#### Scenario: Nearer periods before a wider geography

- **WHEN** the question asks for a country's figure for 2025, no source gives it, and the findings
  show no search for that country's figures for 2024 or 2026
- **THEN** research review SHALL report a gap asking for those periods in the same country, and
  the research agent SHALL search them before the region that contains the country

#### Scenario: Only a narrower geography is available

- **WHEN** the question asks for a figure for a region, the findings hold no nearest match for it,
  the research found the figure only for one country of that region, and research did not stop at
  a limit
- **THEN** the report SHALL say that the sources give no exact match, MAY give the country figure,
  and SHALL say that it covers only that country

#### Scenario: A near-match series is described, not quoted

- **WHEN** the requested fact is the unemployment rate for all ages, and a dataset gives the rate
  only for each age group
- **THEN** the report SHALL say that the dataset gives the rate for each age group but not for all
  ages, SHALL cite the dataset, and SHALL NOT give a value of an age-group series

#### Scenario: A near match beside an exact match

- **WHEN** a draft gives the euro-area unemployment rate for 2025 as the answer, and next to it, as
  a second answer, the rate for Germany
- **THEN** report review SHALL report a violation, and SHALL NOT report one when the rate for
  Germany appears in Additional context
