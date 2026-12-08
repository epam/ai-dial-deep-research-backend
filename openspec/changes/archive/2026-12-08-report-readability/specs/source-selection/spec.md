## MODIFIED Requirements

### Requirement: The source-selection terms are given to every step

Every step's prompt, the grounded review's included, SHALL carry the same definitions of the terms
the source-selection rules use, at the top of the source-selection block, before the rules, and
SHALL present them as definitions rather than as a rule or a check to follow. The last term,
"Reasonable attempt", concerns searching, which only the research agent and research review deal
with, so only those two steps SHALL carry it. The term SHALL NOT say how a failed tool call is
handled. The research agent's prompt and research review's prompt each say that in their own
text.

The terms SHALL define the following, in this order:

- **Approved plan**: the research plan that the user approved before research started. A plan that
  research review writes is not the approved plan.
- **Requested fact**: one figure, or one finding in words, that the user asks for in the query or
  in the approved plan. Other statements in a source are not requested facts. When the query or the
  approved plan asks about a change or a trend, at least two values are requested facts, and the
  first is the value at the start of the change. For the change of the unemployment rate in 2024,
  monthly values for 2024 show it; when the sources give only annual values, the values for 2023
  and 2024 show it. A requested fact has the parts below, and the list is not
  complete:
  - **Indicator**: what is measured. A growth rate, a share or an index is a different indicator.
  - **Unit**: the currency, or the measure of the same quantity. A scale word, such as million, is
    notation, not a different unit.
  - **Scope**: the group that the value is about, such as one age group. When the query and the
    approved plan name no group, the scope is all groups, and a value for one group is a near
    match.
  - **Geography**: a country, a region or a group of countries.
  - **Period**: the described period. Its length is its frequency. Only a word such as "monthly",
    "quarterly" or "annual" names a frequency, and a time span such as "in 2024" names none. When
    no frequency is named, a value at any frequency within the time span matches, and the most
    appropriate frequency among those the sources give is chosen. When a frequency is named, a
    value at another frequency is a near match. The preparation phase settles the period before
    research starts. It asks the user, and when the user leaves the choice to it, it applies the
    last 10 years for past values and the next 3 years for forecasts.
  - **Scenario**: the case that the source names for a hypothetical value, such as "baseline". A
    hypothetical value is a forecast, a projection, or a value for an event that did not occur. A
    preliminary estimate for a period that had ended when the source stated it is not a
    hypothetical value: it is a value for the same requested fact as the final value. An observed
    value has no scenario. The assumptions of a value are
    qualifying context, not its scenario. A forecast that its source does not label has the
    baseline scenario. For a period that has ended, the observed value is the exact match and a
    forecast is a near match, which the report gives only when no observed value exists. When the
    user asks for a forecast, the forecast is the exact match, and an observed value is at most a
    near match. When the query and the approved plan ask for a forecast and name no scenario, the
    baseline forecast is the exact match; when a baseline forecast exists, a value of another
    scenario is supporting context, and when none exists, a value of another scenario is a near
    match. When the query or the approved plan asks for scenarios, the value of each scenario that it
    asks for is a requested fact.

  The query or the approved plan can name another part, such as who states a forecast. An
  institution's forecast and the consensus forecast are then two requested facts. When no one is
  named, the values of different sources are values for the same requested fact. Where the query
  or the approved plan says to look for a value is not a part. It tells research where to look
  first.
- **Exact match**: a value with the same indicator, unit, scope, geography, period and scenario as
  the requested fact, and with the definition or basis that the query or the approved plan names.
  A unit, a definition or a basis that they do not name matches any value; the term "Scenario" says
  which scenario matches when they name none. A part that
  the source does not state also matches. Exception: when they ask for no forecast, a forecast for
  a period that has ended is a near match. Exception for the unit: when no source of one kind gives
  the requested fact in the named unit, a value of that kind that differs only in its unit is an
  exact match.
- **Near match**: a value with the same indicator as the requested fact and one or more other
  parts that differ, or with a definition or basis other than the one named. A part that the source
  does not state does not alone make a near match, and the report says which part the source does
  not state.
- **Value for another indicator**: a value with a different indicator. It is neither an exact match
  nor a near match, and it is not a value for the requested fact.
