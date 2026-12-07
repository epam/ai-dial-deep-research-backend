# Design

## Context

See proposal.md, "Why". The facts that shape the approach:

- Research-agent is a `create_agent` loop, and one iteration of it runs until the model calls
  `finish_iteration`. Only the step budget (`max_research_graph_steps`, default 500 super-steps per
  graph run) bounds one iteration, so a single iteration can fill the context window by itself. A
  check between iterations alone is too late.
- The graph routers are pure functions over the state and cannot write to it. A node or a
  middleware has to record a stop.
- Every research call uses the same model deployment, `LLMModelConfig().deployment`. Research-agent
  runs at the default reasoning effort, and research-review, the report call and both reviews run
  at `medium`. So one context window applies to every call of the run.
- The report call receives the transcript without research-agent's system prompt and tool schemas,
  and adds its own system prompt, the report request and, on a revision, the draft and the
  instruction. Measured with `o200k_base` on the generic default prompts (no client rules, empty
  data sources), research-agent's system prompt is about 8k tokens plus the tool schemas. The
  writer's system prompt is about 12–13k tokens, and the grounded review's instructions are about
  9k. A draft at the default 2,750-word ceiling is about 4k tokens (an estimate from words, not
  measured). Client rules and the data-sources string add to both sides.
- The installed libraries already have the parts the design needs. These were checked in
  `.venv/`:
  - `langchain` 1.3: a `before_model` hook can return `{"jump_to": "end"}` when it is declared
    with `@hook_config(can_jump_to=["end"])`. The same return value can carry state updates such
    as `messages`. `ModelCallLimitMiddleware` ends an agent this way, and returns a message with
    the jump.
  - `langchain_core` 1.4: `count_tokens_approximately` counts about four characters per token and
    gives each image block a fixed cost.
  - `aidial_client` 0.14: `AsyncDial.model.get(name)` calls `GET openai/models/{name}` and
    returns `ModelInfo.limits`. This holds `max_total_tokens`, or `max_prompt_tokens` and
    `max_completion_tokens`.
  - `messages_to_dict` keeps an `AIMessage`'s `usage_metadata`, so a resumed transcript still
    carries each call's provider count. A probe confirmed this.
  - Citation annotations target HTML marker tags (`AnnotationTarget.selector`), not text
    offsets, so text put before the report moves no pill.

## Goals / Non-Goals

**Goals:**

- A research run does not fail because research filled the context window, as long as DIAL Core
  reports the model's limit and no single tool batch is larger than the margin. Research runs for
  no more than about `max_research_minutes`, as long as each tool batch returns.
- A run that never reaches a limit sends the same prompts and delivers the same report as today.

**Non-Goals:**

- Warning research-agent that a limit is near, so that it can finish its plan first. The stop is a
  safety net. Evals can show later whether a warning would improve the reports.
- Limiting the report loop by time. `max_report_versions` already bounds the report loop, and the
  user chose to apply the time limit to research only.
- Detecting or rejecting a broad query in preparation. GitHub issue #134 records why both options
  were rejected.
- Shortening a single tool result that is larger than the margin.
- Changing the hand-off at the iteration cap. On the last permitted iteration, research-agent
  finishes its plan, so the items that the report says are missing were searched for, and Source
  selection, rule 10 "When to say that evidence is missing" stays correct there.
- Counting the time of a failed run toward its resumed run.
- Winding down when an iteration reaches `max_research_graph_steps`. An iteration that reaches the
  step budget before either limit still fails the turn, and its snapshot is not resumed. The step
  budget is the safety stop for research that does not finish on its own, and the user chose to keep
  this change to the time and the context limits.
- Bounding a single tool call in time. A tool call whose response never arrives keeps the
  iteration waiting, and no limit check runs during that wait (see Risks).
- Correcting the research-execution statements that `max_research_iterations` defaults to 10, and
  the super-step count derived from them. The code and **application-config-schema** give 5. This
  drift exists before this change, and the change copies those sentences unchanged.

## Decisions

### 1. Check before every research-agent model call, in research-agent's `before_model` hook

