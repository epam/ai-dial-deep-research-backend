## MODIFIED Requirements

### Requirement: The faithful-relay rules are a generic policy of quality rules

The faithful-relay rules SHALL be generic quality rules (see **source-selection**), rendered as a
block of their own in each step's system prompt, under a heading that names faithful relay, after
the source-selection block and before the other generic policies and the client rules. The blind
review's block SHALL present the rules' parts as checks. The grounded review's block SHALL carry
the rules' report-writer parts (see "The grounded review checks the draft against the sources"). The
rules SHALL name no client, dataset, publication or tool. The terms MAY name a search tool and a
retrieval tool as examples, such as `rag_search` and `retrieve_text_chunks`.

The block SHALL open with the definitions of the terms the rules use, under a name distinct from
the source-selection terms, presented as definitions rather than as a rule, and every step, the
grounded review included, SHALL receive them. The terms are the policy's terms, not one of its
rules (see **source-selection**, "A quality rule is one bundle of step instructions"). The
definitions SHALL say that the source-selection terms, such as value, stated date
and described period, apply here too, which is why the faithful-relay block comes after the
source-selection block that defines them.

- **Source**: the result of a research tool call, or the data sources every prompt carries: the
  knowledge base's descriptions, and the list of datasets and their structures. The answer of a
  search tool that summarises pages, such as `rag_search`, is not a source. A model that follows
  none of these rules writes it, and it can state a sum or a characterisation that the pages do
  not state. It only points at where the evidence lives. A page read as text or as an image, and a
  chunk a retrieval tool returns word for word, such as `retrieve_text_chunks`, are sources.
- **Claim**: a sentence or a table cell of the report that states a fact, a figure or a finding.
- **Summary**: a claim that restates, condenses or groups what cited claims of the report say and
  adds nothing to them, such as "both sources expect growth to slow in 2026".
- **Comparison**: a claim that relates figures the sources give and produces no new number: which
  value is larger, which series grew faster, a rank, whether a value is above or below another, or
  the direction of a change.
- **Calculation**: arithmetic that produces a number no source gives: a growth rate derived from
  two levels, a difference or a gap in percentage points, a ratio, a multiple such as "twice as
  large", a share, a sum or an average. A comparison is not a calculation. The term SHALL NOT
  exempt a change of unit, scale or notation, or a rounding: the rule "Each figure with its
  source's value, unit and period" forbids both, and a conversion that needs a rate, such as into
  another currency, is a calculation.
- **Inference**: a conclusion no source states: a causal link, a forecast, an extrapolated trend,
  an implication, a recommendation, or a position attributed to an organisation.
- **Forecast**: a value that its source labels as a forecast, a projection or an outlook. A value
  for a period that ends on or after the stated date of its source is also a forecast, unless its
  source labels it as observed. For example, a publication dated 20 November 2025 that says
  exports "reached USD 250 billion in 2025" gives a forecast, because 2025 was not over. The past
  tense does not make the value observed.
- **Statement about the evidence**: a sentence that says what the research covered, as a section's
  description may ask, that the sources do not give some evidence, or that the report does not
  cover a topic. It states no fact from a source, so it needs no citation. When no source gives an
  item, such a statement meets each rule that asks for that item. The term carries this, so that the
  writer and both reviews read it.
- **Certainty**: how firmly a source states a finding: as an established fact, a forecast, an
  expectation, a possibility, a condition or a scenario.

#### Scenario: Every step receives the terms

- **WHEN** a research turn runs
- **THEN** the system prompts of the research agent, research review, the report writer, the blind
  review and the grounded review SHALL each carry the faithful-relay block, opening with the
  definitions above, after the source-selection block

#### Scenario: The blind review reads the rules as checks

- **WHEN** the blind review's system prompt is rendered
- **THEN** its faithful-relay block SHALL introduce the parts below it as checks to judge the draft
  against, and SHALL come before its "Not your job" section

#### Scenario: The forecast term carries a generic example

- **WHEN** the faithful-relay terms are rendered
- **THEN** the forecast term SHALL give as its example a publication dated 20 November 2025 that
  says exports "reached USD 250 billion in 2025", and SHALL define no estimate term

#### Scenario: The calculation term exempts no conversion