- **Matching series**: a dataset series whose dimensions match a requested fact, as the term "Exact
  match" says, and that has a value for the requested period. Its value for a period that has
  ended can be a forecast, and the term "Scenario" decides whether that value is an exact match or
  a near match, and when the report gives it. Each requested period is its own
  requested fact, so a series can be a matching series for some periods and a near-match series for
  others. For an indicator that a query about an effect, a cause or a relation names, a matching
  series has the geography and the period that the query or the approved plan names.
- **Near-match series**: a dataset series of the same indicator as a requested fact that is not a
  matching series, because a dimension differs or it has no value for the requested period. A
  series of another indicator is not a near-match series, and neither is a series that differs only
  in its scenario: the term "Scenario" says what its values are.
- **Value**: a figure, or a finding in words, that a source gives.
- **Kind of source**: publications or datasets.
- **Values for the same requested fact**: two values that match the same requested fact and agree
  with each other on all their parts, including a definition or basis that the query or the
  approved plan names. A figure that relates values for different requested facts, such as the
  difference between two growth rates, merges no values.
- **Stated date**: the date when the source gave the value. For a publication, it is the
  publication date in the document metadata, and an edition name, such as an issue number, is not
  a stated date. For a dataset value, it is the date of the dataset's last update.
- **Described period**: the period that the value is about. A GDP forecast for 2027 that a source
  gave in 2025 has the stated date 2025 and the described period 2027. A year column or a row label
  of a table gives the described period of each value in its row or column.
- **Earlier value**: a value for the same requested fact that a current value supersedes. A value
  that a publication quotes as its own earlier value is an earlier value too.
- **Value for another period**: a value with the same indicator, scope, geography and scenario as
  the requested fact but for a different period. When the query asks for 2025, the values for 2024
  and 2026 are values for other periods.
- **Asks how a value was revised**: the query or the approved plan asks how the value for one
  period changed from one stated date to another. A query about a trend over several periods does
  not ask this. It asks for one requested fact for each period, and for the value at the start of
  the trend.
- **Methodology**: the information that a source gives about how it got a figure or an analysis,
  such as definitions, basis, coverage, sample, adjustments and calculation method.
- **Qualifying context**: what a source states about how it got a value and under which conditions
  the value holds. It covers what the value covers and excludes, its definition and basis, its
  status and caveats, the assumptions of a forecast or a scenario, and what a scenario stands for.
  Why a value changed, what drives it and what it means for something else are supporting context.
  Qualifying context can be on the page of the value, or in a methodology section, a box, a
  footnote, a note under a table or chart, or an appendix. A methodology that the query or the
  approved plan asks for is a requested fact, not qualifying context.
- **Measured differently**: two values whose sources state a different definition, basis or
  calculation method. A different definition or basis does not make a different indicator.
- **Supersede**: a newer value supersedes an older value for the same requested fact, and the
  report does not give the superseded value unless the query or the approved plan asks how the
  value was revised. Of two publication values, the one with the later stated date supersedes the
  other, with no age threshold. A dataset value and a publication value never supersede each
  other, and neither do two dataset values. For a requested fact that is a figure, a finding in
  words never supersedes an older figure, and a newer figure supersedes an older finding in words.
  Two values with the same stated date never supersede each other. A superseded value can
  supersede a value that is older than it. Supersession applies in the same way between two near
  matches that agree on all their parts, and to supporting context about the same subject.
- **Current value**: a value that no other retrieved value supersedes.
- **Supporting context**: content from the sources that does not answer a requested fact but helps
  the reader read the answer. It stands next to the answer and never replaces it. Research does not
  search for it. The writer can say in one clause how each item bears on the answer, and that
  clause states only what a source states, or a comparison. When an exact match exists, a near
  match can stay only as supporting context. A superseded value, a value of a near-match series,
  content about a different topic, and a cause of a difference that no source states are never
  supporting context. An earlier value or a value for another period that nobody asked for is
  judged as any other item: it stays only when the writer can say in one clause how it bears on the
  answer.
- **Reasonable attempt**: two or more searches for the evidence that differ in wording or in
  filters, such as a metadata filter, and that find no evidence. For context that a retrieved page
  refers to, a reasonable attempt is to read the page that it refers to.

