# Spec Delta

## MODIFIED Requirements

### Requirement: Rule 2 — the report infers nothing

The rule is named "No conclusion that no source states". The report MAY summarise and compare what
the sources say, and SHALL infer nothing.

- **Research agent:** when the question asks why something happened or what it will lead to, looks
  for sources that state the cause or the effect. A movement in the data is not its own
  explanation.
- **Research review:** a cause or an effect the question asks about, with no search in the findings
  for a source that states it, is a gap. Research review never asks for a summary, a comparison or
  a conclusion.
- **Report writer:** states no causal link, forecast, extrapolated trend, implication,
  recommendation or position of an organisation that the sources do not state. A cause, a driver or
  an effect is given only as a source states it, and attributed to that source. Where the question
  asks for an explanation the sources do not give, the report says that they do not give it.
  After research stopped at a limit, the report says instead that it does not cover the
  explanation (see **research-wind-down**).
- **Report review:** a cause, a driver, an effect or a forecast stated without a citation is a
  violation. Whether a cited claim goes beyond its source is not the blind review's to judge: the
  grounded review judges it against the sources.

#### Scenario: A why-question with no stated cause

- **WHEN** the question asks why exports fell in a year, the findings hold the figures but no
  source that states a cause, and research did not stop at a limit
- **THEN** the report SHALL say that the sources do not give the cause, and SHALL NOT offer one of
  its own

#### Scenario: Research review asks for a stated cause

- **WHEN** the question asks what drove a change and the findings show no search for a source that
  states the driver
- **THEN** research review SHALL return a next step that searches for it

### Requirement: Rule 8 — missing evidence is stated, not filled

The rule is named "The limitation stated where evidence is missing". Where a source-selection rule
requires a statement that evidence is missing, the report SHALL also state what cannot be concluded,
and SHALL NOT fill the gap.

- **Report writer:** where the source-selection rule "When to say that evidence is missing"
  requires a statement that evidence is missing (see **source-selection**), also says what the
  reader therefore cannot conclude. It never fills the gap with its own knowledge or an inference.
  After research stopped at a limit, the statement that the report does not cover an item takes
  the place of that statement, and the writer also says what the reader cannot conclude (see
  **research-wind-down**).
- **Blind review:** a fact that the research question or the approved plan asks for, and that the
  draft neither answers nor declares unavailable, is a violation. A plan item that names a source is
  answered when its fact is answered, from that source or from another. A fact that a rule excludes
  from the report is the exception: leaving it out without comment is correct, and mentioning it is
  a violation of the removal rule (see **prohibited-content**). The blind review judges this
  because it sees the client rules that exclude content. For excluded content, a sentence saying
  that the report does not cover it is a violation of the removal rule (see **prohibited-content**).
  The source-selection rule "When to say that evidence is missing" makes the blind review accept a
  statement that the sources do not give an item. After research stopped at a limit, a statement
  that the report does not cover an item declares that item unavailable, and a statement that no
  source gives an item is a violation (see **research-wind-down**).

#### Scenario: An unanswered part of the question

- **WHEN** the question asks for a forecast for two regions and the draft covers one region and says
  nothing of the other
- **THEN** the blind review SHALL report the missing region as a violation

#### Scenario: An unanswered plan item

- **WHEN** the approved plan has an item on import prices, the draft neither covers it nor says
  that the sources do not give it, and research did not stop at a limit
- **THEN** the blind review SHALL report the plan item as a violation

#### Scenario: A plan item naming a source is answered from another

- **WHEN** a plan item asks to search a named publication for a 2026 forecast, the publication
  only repeats the dataset value, and the draft gives the dataset value
- **THEN** the blind review SHALL NOT report the plan item

#### Scenario: An excluded part of the question is left out

- **WHEN** the question asks for the results of named companies, a client rule excludes company
  results, and the draft leaves them out without comment
- **THEN** the blind review SHALL NOT report the omission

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
3. a system message with the grounded review's instructions, in their stop variant after research
   stopped at a limit (see **research-wind-down**);