- **WHEN** the faithful-relay terms are rendered
- **THEN** the calculation term SHALL NOT say that a fraction written as a percentage, or any other
  change of unit, scale or notation, is allowed

### Requirement: Rule 1 — everything the report states comes from a source

The rule is named "Facts only from the sources". The model's own knowledge SHALL add no fact,
figure or finding to the report, and where it differs from a source, the source wins. The report
SHALL carry no general background, labelled or not, and no sentence that it labels as its own
inference or synthesis.

- **Research agent:** a search tool's answer summarises pages, and a summary can change, distort or
  invent what they say, so the agent uses it only to find which pages to read, and reads the page
  before using anything the answer says. Every value, finding and characterisation the report may
  use is taken from a page read as text or as an image, or from a chunk returned word for word.
- **Research review:** a value, a finding or a characterisation that the findings hold only in a
  search answer, on no page read and in no chunk returned word for word, is a gap: the page must be
  read. A search answer cites the page of each statement. When research has read the cited page,
  the statement is not a gap. This holds even when the page text that research review sees does
  not contain the statement, because the page can give it only in its image, which research review
  does not see.
- **Report writer:** never takes a value, a finding or a characterisation from a search tool's
  answer, because a summary can change, distort or invent what the pages say; it takes it from the
  page that was read. It cites the source of every claim. A summary or a comparison carries the
  citations of the claims it rests on, or stands directly after them; a summary elsewhere, such as
  in an opening overview or a conclusion, repeats their citations. A sentence that can be
  neither cited nor built from cited claims, and is not a statement about the evidence, is left
  out. A fact from the description of a publication series, which has no citation form, names the
  series as its source in words. The report-format rule "Tables of one source" says how a table
  cites its values (see **report-composition**).
- **Report review:** a claim without a citation is a violation, with these exceptions:
  - a summary or a comparison of cited claims beside it;
  - a fact that names a publication series as its source;
  - a statement about the evidence;
  - a table cell. The rule "Tables of one source" checks how a table cites its values.

  A sentence the draft labels as its own inference, synthesis or general background is a violation
  too.

#### Scenario: A figure only a search answer states is a gap

- **WHEN** a search answer says that the G7 economies "together produced 44%" of world output, and
  no page read and no chunk returned states 44%
- **THEN** research review SHALL return a next step that reads the page the answer cites

#### Scenario: A statement from a cited page that was read is not a gap

- **WHEN** a search answer attributes a figure to a page, research has read that page, and the page
  text that research review sees does not contain the figure
- **THEN** research review SHALL NOT report the figure as a gap

#### Scenario: A labelled inference is sent back

- **WHEN** a draft carries the sentence "Our own inference: the slowdown will likely persist into
  2027" with no citation
- **THEN** report review SHALL report it as a violation

#### Scenario: A statement of missing evidence needs no citation

- **WHEN** a draft says "the sources do not give the gap between the two growth rates" with no
  citation
- **THEN** report review SHALL NOT report it as an uncited claim

#### Scenario: A summary of cited claims stands

- **WHEN** a draft's Key Findings says "both sources expect growth to slow in 2026" directly after
  the two cited forecasts it summarises
- **THEN** report review SHALL NOT report the summary as uncited

#### Scenario: A summary away from its claims repeats their citations

- **WHEN** a draft's Overview answers the question in one sentence that summarises two forecasts
  that a later section cites, and the sentence carries no citation
- **THEN** report review SHALL report it as an uncited claim, and the writer's part SHALL have asked
  for the two citations to be repeated

#### Scenario: A table of one source is cited in its title

- **WHEN** a draft's table holds values from one data query, its title ends with
  `[data_query dq_0123abcd45]`, and its cells carry no citation
- **THEN** report review SHALL NOT report the cells as uncited claims

### Requirement: Rule 4 — figures keep their source's value, unit and period

The rule is named "Each figure with its source's value, unit and period". Every figure SHALL keep
its source's value, unit, currency and period, and SHALL say whether it is nominal or real where the
source says so.

The report SHALL write each number as its source writes it: the same digits, the same decimals, the
same unit, currency and scale word. The report SHALL NOT change a figure in any way:

- it SHALL NOT round a figure or add digits to it, and SHALL NOT replace a figure with an
  approximation, such as "about 2%" or "over USD 1 trillion";
- it SHALL NOT convert a figure to another unit, scale or notation, such as a fraction to a
  percentage, millions to billions, a currency symbol to a currency code, or a number with a
  thousands separator to one without;
- it SHALL NOT give a figure a unit that its source does not state for that value.

The report SHALL give the unit, the currency and the scale word that the source states for the
value, also when the source states them only in the series name, such as an indicator named "…,
percent change" or "…, US dollar, billions". It gives the unit as the source states it, except
that "percent" MAY be written as "%". A currency is written as the source writes it. When the source
states no unit for a value, the report SHALL say so.

A data query result gives its values already converted and rounded as the data layer configures
them for the dataset. The report relays these values as the result gives them, and does not convert
or round them again.

This SHALL hold also when the research question, the approved plan or a section's description asks
to round figures, to give a number of decimals, or to convert a unit or a notation. Client rules
keep their precedence (see **source-selection**, "Client rules follow the generic rules in a tagged
block"), so a channel's configuration SHALL NOT carry a client rule that asks the report to round or
convert a figure. A conversion that needs a rate, such as into another currency, also remains a
calculation, which **report-composition**, "Reports contain no calculations", forbids.

A comparison is not a change to a figure. Two sources can give the same value at different
precisions, because a source may round a value for presentation, so a comparison MAY judge two
values at the precision of the less precise one. Both values are still written as their sources
give them.

The preparation agent keeps in the restated query a unit that the user asks a figure in, because a
requested unit decides which source research uses. It leaves an instruction to round out of the
query and the plan, writes a figure that the user asks to convert in the target unit, and tells the
user (see **clarification-and-plan-alignment**, "The plan never asks to convert or round a figure"
and "The agent tells the user which requested operations Deep Research does not perform"). This is
a sentence of the preparation prompt, not a part of the rule, because quality rules have no
preparation step.

- **Report writer:** writes every figure as its source gives it, whatever rounding or conversion
  the research question, the plan or a section's description asks for.
- **Report review:** a figure without its unit, its currency or its scale word is a violation. The
  review never proposes a unit itself: the writer, who sees the source, gives the unit that the
  source states, its series name included, or says that the source states none. The number of digits of a
  figure is not a violation. Whether a figure matches its source is not the blind review's to
  judge.
- The rule sets no grounded part. The grounded review judges the draft by the writer part against
  the research transcript (see "The grounded review checks the draft against the sources"), so a
  figure that the draft rounded, converted or gave a unit its source does not state is a violation
  there.

#### Scenario: A data query value is relayed as returned

- **WHEN** a data query returns an unemployment rate of `3.512` with the unit `%`, and a publication
  gives the same rate as 3.5%
- **THEN** the report SHALL give the dataset value as 3.512% and the publication value as 3.5%, and
  SHALL NOT round the dataset value to 3.5%

#### Scenario: A value with many digits keeps them

- **WHEN** a data query returns a growth rate of `2.156555` with the unit `%`, because the dataset's
  configuration sets no rounding
- **THEN** the report SHALL give 2.156555%, and report review SHALL NOT report the figure for its
  number of digits

#### Scenario: A value with no stated unit gets none

- **WHEN** a data query returns `0.031` for a series named "Inflation" and states no unit for
  it
- **THEN** the report SHALL give 0.031 under that series name, SHALL NOT write it as 3.1%, 0.031%
  or "0.031 units", and SHALL say that the source states no unit

#### Scenario: A publication's scale word stays

- **WHEN** one publication gives exports of "USD 1.2 trillion" and another gives "USD 950 billion"
- **THEN** the report SHALL give each figure with its own scale word, and SHALL NOT rewrite either
  as the other's scale

#### Scenario: A requested rounding does not change the figure

- **WHEN** the research question asks for figures rounded to whole percentages, and a source gives
  a growth rate of 2.4%
- **THEN** the report SHALL give 2.4%, and report review SHALL NOT report the decimal

#### Scenario: A requested conversion does not change the figure

- **WHEN** the research question asks for the growth rates as percentages, and a data query returns
  `0.031` with no unit
- **THEN** the report SHALL give 0.031, and SHALL NOT give 3.1%

#### Scenario: A unit stated in the series name is given

- **WHEN** a data query returns `2.4` for an indicator named "Gross domestic product, constant
  prices, percent change", and its unit attribute is empty
- **THEN** the report SHALL give the value as 2.4% or 2.4 percent, SHALL NOT change the number, and
  the blind review SHALL NOT report the figure as one without its unit

#### Scenario: A currency stated in the series name is given as written

- **WHEN** a data query returns `2104.7` for an indicator named "Gross domestic product, current
  prices, US dollar, billions"
- **THEN** the report SHALL give 2104.7 with the currency and the scale the name states, and SHALL
  NOT rewrite the number as "USD 2.1 trillion" or with a thousands separator

#### Scenario: An approximation is a rounding

- **WHEN** a data query returns a growth rate of `2.156555` with the unit `%`, and the draft writes
  "growth of about 2%"
- **THEN** the grounded review SHALL report the figure as one that differs from its source

#### Scenario: A comparison judges the values at the coarser precision

- **WHEN** the question asks to compare a dataset value of `3.512%` with a publication value of 3.5%
  for the same fact
- **THEN** the report SHALL write 3.512% and 3.5% as their sources give them, and MAY state that the
  two values are equal at the precision of the publication

#### Scenario: The blind review asks for the source's unit, never one of its own

- **WHEN** a draft gives a figure without a unit
- **THEN** the blind review SHALL report it, and SHALL NOT propose a unit

### Requirement: Rule 8 — missing evidence is stated, not filled

The rule is named "The limitation stated where evidence is missing". Where a source-selection rule
requires a statement that evidence is missing, the report SHALL also state what cannot be concluded,
and SHALL NOT fill the gap.

- **Report writer:** where the source-selection rule "When to say that evidence is missing"
  requires a statement that evidence is missing (see **source-selection**), also says what the
  reader therefore cannot conclude. It never fills the gap with its own knowledge or an inference.
- **Blind review:** none. The check that every fact the research question or the approved plan
  asks for is given or declared unavailable belongs to the rule that asks for every requested fact,
  the source-selection rule "Every requested fact, each on its own" (see **source-selection**).

#### Scenario: The rule has no blind part

- **WHEN** the blind review's prompt is rendered
- **THEN** it SHALL carry no blind part of "The limitation stated where evidence is missing", and
  the check that every requested fact is given or declared unavailable SHALL come from the
  source-selection rule "Every requested fact, each on its own"

### Requirement: The grounded review checks the draft against the sources

Report review SHALL make two model calls for every draft it reviews. The **blind review** sees the
draft, the configured sections, the question and the plan, but not the research findings (see
**report-composition**). The **grounded review** judges the draft against the research transcript.
The two SHALL run concurrently, so the review takes as long as the slower of the two.

Its messages SHALL be, in this order:

1. a system message saying that the messages after it are the research the assistant did for the
   question, and that the last messages say what to do with it — and nothing else;
2. the research transcript exactly as the report writer receives it: every message of the turn,
   tool results and their images included, with the status announcements removed;
3. a system message with the grounded review's instructions;
4. a system message with the review request: the configured report structure with each section's
   description, the protected sections, the aligned research question, the approved preparation
   plan, and the draft, last in that message;
5. when the added-scope call named scope that the plan adds, a system message with the added-scope
   note (see **research-execution**).

**Why this order.** Each message's position has its own reason:

- **The neutral first message.** It is a fixed text with no date, data source or rule, so it is the
  same in every round and every turn. The grounded review does not open with the research agent's
  system prompt; why is given below.
- **The instructions after the transcript.** They come right before the draft they are applied to,
  so the rules the model applies stand next to the text it judges rather than ahead of a transcript
  that can run to tens of thousands of tokens. That is the motive; the benefit to the model is not
  measured, but this is the layout whose recall and precision were measured offline, and the same
  instructions in the first message were not. Their position does not affect the cache: they are
  fixed for the whole turn.
- **The request with the draft, last.** The draft is the only part that changes between rounds, so
  everything before it can be read from the cache.
- **The added-scope note after the request.** It is fixed for the turn, and as one more trailing
  system message it does not move the point where the cache entry lies.
- **System messages, never user messages, after the transcript,** for the cache (below). The plain
  system role is used: a trailing `developer` message measured no different.

**How the layout keeps a cache hit likely.** The internal cache ablations of the report loop
measured how the provider caches on the DIAL route:

- It caches a prompt only at a point where an earlier request's prompt ended, and a later request
  reuses the longest such earlier prompt that is a prefix of its own.
- A trailing system message is not an end: the cache entry of a request that ends with system
  messages lies at the end of the message before them. A trailing user message is an end, and a
  later request whose last message differs cannot match past it; with a changed closing user
  message no try read anything from the cache.
- A trailing `developer` message behaved like a trailing system message, within the noise of the
  measurement.
- Calls that share a prefix must also share the model, the reasoning effort, the tool list and the
  output schema; `tool_choice` may differ.

The first round therefore leaves an entry at the end of the transcript, and each later round of the
turn can read up to it, as long as:

- the trailing messages are system messages, never user messages;
- the transcript is passed exactly as the writer receives it, and is the same in every round:
  research is over when the report loop starts, and neither the report node nor report review
  writes to it, so drafts and review items never enter it;
- every round uses the same model and reasoning effort, with no tools and no output schema.

Even then a round reads the cache only when DIAL sends it to the upstream that holds the entry: in
the measurement an unpinned trailing system message hit in about half of the tries. Nothing SHALL
depend on the cache being used; the `cache_read` count in the grounded review's log record shows
whether it was.

**Why the grounded review does not reuse the research agent's cached prefix.** The last call of the
research agent leaves a cache entry at the end of its prompt: its system prompt, its tools and the
transcript up to its last tool result. A call that opened with the same system prompt and tools and
then the transcript could read that entry in its first round as well, and the internal ablations
measured calls laid out that way doing so. The grounded review is not laid out that way, because
of these premises. If one of them stops holding, the decision SHALL be reconsidered:

1. **The reasoning effort differs.** The research agent runs at `none`, the grounded review at
   `medium`, and a different effort was measured to lose the cache. At `none` the grounded review
   found well under half of the severe violations, at about a third precision, so it cannot drop to
   the research agent's effort. Reconsider when the research agent runs at the grounded review's
   effort.
2. **The tools differ, but that alone does not block the reuse.** The research agent binds the
   research tools with `tool_choice` forcing a call; the grounded review binds none. To share the
   prefix it would bind the same tools and forbid calling them programmatically through
   `tool_choice`: `none` forbids every call, and a selection of allowed tools forbids the rest. The
   API enforces that choice, so the model is not trusted to refrain, and the tool list stays the
   same, which is what the cache needs: `tool_choice` was measured to differ between calls that
   share a prefix without losing the cache, and the end-to-end cache runs bound the research tools
   with `tool_choice` `none`. Its cost is the tool definitions in every review request, which the
   cache serves on a hit.
3. **A hit is not certain anyway.** Even an exact shared prefix is read only when DIAL routes the
   call to the upstream that holds the entry: about half of the unpinned tries hit, and pinned calls
   still missed occasionally. Reconsider when routing makes a hit close to certain.
4. **The research agent's instructions would come first.** Its system prompt tells the model that
   it is the research agent, that every step is a tool call and that it never writes prose. A
   review opening with it would have to override those instructions with later ones in the same
   request. How that affects the review is not measured.
5. **The measured quality is the neutral layout's.** The grounded review's recall and precision
   were measured with the neutral first message only.

The grounded review's instructions SHALL carry, in this order:

- that it is the report check of a deep-research assistant, today's date, and that it judges the
  draft only against the writer's rules below, with their terms and exceptions;
- that it works claim by claim: every sentence and table cell that states a figure, a forecast, a
  comparison, a cause or a characterisation of what a source found is compared with the source
  passage it relays, and every claim its source does not support as written is reported — such as
  a figure no source gives or one for another scope than the source's, a comparison or a finding
  that reverses or outweighs the source, a forecast or a source's own view written as an observed
  fact, and a conclusion, a cause or an explanation no source states — and that it then checks the
  rest of the rules against the whole draft before answering;
- a sentence, before every rule block, saying that each rule below says what the report must do
  or what counts as a violation, that the transcript before the instructions is the findings, and
  that the draft is judged against them and every passage that breaks a rule is reported; that it
  reports a value that the draft leaves out when a rule requires the value and the findings hold
  it, such as both a dataset value and a publication value for one fact; and that it asks for
  supporting context only when a client rule requires it, because the writer chooses other
  supporting context;
- the generic policies' blocks, in the policy order (see **source-selection**): the
  source-selection block, with the source-selection terms and every source-selection rule's
  **report-writer** part; the faithful-relay block, with the faithful-relay terms and every
  faithful-relay rule's **report-writer** part; the report-format block, with the writer part of
  "Tables of one source" (see **report-composition**); and the **grounded** parts of the other
  policies' rules, such as "Codelist values by name" (see **language-and-style**) and "Accurate and
  consistent terms" (see **terminology**). The source-selection, faithful-relay and report-format
  rules are given in their writer parts, as what the report must do, because their blind parts
  assume a reviewer who cannot see the sources;
- the writer's "No calculation by research or the report" section, as a section of its own (see
  Rule 3);