#### Scenario: Every step receives the terms

- **WHEN** a research turn runs
- **THEN** the system prompts of the research agent and research review SHALL each carry all
  twenty-two definitions above, and the system prompts of the report writer, the blind review and
  the grounded review SHALL each carry the first twenty-one, without "Reasonable attempt"

#### Scenario: A failed tool is left to research review's own prompt

- **WHEN** research review's system prompt is rendered
- **THEN** the term "Reasonable attempt" SHALL carry no clause about a failed tool, and research
  review's own prompt SHALL say that the research agent has already retried a failed tool as far
  as it is allowed, so the tool call is not planned again

#### Scenario: The start value of a change is a requested fact

- **WHEN** the question asks how the euro-area unemployment rate changed in 2025
- **THEN** at least two values SHALL be requested facts, the first being the value at the start of
  the change, and research review SHALL report a missing start value as a gap

### Requirement: Rule 4 — the datasets are searched through their structures

The rule SHALL be named "Searching the datasets". It SHALL apply to each requested fact that is a
figure, and to each indicator that a query about an effect, a cause or a relation names. Its parts
SHALL tell each step the following.

- **Research agent:**
  - finds which dataset series match each requested fact, starting from the dataset structures in
    the data-source descriptions;
  - makes no availability query for a series when the structures show that a code it needs is
    missing, and calls no dataset tool for a requested fact when the data-source descriptions show
    that no dataset can hold its indicator;
  - otherwise checks with an availability query whether the series exists, because a structure
    lists the codes of each dimension and not which combinations of codes have a series;
  - never uses a data query to find a series, because a broad data query returns the data points
    of every series it finds;
  - queries the matching series for the requested period; for a change or a trend, the requested
    period includes the period at its start, such as 2023 and 2024 for the trend of an annual
    series in 2024;
  - when several matching series differ
    only in parts that the query and the approved plan do not name, queries only the most
    appropriate ones;
  - queries the dataset also when a publication gives a value, and also when the query or the
    approved plan names another source, unless the user explicitly limits research to the sources
    that they name;
  - when no dataset has a matching series, checks with availability queries what each dataset that
    has the indicator gives for each part that differs, and never queries the data of a near-match
    series.
- **Research review:** unless the user explicitly limits research to other sources, each of these
  is a gap:
  - a requested figure in a dataset that can hold its indicator, where the structures do not show
    that a needed code is missing and research made no availability query for its series;
  - a requested fact with a matching series, where research queried no matching series for the
    requested period;
  - a change or a trend with a matching series, where research queried the series without the
    period at its start; a value from another source, such as a publication, does not close this
    gap, so that the start value and the later values of the change come from one series;
  - a requested fact with no matching series, where research did not check with availability
    queries what a dataset that has the indicator gives for each part that differs.

  The same applies to each indicator of a query about an effect, a cause or a relation. Research
  review never asks for a data query of a near-match series.

The rule sets no report-writer part. How the report gives a dataset value beside a publication
value is specified in rule 2, and how it gives what a near-match series offers in rule 9.

#### Scenario: A code the structure shows is missing

- **WHEN** a dataset structure lists every code of its geography dimension, and the requested
  country is not among them
- **THEN** the research agent's prompt SHALL tell it to make no availability query for that
  country's series in that dataset

#### Scenario: A named publication does not replace the dataset query

- **WHEN** the query asks for the 2026 GDP growth forecast "according to the World Economic
  Outlook", IMF:WEO has a matching series, and research made no data query of it
- **THEN** research review SHALL report a gap asking for a query of that series

#### Scenario: No matching series

- **WHEN** the requested fact is the unemployment rate for all ages, and a dataset gives that rate
  only for each age group
- **THEN** research SHALL check with availability queries what the dataset gives, and research
  review SHALL NOT ask for a data query of an age-group series

#### Scenario: The start period of a trend is queried from the series

- **WHEN** the query asks how the `IMF:WEO` unemployment rate of a country changed in 2025, research
  queried the series for 2025 only, and a publication gives a value for 2024
- **THEN** research review SHALL report a gap asking for a query of the series that includes 2024

### Requirement: Rule 5 — other periods and earlier values are given only when asked for