4. a system message with the review request: the configured report structure with each section's
   description, the protected sections, the aligned research question, the approved preparation
   plan, and the draft, last.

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

- both trailing messages are system messages, never user messages;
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
  draft against the rules below and nothing else;
- that it works claim by claim: every sentence and table cell that states a figure, a forecast, a
  comparison, a cause or a characterisation of what a source found is compared with the source
  passage it relays, and every claim its source does not support as written is reported — such as
  a figure no source gives or one for another scope than the source's, a comparison or a finding
  that reverses or outweighs the source, a forecast or a source's own view written as an observed
  fact, and a conclusion, a cause or an explanation no source states — and that it then checks the
  rest of the rules against the whole draft before answering;
- a sentence, before every rule block, saying that each rule below says what the report must do
  or what counts as a violation, that the transcript before the instructions is the findings, and
  that the draft is judged against them and every passage that breaks a rule is reported; that
  when a rule asks the report to give a value or its context, such as both a dataset value and a
  publication value, and the findings hold it but the draft leaves it out, the grounded review
  reports it and asks for it to be added, unless a rule keeps that content out of the report; and
  that it never asks to add supporting context, because the writer decides which supporting
  context to include;
- the generic policies' blocks, in the policy order (see **source-selection**): the
  source-selection block, with the source-selection terms and every source-selection rule's
  **report-writer** part; the faithful-relay block, with the faithful-relay terms and every
  faithful-relay rule's **report-writer** part; and the **grounded** parts of the other policies'
  rules, such as "Codelist values by name" (see **language-and-style**) and "Accurate and
  consistent terms" (see **terminology**). The source-selection and faithful-relay rules are given
  in their writer parts, as what the report must do, because their blind parts assume a reviewer
  who cannot see the sources;
- the writer's "No calculation by research or the report" section, as a section of its own (see
  Rule 3);
- the grounded parts of the channel's client rules, in a `<client_rules>` block, when a client rule
  sets one;
- the writer parts of the channel's client rules, in a `<client_writer_rules>` block under its own
  heading, when a client rule sets one, introduced as context and not as checks: the grounded
  review does not report a passage under them unless a client check names it, uses them to know
  which content the report must leave out and which terms it must use, and never asks for content
  they keep out of the report. Where one of them is more specific than a rule above, the grounded
  review follows it: it does not report a passage that the client rule requires, and does not ask
  to remove it. This is how the grounded review can ask for a missing value without asking for
  content a client rule excludes; the client rules' blind parts, which judge exclusions, stay with
  the blind review;
- the turn's data-sources string in a `<data_sources>` block, which counts as a source;
- that the transcript before the instructions is the findings, to be used for every check that
  compares the report with its sources, and that a claim the findings hold only in a search tool's
  summarising answer is not supported by a source;
- after research stopped at a limit, the grounded review's stop instruction (see
  **research-wind-down**);
- what is not its job: whether the research was thorough; whether a claim carries a citation or
  where a citation stands, which the blind review judges; the report's sections, Markdown and
  citation format, which the blind review judges; the headings, the length, hyperlinks, and whether
  a cited identifier exists, which the app checks itself; it never asks for more research, more
  sources, a different analysis, a rewrite or wording it would prefer;
- that it answers with a numbered list, one item per violation, naming the rule it breaks, the
  passage quoted exactly, what the source says instead and what to change, where a violation the
  draft repeats in several places is one item that quotes every place; or with exactly
  `No violations.` when the draft breaks none; and that it calls no tool. The answer format SHALL
  state the layout the answer is read by, below: each item starts on a new line with its number, a
  full stop and a space, with nothing before the number, and every further line of an item is
  indented. It SHALL give a short example of two items.

**Why both reviews check the source-selection and faithful-relay rules.** The blind review judges
these rules by their blind parts, and the grounded review by their writer parts. The duplication is
deliberate, and SHALL stay until an eval shows that the blind review finds nothing the grounded
review misses:

- the two checks of the faithful-relay rules were evaluated together, so dropping either one risks
  a regression;