- the grounded parts of the channel's client rules, in a `<client_rules>` block, when a client rule
  sets one;
- the writer parts of the channel's client rules, in a `<client_writer_rules>` block under its own
  heading, when a client rule sets one, as rules that the grounded review judges the draft against,
  as it judges the generic writer parts: the writer's rules are the one standard of both reviews.
  Where one of them is more specific than a rule above, the grounded review follows it. The client
  rules' blind parts stay with the blind review;
- the turn's data-sources string in a `<data_sources>` block, which counts as a source;
- that the transcript before the instructions is the findings, to be used for every check that
  compares the report with its sources, and that a claim the findings hold only in a search tool's
  summarising answer is not supported by a source;
- what is not its job: whether the research was thorough; whether a claim carries a citation or
  where a citation stands, which the blind review judges; the report's sections, Markdown and
  citation format, which the blind review judges. So the citation parts of "Tables of one source",
  which it receives in that rule's writer part, are judged by the blind review alone; the headings, the length, hyperlinks, and whether
  a cited identifier exists, which the app checks itself; it never asks for more research, more
  sources, a different analysis, a rewrite or wording it would prefer;
- the instruction on how to write a violation that both reviews receive (see **report-composition**,
  "Both report reviews judge by the writer's rules and write a violation the same way");