The rule SHALL be named "Other periods and earlier values only when asked", and its parts SHALL
tell each step the following.

- **Research agent:** gets each value that the query or the approved plan asks for, which for a
  change or a trend includes the value at its start. When the query
  or the approved plan asks how a value was revised, it gets each earlier value in the date range
  that it gives. It does not get an earlier value, or a value for another period, that the query or
  the approved plan does not ask for. This limit does not apply to a near match that rule 9
  requires or allows.
- **Research review:** a value that the query or the approved plan asks for, and that is not in the
  findings, is a gap until research makes a reasonable attempt. This includes the value at the
  start of a change or a trend. An earlier value, or a value for
  another period, that the query or the approved plan does not ask for is never a gap.

The rule has no writer part and no report-review part. The report gives a value for another period
as a near match (rule 9) or as supporting context (rule 6), and does not give a superseded value
unless the query or the approved plan asks how the value was revised (the term "Supersede").

#### Scenario: The current forecast

- **WHEN** the question asks for the current 2026 forecast of an indicator, and an earlier edition
  of the publication gave another value
- **THEN** the report SHALL give the current forecasts and SHALL NOT give the earlier edition's
  value

#### Scenario: How a forecast was revised

- **WHEN** the question asks how the 2026 GDP growth forecast was revised during 2025, and the
  research found four editions that give it
- **THEN** the report SHALL give the value of every edition, each with its stated date and its
  citation

#### Scenario: A trend is not a revision

- **WHEN** the question asks how the euro-area unemployment rate changed from 2020 to 2025
- **THEN** each year SHALL be a requested fact of its own, and research review SHALL NOT report an
  earlier edition's value for any of those years as a gap

#### Scenario: A nearest period is not removed as unrequested

- **WHEN** the question asks for a country's figure for 2025, no source gives it, and a draft gives
  the 2024 figure as a near match and says how it differs
- **THEN** neither report review SHALL ask to remove the 2024 figure as a value for another period
  that nobody asked for

#### Scenario: A one-off event

- **WHEN** the question asks for the losses of one past event
- **THEN** research review SHALL NOT treat a missing value for a previous period as a gap

### Requirement: Rule 2 — every current value is given with its own citation

The rule SHALL be named "Every current value, with its own source", and its parts SHALL tell each
step the following.

- **Research agent:** searches each kind of source as rules 3 and 4 say. After that it does not
  search for more sources that give the same requested fact. It does not search for the cause of a
  difference between values, unless the query or the approved plan asks for it.
- **Research review:** a difference between values is not a gap. A missing cause of a difference is
  not a gap, unless the query or the approved plan asks for the cause. Research review never plans
  a search for more sources that can disagree, because such a search has no end.
- **Report writer:**
  - gives all current values for a requested fact, from different sources and disagreeing ones
    included;
  - when two values are measured differently, gives the qualifying context of each value next to
    it;
  - gives a cause for a difference only when a source says that this cause explains the difference
    between these values. It does not write that the sources do not explain the difference, unless
    the query or the approved plan asks for the cause;
  - never averages or merges values, and never gives a range that includes them;
  - under this policy, omits a value only in four cases: the value is superseded and the query or
    the approved plan does not ask how it was revised; the value is a near match, an exact match
    exists, and the value is not supporting context; the value is not for a requested fact and is
    neither a near match that rule 9 requires or allows nor supporting context; or the query or the
    approved plan asks to omit it. Other policies can also remove content;
  - gives each value it keeps with its own citation, also when two values are the same figure, and
    never puts two or more citations on one figure. A value in a table is the exception: the
    report-format rule "Tables of one source" says how a table cites its values and what a table
    holds (see **report-composition**).
- **Report review:** for each pair of values that the draft gives for the same requested fact, each
  value has its own citation, except a value in a table, whose citation the rule "Tables of one
  source" checks. The draft does not average the
  two values, and does not give a range that includes them. One figure with two or more citations
  is a violation. Report review does not ask for a cause of the difference, unless the query or the
  approved plan asks for it. A figure computed from values for different requested facts merges no
  values, as the term "Values for the same requested fact" says, and is outside this check; report
  review's "No calculation by research or the report" check covers it (see
  **report-composition**, "Reports contain no calculations").