- the blind parts carry sentences whose only job is to stop a review from flagging a correct draft,
  such as "A year column or a row label in a table gives the described period of each value in
  it", which the grounded review does not receive;
- a failed review call does not fail the turn, so the blind review still checks a draft when the
  grounded call fails.

The grounded review lacking those guarding sentences is a known risk for the source-selection
rules, whose writer parts it newly receives: it may flag a correct draft that the blind review would
pass. The eval of this change SHALL check the grounded review's source-selection items for such
mistakes. The code that renders the grounded review's instructions SHALL state the duplication and
this risk in a comment.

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
  then two more system messages: the instructions, then the request ending in the draft

#### Scenario: The grounded review sees the transcript the writer saw

- **WHEN** research-agent fetched a page in image mode and announced steps with `update_status`
- **THEN** the grounded review's transcript SHALL carry the page's image and SHALL NOT carry the
  status calls or their acknowledgements, exactly as the report writer's transcript does

#### Scenario: The grounded review carries the writer parts, the grounded parts and the terms

- **WHEN** the grounded review's instructions are rendered on a channel with a glossary and client
  rules, one of which sets a grounded part
- **THEN** they SHALL carry the source-selection and faithful-relay terms, the source-selection and
  faithful-relay rules' report-writer parts, every generic rule's grounded part, and that client
  rule's grounded part in a `<client_rules>` block, every client rule's writer part in a
  `<client_writer_rules>` block introduced as context, and SHALL carry no rule's blind part, no
  client rule's research part, no glossary rule and none of the blind review's numbered checks

#### Scenario: A term that a channel rule sets is not a violation

- **WHEN** a channel's writer rule makes the report use another term than a source's for one
  concept, with the same meaning, and the draft does so
- **THEN** the grounded review's instructions SHALL carry that rule as context, and SHALL say that
  a client writer rule more specific than a rule above is followed, and that a passage it requires
  is not reported

#### Scenario: A missing value is asked for

- **WHEN** the findings hold a publication value and a dataset value for one fact, and the draft
  gives only the dataset value
- **THEN** the grounded review SHALL report the missing publication value and ask for it to be added

#### Scenario: Supporting context is not asked for

- **WHEN** the findings hold a driver of a value that a source states, and the draft gives the
  value without that driver
- **THEN** the grounded review's instructions SHALL have said never to ask to add supporting
  context, because the writer decides which supporting context to include

#### Scenario: An excluded value is not asked for

- **WHEN** a client rule's writer part keeps some values out of the report, and the draft leaves
  such a value out although the findings hold it
- **THEN** the grounded review's instructions SHALL carry that writer part as context and SHALL say
  never to ask for content it keeps out of the report

#### Scenario: Without client writer rules there is no context section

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

### Requirement: Rule 9 — qualifying context stands next to its value

The rule is named "Qualifying context next to its value". It SHALL have a report-writer part only.
The grounded review judges it against that part, and the blind review's prompt SHALL carry no part
of it.

- **Report writer:**
  - For each value the report gives, gives the qualifying context that its source states. The
    writer keeps it short, and keeps its figures and conditions exact. It leaves out the
    qualifying context of values that the report does not give.
  - Gives the qualifying context of a value in the same sentence or table row as the value. When
    the same qualifying context applies to every row of a table, it MAY give it one time, in the
    table title or in a note under the table. It never gives qualifying context in a separate
    section, bullet or paragraph.
  - Does not define a measure that the query names. The exception is a query or an approved plan
    that asks for the measure's definition or methodology. Then the writer gives only what the
    sources say about it, and says so when no source gives it. After research stopped at a limit,
    it says instead that the report does not cover the definition (see **research-wind-down**).
  - Does not apply the methodology of one source to a value from a different source. The exception
    is a first source that says that its methodology applies to that value.

#### Scenario: Qualifying context stands in the value's sentence

- **WHEN** a source gives a growth forecast of 2.1% "assuming no further tariff increases"
- **THEN** the writer SHALL give the condition in the sentence that gives 2.1%, and SHALL NOT give
  it in a separate paragraph