Research-agent's image budget and the limit check run in one `before_model` hook. A
`ResearchLimitsMiddleware` takes the place of `ImageBudgetMiddleware` on research-agent. It applies
the image budget with the same code, and then checks both limits over the messages after the
substitution, so the size it estimates is the size of the request that would be sent. When a limit
is reached, it returns `{"jump_to": "end"}`, together with the substituted messages when there are
any. The agent loop ends before the model call, so every tool call in the transcript already has
its result. The research-review node runs the same check first, before it opens its activity
stage, because a step with nothing to do opens no stage (**dial-agent-with-mcp**, "Research progress
surfaced as one open activity stage"). On a stop, it returns the stop and makes no call. The other
agents keep `ImageBudgetMiddleware`.

The check shares the image budget's hook because `create_agent` makes each `before_model` hook a
node of its own in the agent loop, and each node run is one super-step of
`max_research_graph_steps`. A probe with a fake tool-calling model and a step budget of 500 made
167 model calls with one hook and 125 with two. A second hook would therefore cut the model calls
that the budget allows in one iteration by a quarter, also on runs that never reach a limit.

Alternatives:

- A second `before_model` middleware after `ImageBudgetMiddleware`. Rejected: it adds one
  super-step to every research-agent model call, as the probe above shows.
- A second hook, with the default of `max_research_graph_steps` raised by a third. Rejected: a
  channel that sets its own step budget would still lose a quarter of its model calls.
- Check only in the routers, between iterations. Rejected: one iteration can fill the window.
- End the iteration from `wrap_model_call` with a synthetic `AIMessage` that has no tool calls.
  Rejected: the report call would read an invented message in the transcript.
- Raise an exception from the middleware and catch it in the node. Rejected: the agent's latest
  messages are lost unless the exception carries them, and a raise is a failure path that the
  error handling and the snapshot code would have to tell apart from a real failure.

### 2. Record the stop in the graph state, from a per-turn `ResearchLimits` object

The runner builds one `ResearchLimits` per research run: the deadline (monotonic clock, set when
the graph starts), the token limit (`floor(fraction × window)`, or none) and the first stop
recorded. The middleware and the research-review node record the stop there. The research-agent
node copies it into the new `research_stopped_by` channel when the agent returns, and the
research-review node writes the channel directly. Both research routers read the channel first.
The report node, the review node and the delivery read only the channel.

The clock is never read again after a stop is recorded. A report written after a run that finished
at 59 minutes therefore never counts as stopped, although the report loop ends after 60 minutes.

Alternative: add the field to the agent's state through the middleware's `state_schema`, and read
it from the agent's output. This was not chosen, because it depends on how `create_agent` merges a
middleware's schema into its output. The per-turn object is the pattern `CitationLookups` already
uses.

### 3. Estimate the next call from the provider's count plus the new messages

The size of the next call is the `input_tokens + output_tokens` of the latest `AIMessage` in the
transcript that carries `usage_metadata`, plus `count_tokens_approximately` over the messages after
it. The provider's count is exact for everything up to that call. Only the newest tool results are
approximated, and these are the ones that arrive between the check and the call. Images among them
are counted at a fixed cost per image, not at the default of `count_tokens_approximately` (85
tokens, the low-resolution cost). A probe on the local stack measured one image block for the
research model at about 700 tokens for a square image, about 1,000 for a page-sized one and up to
about 1,800 for a wide one (about 2.5:1), so the estimate counts 1,800 tokens per image, the largest
measured cost rounded up. When no message carries a count, as on a resumed transcript
written without counts, the estimate approximates the whole request: the system prompt and the
tool schemas, which the middleware receives when the agent is built, and the messages. A count of
0 input tokens is no count, because `langchain_openai` sets `input_tokens` to 0 when the response
gives no `prompt_tokens`.

`langchain_openai` reads `input_tokens` from `prompt_tokens` and reports the cached tokens only as
a detail (`input_token_details.cache_read`). A probe on the local stack showed that the research
model's `input_tokens` includes the system prompt and the tool schemas, and that a repeated request
served from the prompt cache reports the same `input_tokens` as the first, with nearly all of it as
`cache_read`.

Alternatives:

- Count the whole transcript with `tiktoken` before every call. Rejected: the encoding of every
  configured model is not known, images cannot be counted this way, and the count would run over
  hundreds of thousands of tokens on every step.
- Use only the latest call's count. Rejected: a batch of large tool results arrives after that
  count, and that batch is what overflows the window.
- Take the larger of this estimate and an approximate count of the whole request, as a floor
  against a provider count that is too low. Not chosen: the approximate count is low for JSON, so
  the floor helps only when the provider count is far off. Task 1.1 checks the provider count on
  the configured route, and the time limit still bounds the run.

### 4. Read the context window from DIAL Core once per run

`ResearchRunner.run` receives the turn's `AsyncDial`. Before the graph starts, it calls
`dial.model.get(<deployment id>)` at the same time as it loads the MCP tools. The window is
`limits.max_prompt_tokens` when it is set, because it bounds the input, and
`limits.max_total_tokens` otherwise. A missing `limits`, a missing value or any exception gives no
window. The context check is then off, one WARNING names the failure kind, and the time check
still runs. The user chose this source, and it follows constitution principle 8 "Each component
owns its concern": DIAL Core owns the model's configuration. The containment follows principle 9
"Failures stay contained".

Alternatives:

- An env var with the window size, as the only source or as a fallback. The user chose DIAL Core
  alone, so that the window has one owner.
- A table of windows in `LLMModelsEnum`. Rejected: an env var can map the deployment id to another
  model, so the table could describe a model that the run does not use.

### 5. A fraction of the window, per channel, with a default of 0.75

The fraction is the margin that GitHub issue #134 agreed on, and 0.75 is the middle of the
suggested 70–80%. On a 1M-token window, the margin is about 250k tokens. An estimate from the
measured prompt sizes, before client rules, is that the largest report call (a revision) needs about
10k tokens more input than the research-agent call it follows. The output and reasoning tokens come
on top of this when the window is a total limit. The margin also
absorbs the overshoot of the last tool batch and the error of the estimate. On a 200k-token window,
the margin is about 50k, so a channel on a small model may need a lower fraction.

The fraction is an application property, as are the time limit and the note. This follows the test
in `settings.py`: the values vary per client on the same infrastructure, because the report
prompts' size depends on the channel's client rules and report structure. `max_research_iterations`
is an application property for the same reason. No env var is added.

Alternative: compute an absolute reserve from the rendered report prompts and the word ceiling.
This is more precise on small windows, but it is not what the issue agreed on. It also has to
estimate the reasoning tokens, which are not known in advance. It can replace the fraction later
without changing the stop's behavior.

### 6. The stop instructions replace one statement, in stop variants of the system prompts

After a stop, the writer's stop instruction replaces one statement. Where a rule tells the writer
to say that no source gives an item, the report says instead that it does not cover the item. Six
generic rules give such an instruction:

- Source selection, rule 9 "Nearest matches when no exact match exists", for an exact match;
- Source selection, rule 10 "When to say that evidence is missing";
- Faithful relay, rule 2 "No conclusion that no source states", for an explanation;
- Faithful relay, rule 9 "Qualifying context next to its value", for a definition that the query
  asks for;
- "No calculation by research or the report", for a computed figure;
- the Removal rule, which repeats rule 10 and the calculation rule.

One broad replacement covers all of them, so a rule that gains such an instruction later is covered
too (constitution principle 4 "Broad rules first"). After a stop, "does not cover" is never false,
and "no source gives" can be (principle 1 "Correctness first"). The replacement covers only a
statement about all the sources together. A statement of what a retrieved source states or does not
state keeps its wording, such as a source that states no unit, or the publications that gave no
value in two searches, because research did make that search. The instruction names each generic
rule, so the writer never has to choose between two instructions (the **source-selection**
requirement "The rules and the existing prompt text do not contradict each other"). The instruction
has nothing substituted into it, so it cannot name the channel's own rules or the section
descriptions. It says that the replacement applies to them too.

Two cases keep their own statement, because that statement stays true after a stop:

- Content that a rule excludes stays unmentioned (the Removal rule). A "does not cover" sentence
  about it is still a violation.
- Evidence that a failed tool could not retrieve is stated as not retrieved (**report-composition**,
  "Reports carry no meta-annotations about the research process").

The "does not cover" statement still triggers Faithful relay, rule 8 "The limitation stated where
evidence is missing", so the report also says what the reader cannot conclude. The report request
still asks for every item of the approved plan, so the writer's instruction says that a "does not
cover" statement answers the request for that item.

Each review gets its own stop instruction, because the two reviews carry different rules. Each
instruction names only rules that its review carries, so that it does not bring back a rule that its
review must not carry:

- The blind review's instruction names the rules whose blind parts accept "no source gives": Source
  selection, rule 10, Faithful relay, rule 8, and the Removal rule. It also makes two statements
  violations: "does not cover" about excluded content, and a statement of why research stopped. The
  blind review is the one that judges exclusions and the ban on notes about the research process.
- The grounded review's instruction names the rules whose writer parts its instructions carry and
  that ask for "no source gives" or, as Faithful relay, rule 8 does, build on it: Source selection,
  rules 9 and 10, Faithful relay, rules 2, 8 and 9, and the "No calculation by research or the
  report" section. It does not mention the Removal rule,
  which the grounded review does not carry.

Each instruction accepts "does not cover" in place of "no source gives", and makes "no source gives"
a violation. The blind review can therefore reject "no source gives" without seeing the findings.
The grounded review still asks for a value that the findings hold, also when the draft says that
the report does not cover it.

The stop instructions go into stop variants of three texts: the writer's system prompt, the blind
review's system prompt, and the grounded review's instructions. Each base text has a sentence that
a stop makes false:

- the writer's system prompt says "The research is complete.";
- both reviews say that "evidence coverage was judged elsewhere";
- the blind review checks "exactly these" checks, and finds "violations of the checks above, and
  nothing else", so a check that arrives later in the request is outside its checklist.

Each variant replaces these sentences. The blind review's variant puts its stop instruction among
its checks, and the grounded review's variant puts its instruction among its rules, before what is
not its job, because both reviews judge only the checks or rules that they list. The node selects
the variant from `research_stopped_by`. The writer's system prompt and the grounded review's
instructions are rendered when the graph is built (`make_report_node`, `make_report_review_node`),
so both variants are rendered there. The blind review's system prompt is rendered on every review
call, so that call passes the stop. The stop is known before the report loop starts and does not
change during it, so a run never mixes the two variants. Each call's prefix therefore stays
byte-identical across the drafts and rounds of a run. The report request and the review request are
the same as on a run that did not stop. A run that did not stop uses the base texts, as today.

Both instructions are plain instruction text, not XML-wrapped, because nothing is substituted into
them. They are written in Simplified Technical English (ASD-STE100).

Alternatives:

- A duty to say "does not cover" for every requested item that the findings do not give, with one
  exception for each rule that conflicts. Rejected: the prompt carries more rules, and a rule that
  gains a "no source gives" instruction later conflicts again.
- Keep "the sources do not give" for a computed figure, because "No calculation by research or the
  report" has the highest priority of all the rules. Rejected: that priority is about computing
  nothing, which the replacement keeps. The statement about the sources can be false after a stop.
- Put the stop instructions in the report request and the review request, and have each one quote
  and override the sentences it contradicts. Rejected: the sentences that a stop makes false, such
  as "The research is complete.", would stay in the system prompts. A check in the review request
  is also outside the blind review's closed list of checks.
- Reword the base system prompts for every run so that no sentence contradicts a stop. Rejected:
  runs that reach no limit would get changed prompts, against the second goal.

### 7. The note is the app's, put at the top after the citation step

The runner's delivery puts `research_stopped_note` before the text that the citation step
produced: `f"{note}\n\n{text}"`. The separator rule (`content_already_streamed`) then applies to
the combined text as it applies to the report today. The note is outside every draft, so neither
review judges it, and the ban on notes about the research process does not apply to it. The user
chose a note from the app and the writer's statements together. The note tells every reader that
the research stopped, whatever the model writes. The writer's statements say which items are not
covered.

The note carries no hyperlink, because the delivery step guarantees that the delivered text has
none and the note is not passed through that step. A note with a hyperlink fails the validation of
the application properties, with the hyperlink detection that the delivery step uses.

The note is the one text of the app's own in the content besides the report. The delivery
requirements say so: **report-citations** "A citation step runs on the settled report before
delivery", **report-composition** "A review ↔ revise loop enforces the report rules before
delivery" and **dial-agent-with-mcp** "Assistant message content contains only model text".

### 8. The stage and the log record come from the node that ends research on the stop

The middleware only records the stop, with its measured value and limit, in `ResearchLimits`. It
cannot log the iteration number, because the agent receives only its messages. When the agent
returns with a recorded stop, the research-agent node copies the stop into the channel, calls a new
`emit_research_stopped` callback and logs the (7b) INFO record with its iteration number. The agent
returns as soon as the hook jumps to the end, so the stage still appears at the moment of the stop.
The research-review node does the same for a stop that it detects. The runner renders the callback
as a `[RESEARCH STOPPED]` debug stage with `emit_debug_stage`. The stage comes before the report's
activity stage. A stop takes precedence over the iteration cap in `route_after_research_agent`, so
a stop on the last permitted iteration emits neither the exhausted-budget stage nor the (7a)
record.

### 9. The snapshot field is added with a default

`ResearchState` and `ResearchSnapshot` gain `research_stopped_by: Literal["time", "context"] |
None`. In the snapshot, the default is `None`. `SNAPSHOT_VERSION` stays 1, because its docstring
keeps the version when the only change is a new field with a default. `build_initial_state` seeds
the channel with `None`, and `build_resumed_state` reads it from the snapshot.

## Risks / Trade-offs

- [The estimate counts about four characters per token, which is low for JSON and non-English
  text] → The provider's exact count covers everything up to the latest call. Only the newest
  batch is approximated, and the margin absorbs the error.
- [On some model route, the provider's `input_tokens` omits part of the prompt, such as the cached
  tokens] → The estimate is then far too low, and the context check never fires, with no WARNING.
  Task 1.1 checks a cache hit on the configured route. A deployment id that its env var maps to
  another model needs the same check. The time limit still bounds the run.
- [A single tool batch larger than the margin still overflows the report call, and the turn fails
  as it does today] → On a 1M-token window, the margin is about 250k tokens. This is a known
  limitation (see Non-Goals).
- [DIAL Core reports no limit for the model, so the context check is off] → One WARNING per run
  shows it, and the time limit still bounds the run. The migration plan checks the configuration.
- [A tool call whose response stream falls silent never returns: `mcp` 1.x logs the read timeout and
  keeps waiting (`app/mcp_tools.py`)] → The time check never runs, and the run waits as it does
  today. Accepted: bounding a single tool call is a Non-Goal.
- [The time check runs only before model calls, so a stop comes late by up to one tool batch and
  one research-review call] → This is acceptable for a limit of an hour. Interrupting a tool call
  would lose its result.
- [After a stop, the plans that the writer receives can include next steps that a research review
  returned and that the stopped iteration did not carry out] → The writer's instruction says that
  research stopped before it finished. The report says that it does not cover an item where it would
  otherwise say that the sources do not give it.
- [After a stop, the report is less informative for an item that research searched for and did not
  find: "the report does not cover it" instead of "no source gives it"] → The statement is never
  false, and correctness comes first (constitution principle 1 "Correctness first"). The writer
  cannot reliably tell a searched item from an item that research never reached.
- [An iteration reaches `max_research_graph_steps` before either limit, and the turn fails as it
  does today] → At the default budget of 500, one iteration allows about 167 model calls. A channel
  whose runs reach the budget can raise `max_research_graph_steps` (see Non-Goals).
- [After a stop, the report gives a value as the latest in one kind of source while research had not
  yet searched the other kind for a later value (Source selection, rule 3 "The latest value in each
  kind of source")] → Accepted. The note tells the reader that the report may not cover the whole
  request.
- [The default fraction may leave too little margin on a small window] → A channel can lower
  `max_research_context_fraction`.

## Migration Plan

- No data migration. A snapshot without `research_stopped_by` reads as one whose research did not
  stop. An older release ignores the new field (`ResearchSnapshot` uses `extra="ignore"`), so a
  rollback reads new records.
- Before rollout, check that DIAL Core sets `limits` for the research model in each environment.
  The WARNING marks every run that has no context check.
- The new properties have defaults, so no channel configuration has to change.

## Open Questions

- The exact wording of the default `research_stopped_note`. The wording does not change the specs.