#### Scenario: A dataset value and a newer publication value

- **WHEN** IMF:WEO, last updated in October 2025, gives a 2026 GDP growth forecast of 3.4%, and a
  publication of 20 November 2025 gives 3.2% for the same requested fact
- **THEN** the report SHALL give both values, each with its own citation, SHALL NOT drop either as
  superseded, and SHALL NOT say why they differ unless a source says what explains the difference

#### Scenario: A dataset and a publication give the same figure

- **WHEN** a data query and a publication give the same value for the same requested fact
- **THEN** the report SHALL give the value from each source with its own citation, and SHALL NOT
  put two citations on one figure

#### Scenario: Differing values merged into a range

- **WHEN** a draft states "growth is forecast at 3.2% to 3.4% in 2026" and cites one source for
  each end of the range
- **THEN** report review SHALL report a violation asking for each value on its own with its own
  citation, and SHALL NOT ask for the reason for the difference

#### Scenario: One figure with two citations

- **WHEN** a draft gives "growth of 3.2% in 2026" with two citations on the one figure
- **THEN** report review SHALL report a violation

#### Scenario: A difference between two indicators is not a merged value

- **WHEN** a draft gives a column of differences between export growth and GDP growth, each
  computed from two cited values of different indicators
- **THEN** report review SHALL NOT report the column under this rule as a range or an average of
  differing values, and SHALL report it under its "No calculation by research or the report" check
  as figures computed from other figures

#### Scenario: Research review does not start an open-ended search

- **WHEN** the findings hold one value for a requested fact and no other source was found
- **THEN** research review SHALL NOT plan a search for further sources that might disagree

#### Scenario: Values of two sources are not combined in one table

- **WHEN** a dataset and a publication each give the 2025 unemployment rate, and the query does not
  ask for a table
- **THEN** the report SHALL NOT put the two values in one table, as the rule "Tables of one source"
  says

#### Scenario: Source names are decided by the language-and-style rule

- **WHEN** the report writer's prompt is rendered
- **THEN** this rule's writer part SHALL NOT say when to name a source in the text, and the
  language-and-style rule "Source names in the text" SHALL say it

### Requirement: Rule 8 — every value carries its described period

The rule SHALL be named "Stated date and described period", and its parts SHALL tell each step the
following.

- **Research agent:** gets the stated date and the described period of each value that the report
  can use, the values of supporting context included, from the tool results. It gets the stated
  date of a publication from the document metadata that a tool gives, and never from the page text,
  because the page text can carry an old template date.
- **Research review:** a value that the report can use, without its stated date, is a gap until
  research gets the date. A value that the report can use, without its described period, is a gap
  until research makes a reasonable attempt.
- **Report writer:**
  - gives the described period of each value, also of a finding in words about a period, because
    without its period a finding in words about an earlier period reads as current;
  - gives, for a finding in words with no period of its own, the year of its source as its period,
    when that time is earlier than the period that the query asks about, such as "In 2021, the
    publication stated that supply chains were strained";
  - avoids giving the stated date of a value or a statement in the text, because its citation
    shows it. The prompt shows a right example without the date and a wrong one with it;
  - gives a stated date only when the answer needs it. Two examples: the query asks how a value was
    revised; two values for the same requested fact differ, and the dates show which is newer;
  - when it gives a stated date, takes it only from the document metadata or the data-source
    descriptions. It never takes a date from the page text or a page image, and never infers one.
- **Report review:** a value without its described period is a violation, also a finding in words
  about a period. Report review never asks for the stated date of a value, because its citation
  shows it. The term "Described period" says that a year column or a row label of a table gives the
  described period of each value in its row or column.

#### Scenario: A forecast cited without a stated date in the text

- **WHEN** a draft says "GDP is forecast to grow by 3.2% in 2026" with a citation and no stated date
- **THEN** report review SHALL NOT report a violation

#### Scenario: A value without its described period

- **WHEN** a draft says "growth is forecast at 3.2%" with a citation and no period
- **THEN** report review SHALL report a violation asking for the described period

#### Scenario: A finding in words without its period

- **WHEN** a publication says that household spending slowed in the first half of 2024, and a
  draft for a question about 2026 says "the publication reports that household spending slowed"