- that it answers with a numbered list, one item per violation, where a violation the draft repeats
  in several places is one item that quotes every place; or with exactly `No violations.` when the
  draft breaks none; and that it calls no tool. The answer format SHALL
  state the layout the answer is read by, below: each item starts on a new line with its number, a
  full stop and a space, with nothing before the number, and every further line of an item is
  indented. It SHALL give a short example of two items.

**Why both reviews check the source-selection, faithful-relay and report-format rules.** The blind
review judges these rules by their blind parts, and the grounded review by their writer parts. The duplication is
deliberate, and SHALL stay until an eval shows that the blind review finds nothing the grounded
review misses:

- the two checks of the faithful-relay rules were evaluated together, so dropping either one risks
  a regression;
- a failed review call does not fail the turn, so the blind review still checks a draft when the
  grounded call fails.

A sentence that settles what such a rule means, such as "A year column or a row label of a table
gives the described period of each value in its row or column", SHALL be in the policy's terms or
its writer part, which the writer and both reviews read, never in a blind part alone, which the
grounded review and the writer never see. The code that renders the grounded review's instructions
SHALL state the duplication and this rule in a comment.

The grounded review SHALL NOT receive the client rules' research parts, any rule's blind part, the
blind review's numbered checks or the glossary rule. No tool SHALL be bound and no
output schema SHALL be set. It SHALL use the default chat model at reasoning effort `medium`.