#### Scenario: A measure that the query names is not defined

- **WHEN** the query asks for the current account balance and does not ask what it is
- **THEN** the writer SHALL NOT explain what the current account balance is

#### Scenario: One source's methodology is not applied to another source's value

- **WHEN** a publication describes how it adjusts its own series, and the report gives a value from
  the dataset IMF:WEO
- **THEN** the writer SHALL NOT describe the IMF:WEO value with the publication's methodology

#### Scenario: The blind review carries no part of the rule

- **WHEN** the blind review's system prompt is rendered
- **THEN** it SHALL NOT carry the rule "Qualifying context next to its value"

### Requirement: The prompt text agrees with the faithful-relay rules

The text the prompts already carry SHALL NOT contradict the faithful-relay rules:

- **Report writer.** Its citations section SHALL NOT allow a sentence flagged as the writer's own
  synthesis or inference: an uncitable sentence stays only where rule 1, "Facts only from the
  sources", allows it, and the section SHALL refer to rule 1 by its name rather than restate its
  exemptions. Its "never include" list SHALL NOT ask it to say when a statement is its own
  inference. Its rules that outrank the request SHALL include, after "No calculation by research or
  the report" of **report-composition**, the rules that exclude content and the source-selection
  prohibitions, two faithful-relay rules, each named in the list: inferring nothing ("No conclusion
  that no source states"), and keeping every figure as its source gives it, with no rounding and no
  conversion ("Each figure with its source's value, unit and period"). A section's description,
  default or configured, SHALL NOT override "No calculation by research or the report" or these two
  rules: where a description asks for implications, recommendations, a computed figure, a rounding
  or a conversion, the rules win and the rest of the description still applies.
- **Report review.** Its section-content check SHALL accept uncited text only where rule 1's check
  accepts it, referring to that check rather than restating it, and SHALL NOT accept text flagged as
  the report's own inference.
- **Research review.** Its prompt SHALL say that the report writer does summaries and comparisons,
  and that a next step never asks for one; that nobody calculates is owned by
  **research-execution**, "Research looks for a stated figure rather than planning to compute one".
  Its gap for a figure, date or entity seen only in a search summary SHALL cover a finding and a
  characterisation too, and SHALL accept a chunk returned word for word as well as a page read.
- **Research agent.** Its tools guidance SHALL say that the search tool answers with summaries a
  model writes, which can change, distort or invent a value, a sum or a characterisation that no
  page states, so a summary is a pointer and not evidence; that the pages it points at are read,
  and every value and finding is taken from what was read; and that the retrieval tool's chunks,
  which quote the documents word for word, are evidence.

#### Scenario: No step is told it may infer

- **WHEN** the prompts of a research turn are rendered
- **THEN** no prompt SHALL carry text allowing the report's own inference or synthesis, and
  research review's prompt SHALL NOT say that the writer does calculations

#### Scenario: A configured section asking for implications

- **WHEN** a channel configures a section "Implications" whose description asks what the findings
  imply for the next year, no source states an implication, and research did not stop at a limit
- **THEN** the writer SHALL say in that section that the sources do not state one, and SHALL NOT
  infer one

#### Scenario: The research agent is told why a summary is not evidence

- **WHEN** the research agent's system prompt is rendered
- **THEN** its tools guidance SHALL say that a search summary can change, distort or invent a
  figure, and that every figure is taken from a page that was read

#### Scenario: The outrank list names the faithful-relay rules

- **WHEN** the writer's system prompt is rendered
- **THEN** its list of rules that outrank the request SHALL name "No conclusion that no source
  states" and "Each figure with its source's value, unit and period", and SHALL NOT say that the
  latter allows any change to a figure

#### Scenario: No prompt allows a rounding or a conversion

- **WHEN** the prompts of a research turn are rendered
- **THEN** no prompt SHALL carry text that allows the report to round a figure or to write it in
  another unit, scale or notation, apart from writing "percent" as "%"
