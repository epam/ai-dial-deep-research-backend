## MODIFIED Requirements

### Requirement: A quality rule is one bundle of step instructions

A quality rule SHALL be one named bundle of up to five instructions, one for each research step:
the research agent, research review, the report writer, the blind review and the grounded review.
The blind review and the grounded review are the two calls that judge each draft (see
**faithful-relay**, "The grounded review checks the draft against the sources"). A rule SHALL set
at most one of its two review parts, because a check is judged by the one review that can decide
it: the blind review for a check that the draft alone decides, the grounded review for a check that
needs the research findings. A generic rule that sets both SHALL fail when the application starts.
The application's generic rules and a channel's client rules (see **application-config-schema**)
SHALL have the same shape.

Each step's system prompt SHALL carry that step's part of every rule, each under its rule's name,
in the order the rules are defined. A rule with no part for a step SHALL add nothing to that
step's prompt, not even its name.

The generic rules SHALL be grouped into policies: source selection, faithful relay (see
**faithful-relay**), terminology (see **terminology**), language and style (see
**language-and-style**), removal (see **prohibited-content**), and report format (see
**report-composition**). Each policy SHALL be rendered as
a block of its own, with a heading and an opening sentence for each step, in that order, and the
client rules SHALL follow the last one. A policy with no part for a step SHALL add no block to that
step's prompt. The two reviews' blocks SHALL present their parts as checks. The statement of the
channel's kinds of source SHALL open the source-selection block, whose parts it governs.

A policy MAY carry **terms**: the definitions its rules use. The terms SHALL NOT be a rule. They
SHALL be rendered at the top of the policy's block, under their own name, in every step whose
prompt carries the block, and they alone SHALL NOT make a block appear. A policy MAY give one step
longer terms than another, as source selection gives the two research steps one more term.

A policy MAY carry rules that apply only on a channel that configures a glossary. They SHALL be
rendered only on such a channel.