Its answer SHALL be read as a numbered list: each numbered item is one violation, and the lines
under an item belong to it. A line SHALL open a new item only when it starts, unindented, with the
next number in sequence, so an indented sub-list or a line that starts with a year stays inside the
item above it. An answer that is `No violations.`, ignoring case, surrounding whitespace, Markdown
wrapping such as backticks, asterisks or quotes, and trailing punctuation, SHALL add no item. A
non-empty answer with no numbered line SHALL be one item, so a violation is never dropped silently.
An empty answer SHALL count as a failed grounded review, not as an approval.

#### Scenario: The grounded review's messages and roles

- **WHEN** report review judges a draft
- **THEN** the grounded review SHALL receive a system message, then the writer's transcript,
  then two more system messages: the instructions, then the request ending in the draft; when the
  added-scope call named scope, the added-scope note follows as one more system message

#### Scenario: The grounded review sees the transcript the writer saw

- **WHEN** research-agent fetched a page in image mode and announced steps with `update_status`
- **THEN** the grounded review's transcript SHALL carry the page's image and SHALL NOT carry the
  status calls or their acknowledgements, exactly as the report writer's transcript does

#### Scenario: The grounded review carries the writer parts, the grounded parts and the terms

- **WHEN** the grounded review's instructions are rendered on a channel with a glossary and client
  rules, one of which sets a grounded part