- **THEN** report review SHALL report a violation asking for the described period, and the report
  SHALL say that the finding is about the first half of 2024

#### Scenario: An older finding in words keeps the year of its source

- **WHEN** a publication of 2021 says that supply chains are strained, gives no period for it, and
  the query asks about 2026
- **THEN** the writer's part SHALL have asked for the year of the source as the period of the
  finding, such as "In 2021, the publication stated that supply chains were strained"

#### Scenario: A sentence without the dataset's last update

- **WHEN** a dataset gives a forecast of inflation for 2027
- **THEN** the writer's part SHALL have asked for a sentence such as "Inflation is forecast at 2.1%
  in 2027", with its citation and without the dataset's last update

#### Scenario: A written stated date comes from the metadata

- **WHEN** the query asks how a forecast was revised, and a publication's page text carries a date
  that differs from its publication date of 20 November 2025 in the document metadata
- **THEN** the report SHALL take that publication's stated date from the publication date in the
  metadata, although the page text is also in the findings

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
  - when the findings hold no exact match for a requested fact, says plainly that the sources do not
    give it, and then gives only its nearest matches: the nearest periods, the smallest geography
    that gives a value, a few key members of a group that no source aggregates, the smallest scope
    that contains the requested scope, the values for other frequencies when a frequency is named,
    and the values for other scenarios, definitions or bases;
  - treats a near match that differs in fewer parts as nearer, and a near match for a different
    period as nearer than one for a wider geography;
  - gives the other near matches in the findings only when none of these nearest matches exists;
  - says how each near match differs from the requested fact;
  - gives no value of a near-match series of a dataset, and instead says what the dataset gives for
    each part that differs, with the dataset cited. That statement names only the parts nearest to
    the requested fact, such as the member countries of a requested region, and does not list the
    other parts;
  - when an exact match exists for a requested fact, gives no near match for it, also when the near
    match agrees with the exact match, unless the near match is supporting context (rule 6).
- **Report review:**
  - a near match without a statement of how it differs from the requested fact is a violation;
  - a near match that the draft gives as an answer next to an exact match for the same requested
    fact is a violation, and a near match that the draft gives as context, not as the answer, is
    not a violation;
  - a value that the draft gives for a requested fact from a dataset series that the draft says
    differs from that fact is a violation. A value of the same series for another requested period
    that the series covers is not a violation, and neither is a named series that the draft
    describes and cites without giving a value from it. A series that differs only in its unit,
    with the unit stated, a series that differs only in its scenario, and a forecast for a period
    that has ended, labelled as a forecast, are not violations either.

#### Scenario: Nearer periods before a wider geography

- **WHEN** the question asks for a country's figure for 2025, no source gives it, and the findings
  show no search for that country's figures for 2024 or 2026
- **THEN** research review SHALL report a gap asking for those periods in the same country, and
  the research agent SHALL search them before the region that contains the country

#### Scenario: Only a narrower geography is available

- **WHEN** the question asks for a figure for a region, the findings hold no nearest match for it,
  and the research found the figure only for one country of that region
- **THEN** the report SHALL say plainly that the sources do not give the regional figure, MAY give
  the country figure, and SHALL say that it covers only that country

#### Scenario: A near-match series is described, not quoted

- **WHEN** the requested fact is the unemployment rate for all ages, and a dataset gives the rate
  only for each age group
- **THEN** the report SHALL say that the dataset gives the rate for each age group but not for all
  ages, SHALL cite the dataset, and SHALL NOT give a value of an age-group series

#### Scenario: A near match beside an exact match

- **WHEN** a draft gives the euro-area unemployment rate for 2025 as the answer, and next to it, as
  a second answer, the rate for Germany
- **THEN** report review SHALL report a violation, and SHALL NOT report one when the draft gives
  the rate for Germany as context, not as an answer

#### Scenario: A near-match statement names only the nearest parts

- **WHEN** the query asks for the unemployment rate of North America, and a dataset gives it for 40
  countries but not for North America
- **THEN** the report SHALL say that the dataset gives the rate of the United States, Canada and
  Mexico, not of North America, and SHALL NOT list the other 37 countries