**Three policies are judged by both reviews.** The source-selection, faithful-relay and
report-format rules set no grounded part. The grounded review SHALL judge the draft against their
report-writer parts, rendered in its prompt as its part of those three policies, and a rule of these
policies that sets a grounded part SHALL fail when the application starts. Every other policy's
rules reach the grounded review only through their grounded parts. The reasons both reviews check
the source-selection and faithful-relay policies are given in **faithful-relay**, "The grounded
review checks the draft against the sources"; the report-format rule needs the findings because the
place that each value comes from shows only there (see **report-composition**, "A table in the
report gives the values of one source").

The parts of one rule SHALL fit together: a step SHALL NOT be asked to check or to present what
the earlier steps were not asked to produce, and no step SHALL be asked for what it cannot do.
Three constraints follow from what the steps can do:

- **A part about one kind of source applies only where the channel has it.** A channel may
  configure datasets only, or documents only. Each step's generic block SHALL state which kinds of
  source the channel has, taken from its configured servers: a document server gives it
  publications, and a dataset server gives it datasets. When the channel lacks one kind, the
  statement SHALL say that the parts about that kind do not apply. A part that concerns datasets,
  or publications, SHALL apply only where the channel has that kind, and no part SHALL require a
  retrieval from a kind of source the channel does not have. The model is told the kinds rather
  than left to infer them from the data-sources text, whose descriptions an admin writes.

- **The research agent's part only ever asks for retrievals.** The research agent can only call
  tools; it writes no notes, summaries or comparisons. A part SHALL NOT ask it to record, note,
  summarise, compare or calculate anything. Where a rule needs a fact to be on record, the part
  asks the agent to make sure a tool result in the findings carries it.
- **Research review asks only for steps the research agent can take.** Research review's prompt
  SHALL say that every next step it writes is a retrieval — which source to search, list, query or
  read, and for what — and never a summary, a comparison or a note, which the report writer does
  from the findings, nor a calculation, which nobody does (see **research-execution**, "Research
  looks for a stated figure rather than planning to compute one").

#### Scenario: A rule's part reaches only its step

- **WHEN** a client rule defines a research-agent part and a report-writer part only
- **THEN** the research agent's and the report writer's system prompts SHALL each carry their
  part under the rule's name, and the research review, blind review and grounded review prompts
  SHALL carry neither the rule's name nor any of its text

#### Scenario: One edit changes the rule for every step

- **WHEN** the generic rule "Stated date and described period" is changed
- **THEN** the change SHALL be made in one definition, from which every step's prompt that carries
  the rule is rendered

#### Scenario: Research review asks for a retrieval, not a summary

- **WHEN** research review finds that a retrieved page refers to a methodology section for a
  value, and the findings show no read of that section
- **THEN** its next step SHALL ask to read that section, and SHALL NOT ask the research agent to
  compare or summarise values

#### Scenario: A channel with documents only

- **WHEN** a channel configures a document server and no dataset server
- **THEN** no step's part SHALL require a dataset query, and research review SHALL NOT report a
  missing dataset query or a missing dataset release as a gap

#### Scenario: Each step is told the channel's kinds of source

- **WHEN** a channel configures a dataset server and no document server
- **THEN** each step's generic block SHALL say that the channel has datasets and no publications,
  and that the parts about publications do not apply

#### Scenario: The policies render in order, each under its own heading

- **WHEN** any step's system prompt is rendered
- **THEN** it SHALL carry, of the source-selection, faithful-relay, terminology, language-and-style,
  removal and report-format blocks, those that have a part for that step, in that order, then the
  client rules,
  each block under its own heading, and only the source-selection block SHALL open with the
  statement of the channel's kinds of source

#### Scenario: A rule that sets both review parts is rejected

- **WHEN** a quality rule sets both a blind-review part and a grounded-review part
- **THEN** validation SHALL reject it, naming the rule

#### Scenario: The terms make no block on their own

- **WHEN** a policy carries terms and none of its rules has a part for some step
- **THEN** that step's prompt SHALL carry neither the policy's heading nor its terms

#### Scenario: The grounded review receives the source-selection writer parts

- **WHEN** the grounded review's instructions are rendered
- **THEN** they SHALL carry a source-selection block with the source-selection terms and every
  source-selection rule's report-writer part, and no source-selection rule's blind part

#### Scenario: A policy with no part for a step adds no block

- **WHEN** a policy has no rule with a part for some step
- **THEN** that step's prompt SHALL carry neither the policy's heading nor its opening sentence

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
  in the approved plan. Other statements in a source are not requested facts. A requested fact has
  the parts below, and the list is not complete:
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
  the requested fact but for a different period. It is not a value for the requested fact.
- **Asks how a value was revised**: the query or the approved plan asks how the value for one
  period changed from one stated date to another. A query about a trend over several periods does
  not ask this. It asks for one requested fact for each period.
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
  match can stay only as supporting context. A superseded value, a value of a near-match series, an
  earlier value or a value for another period that nobody asked for, content about a different
  topic, an account of the search, and a cause of a difference that no source states are never
  supporting context.
- **Account of the search**: a statement about how research searched, such as which sources it
  checked, or that one publication does not give a requested fact that another publication gives.
  A statement that the rule "When to say that evidence is missing" or the rule "Nearest matches when
  no exact match exists" requires is not an account of the search. Neither is the statement in the
  Overview that names the question and the kinds of source that research covered.
- **Reasonable attempt**: two or more searches for the evidence that differ in wording or in
  filters, such as a metadata filter, and that find no evidence. For context that a retrieved page
  refers to, a reasonable attempt is to read the page that it refers to.

#### Scenario: Every step receives the terms

- **WHEN** a research turn runs
- **THEN** the system prompts of the research agent and research review SHALL each carry all
  twenty-three definitions above, and the system prompts of the report writer, the blind review and
  the grounded review SHALL each carry the first twenty-two, without "Reasonable attempt"

#### Scenario: A failed tool is left to research review's own prompt

- **WHEN** research review's system prompt is rendered
- **THEN** the term "Reasonable attempt" SHALL carry no clause about a failed tool, and research
  review's own prompt SHALL say that the research agent has already retried a failed tool as far
  as it is allowed, so the tool call is not planned again

### Requirement: Rule 1 — every requested fact is answered on its own

The rule SHALL be named "Every requested fact, each on its own", and its parts SHALL tell each step
the following.

- **Research agent:** finds and searches for each requested fact that the query and the approved
  plan ask for. Two requested facts are different when they differ in any part. The other rules
  apply to each requested fact separately, so each requested fact has its own latest values, which
  can come from sources with different stated dates.
- **Research review:** a requested fact that research did not search for is a gap. A value for one
  requested fact never supersedes a value for another requested fact, so it does not close the gap
  of another.
- **Report writer:** gives each requested fact that the query and the approved plan ask for. The
  later plans of research review are not requested facts, because they are the retrieval steps
  that research took. The part of a plan item that says where or how to search is not a requested
  fact either: the values that the search found are the values for the plan item. A value for one
  requested fact never supersedes a value for another. When research found no value for a
  requested fact, the writer follows rule 10.
- **Blind review:** a fact that the research question or the approved plan asks for, and that the
  draft neither gives nor declares unavailable, is a violation. A plan item that names a source is
  given when its fact is given, from that source or from another. A fact that a rule excludes from
  the report is the exception: leaving it out without comment is correct, and mentioning it is a
  violation of the removal rule (see **prohibited-content**). The blind review judges this because
  it sees the client rules that exclude content. A statement that the sources do not give an item
  meets the check, as the faithful-relay term "Statement about the evidence" says.

#### Scenario: Two forecasters give two requested facts

- **WHEN** a query compares the IMF forecast of euro-area GDP growth for 2026 with the consensus
  forecast
- **THEN** the research agent SHALL search for the latest value of each forecast, and the report
  SHALL give both, also when they have different stated dates

#### Scenario: An unanswered part of the question

- **WHEN** the question asks for a forecast for two regions and the draft covers one region and says
  nothing of the other
- **THEN** the blind review SHALL report the missing region as a violation

#### Scenario: An unanswered plan item

- **WHEN** the approved plan has an item on import prices and the draft neither covers it nor says
  that the sources do not give it
- **THEN** the blind review SHALL report the plan item as a violation

#### Scenario: A plan item naming a source is given from another

- **WHEN** a plan item asks to search a named publication for a 2026 forecast, the publication
  only repeats the dataset value, and the draft gives the dataset value
- **THEN** the blind review SHALL NOT report the plan item

#### Scenario: An excluded part of the question is left out

- **WHEN** the question asks for the results of named companies, a client rule excludes company
  results, and the draft leaves them out without comment
- **THEN** the blind review SHALL NOT report the omission

#### Scenario: A search instruction in the plan is not a requested fact

- **WHEN** a plan item says "check the datasets for the 2025 unemployment rate of the euro area"
- **THEN** the report SHALL give the 2025 unemployment rate of the euro area with the values that
  research found, and SHALL NOT treat the instruction to check the datasets as a fact to answer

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
  - cites each value and does not name its source in the text, because the citation identifies the
    source. When one sentence or phrase gives values from two or more sources, it names the source
    of each value;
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
  - gives the described period of each value;
  - does not write the stated date in a sentence, because the citation of each source shows it,
    unless the answer needs it, such as when the query or the approved plan asks how a value was
    revised. The rule "Tables of one source" has the title of a table give the stated date of its
    source;
  - when it writes a stated date, takes it only from the metadata of the source: the
    publication date of a publication in the findings, or the last update of a dataset in the
    findings or the data sources. It never takes a date from the page text or a page image, and
    never infers one.
- **Report review:** a value without its described period is a violation. Report review never asks
  for the stated date of a value, because its citation shows it. The term "Described period" says
  that a year column or a row label of a table gives the described period of each value in its row
  or column.

#### Scenario: A forecast cited without a stated date in the text

- **WHEN** a draft says "GDP is forecast to grow by 3.2% in 2026" with a citation and no stated date
- **THEN** report review SHALL NOT report a violation

#### Scenario: A value without its described period

- **WHEN** a draft says "growth is forecast at 3.2%" with a citation and no period
- **THEN** report review SHALL report a violation asking for the described period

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
  - when the findings hold no exact match for a requested fact, says that the sources give no exact
    match, and then gives only its nearest matches: the nearest periods, the smallest geography
    that gives a value, a few key members of a group that no source aggregates, the smallest scope
    that contains the requested scope, the values for other frequencies when a frequency is named,
    and the values for other scenarios, definitions or bases;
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
- **THEN** report review SHALL report a violation, and SHALL NOT report one when the draft gives
  the rate for Germany as context, not as an answer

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
- **Report review:** a statement that names the datasets as sources that do not give a requested
  fact is a violation, and a statement about all the sources together is
  not. A statement of what a dataset gives for each part that differs, with the dataset cited, is
  the exception.

#### Scenario: Missing qualifying context stops being a gap

- **WHEN** the findings show two differently worded searches for the assumptions of a forecast,
  neither of which found them
- **THEN** research review SHALL NOT plan a further search for them

#### Scenario: The publications give no value

- **WHEN** a data query of IMF:WEO gives the 2025 value of a requested fact, and the findings show
  two searches in the publications that found no value for it
- **THEN** the report SHALL say that the publications give no value for 2025

#### Scenario: A draft names the datasets as lacking a value

- **WHEN** a draft says "the datasets do not give the 2025 value"
- **THEN** report review SHALL report a violation, and SHALL NOT report one for "No source gives
  the 2025 value"

#### Scenario: A statement that an item is missing satisfies the check

- **WHEN** a draft says that the sources do not state which definition a value uses
- **THEN** report review SHALL NOT report the missing definition as a violation, because the
  faithful-relay term "Statement about the evidence" says that such a statement meets each rule
  that asks for the item