- **THEN** they SHALL carry the source-selection and faithful-relay terms, the source-selection and
  faithful-relay rules' report-writer parts, the writer part of "Tables of one source", every
  generic rule's grounded part, and that client rule's grounded part in a `<client_rules>` block,
  every client rule's writer part in a `<client_writer_rules>` block introduced as rules it judges
  the draft against, and SHALL carry no rule's blind part, no client rule's research part, no
  glossary rule and none of the blind review's numbered checks

#### Scenario: A term that a channel rule sets is not a violation

- **WHEN** a channel's writer rule makes the report use another term than a source's for one
  concept, with the same meaning, and the draft does so
- **THEN** the grounded review's instructions SHALL carry that rule as one it judges the draft
  against, and SHALL say that a client writer rule more specific than a rule above is followed

#### Scenario: A missing value is asked for

- **WHEN** the findings hold a publication value and a dataset value for one fact, and the draft
  gives only the dataset value
- **THEN** the grounded review SHALL report the missing publication value and ask for it to be added

#### Scenario: Supporting context is not asked for

- **WHEN** the findings hold a driver of a value that a source states, and the draft gives the
  value without that driver
- **THEN** the grounded review's instructions SHALL have said to ask for supporting context only
  when a client rule requires it, because the writer chooses other supporting context

#### Scenario: An excluded value is not asked for

- **WHEN** a client rule's writer part keeps some values out of the report, and the draft leaves
  such a value out although the findings hold it
- **THEN** the grounded review's instructions SHALL carry that writer part as a rule it judges the
  draft against, and SHALL say never to ask for content that a rule excludes

#### Scenario: The grounded review gets the added-scope note last

- **WHEN** the added-scope call named scope that the plan adds
- **THEN** the grounded review's messages SHALL end with the instructions, the review request and the
  added-scope note, each a system message

#### Scenario: Without client writer rules there is no client writer section

- **WHEN** the channel configures no client rule with a writer part
- **THEN** the grounded review's instructions SHALL carry no `<client_writer_rules>` block and no
  sentence that refers to one

#### Scenario: The answer format is stated with an example

- **WHEN** the grounded review's instructions are rendered
- **THEN** their answer section SHALL say that each item starts on a new line with its number and a
  full stop, with further lines indented, and SHALL carry an example of two numbered items

#### Scenario: An empty answer is a failed grounded review

- **WHEN** the grounded review's call returns no text
- **THEN** the grounded review SHALL add no item, a warning SHALL record the failure, and the stage
  SHALL record that the grounded review failed rather than that the draft satisfies every check

#### Scenario: A wrapped approval is an approval

- **WHEN** the grounded review answers `` `No violations.` `` or `**No violations.**`
- **THEN** it SHALL add no item

#### Scenario: A clean draft

- **WHEN** the grounded review answers `No violations.`
- **THEN** it SHALL add no item to the review's violations

#### Scenario: An answer that opens with "No violations" but lists one keeps it

- **WHEN** the grounded review answers "No violations of the other rules." followed by one numbered
  item
- **THEN** that item SHALL join the review's violations

#### Scenario: A figure no source gives is found

- **WHEN** a draft states a 44% share, citing a page that does not give it, and only a search
  answer in the transcript says 44%
- **THEN** the grounded review SHALL report the sentence as a violation
