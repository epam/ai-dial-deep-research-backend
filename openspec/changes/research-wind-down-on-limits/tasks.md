# Tasks

## 1. Probes the estimate depends on

Probe output is scratch work: write scripts and their output under `$TMPDIR`, and write only
approximate, generic results into the repository.

- [ ] 1.1 Check that the provider's `usage_metadata.input_tokens` for a research-model call includes
  the system prompt, the tool schemas and the cached tokens. On the local stack, send the same
  messages with and without a large tool schema and compare the two counts. Then send one request
  twice and compare the second call's `input_tokens` with its `input_token_details.cache_read`.
  Record the result in one sentence in design.md, decision 3. Done when the sentence states what was
  observed.
- [ ] 1.2 Measure the token cost of one image block for the research model: send one request with an
  image result and one without it, and compare `input_tokens`. Choose the fixed per-image cost for
  the estimate from the result, rounded up. Done when design.md, decision 3, gives the approximate
  value and says that a probe measured it.

## 2. Configuration

- [ ] 2.1 Add `max_research_minutes` (int, `ge=1`, default 60), `max_research_context_fraction`
  (float, `gt=0`, `lt=1`, default 0.75) and `research_stopped_note` (str, `min_length=1`, an English
  default saying that the research stopped at a limit and that the report may not cover the whole
  request) to `ApplicationProperties`. Reject a `research_stopped_note` that carries a hyperlink,
  with `find_hyperlinks` from `app/research/citations.py`; check that the import adds no import
  cycle. Each `Field(description=...)` tells a channel owner what the value does and when to change
  it. Add tests to `tests/test_app_properties.py` for the defaults, the bounds and a note with a URL.
  Run `make format` to regenerate `docs/generated-app-schema.json`. Done when `make lint` reports no
  schema drift and `dial_conf/core/applications-template.json` is unchanged, with its test passing.

## 3. Limits and the context window

- [ ] 3.1 Add `app/research/limits.py` with `ResearchLimits`: the deadline, the context window, the
  token limit, and the first stop with its measured value and limit. Add the estimate of
  research-agent's next call (design.md, decision 3) and one check for both limits that later stops
  cannot overwrite. Add unit tests for these cases: the latest call's count plus the later messages,
  a transcript with no count, a count of 0 input tokens read as no count, the per-image cost, the
  time check with an injected clock, no context check without a window, and the first stop winning.
- [ ] 3.2 Add the read of the model's limits from DIAL Core: `AsyncDial.model.get(<deployment id>)`,
  then `max_prompt_tokens`, else `max_total_tokens`, else no window. A missing limit and a failed
  request each log one WARNING that names the failure kind. Add tests with a fake client for the
  prompt limit, the total limit only, no limit, and a raised exception. Each test asserts the window,
  exactly one WARNING where one is due, and no ERROR.
- [ ] 3.3 Pass the turn's `AsyncDial` from `completion.py` to `ResearchRunner.run`. Read the window at
  the same time as `load_mcp_tools`, and set the deadline when the graph starts. A resumed run sets
  its own deadline. Done when a runner test shows that a failed read still runs the graph with the
  time check only.

## 4. The graph

- [ ] 4.1 Add the `research_stopped_by` channel (`"time"`, `"context"` or `None`) to `ResearchState`,
  `build_initial_state` and `build_resumed_state`. Add the field to `ResearchSnapshot` with the
  default `None`, and keep `SNAPSHOT_VERSION` at 1. Add tests to `tests/test_research_record.py` and
  `tests/test_research_resume.py`: a stop round-trips through a snapshot, and a record without the
  field reads as not stopped and is not discarded.
- [ ] 4.2 Add `ResearchLimitsMiddleware` to research-agent in place of `ImageBudgetMiddleware`; the
  other agents keep `ImageBudgetMiddleware`. Its one `before_model` hook, declared with
  `@hook_config(can_jump_to=["end"])`, applies the image budget with the same code and then checks
  the limits over the substituted messages. On a stop, it records the stop in `ResearchLimits` and
  returns `{"jump_to": "end"}` with any substituted messages. When the agent returns with a recorded
  stop, the research-agent node copies the stop into the channel, calls the stop emitter and logs the
  (7b) INFO record with its iteration number. Add tests to `tests/test_research_agent_node.py` with a
  fake model:
  - a stop after a tool batch keeps every tool result, makes no further model call, sets the
    channel, emits the stage once and logs (7b) once;
  - a run below both limits makes the same calls as today;
  - under the same `recursion_limit`, an iteration below both limits makes as many model calls as
    with `ImageBudgetMiddleware` alone;
  - the image budget still substitutes on research-agent, and the existing image-budget tests pass.
- [ ] 4.3 The research-review node checks the limits first, before it opens its activity stage. On a
  stop, it writes the channel, calls the stop emitter, logs (7b), makes no model call and opens no
  activity stage. Both research routers read the channel first. A stop on the last permitted
  iteration emits neither the exhausted-budget stage nor the (7a) record. Add tests to
  `tests/test_research_routing.py` and `tests/test_research_review_stage.py` for a stop inside an
  iteration, a stop at research-review, a stop on the last iteration, a stop with a cap of one, and
  a run with no stop.
- [ ] 4.4 Update `docs/architecture.md`: the routing sentence, the mermaid diagram (the middleware's
  exit from research-agent and the stop edges to the report), and the state table row for
  `research_stopped_by`. Also update the paragraph on how a research-agent iteration ends, with its
  spec quote, and the Research-review, Iteration cap, Report node, Debug stages, Activity stage and
  Step budget bullets. Add a bullet for the two research limits with a link to the
  research-wind-down spec. Done when the diagram renders, the routing sentence matches the
  research-execution requirement "Research runs as a deterministic graph launched after plan
  approval", and the quote matches the research-execution requirement "Researcher investigates with
  forced tool choice and a finish_iteration sentinel".

## 5. The report after a stop

- [ ] 5.1 Add the stop variant of the writer's system prompt in `prompts.py`. It replaces "The
  research is complete." with a sentence that research stopped before it finished, and carries the
  writer's stop instruction as research-wind-down specifies it. `make_report_node` renders both
  variants when the graph is built and selects one by `research_stopped_by`. Write the new text as
  triple-quoted strings in Simplified Technical English (ASD-STE100). Add prompt tests:
  - the stop variant does not say that the research is complete;
  - the first draft and a revision of a stopped run use the same system prompt;
  - a run with no stop renders today's prompt unchanged, and the report request is the same in both
    cases;
  - the instruction names each generic rule whose writer part tells the writer to say that no
    source gives an item;
  - no limit name, elapsed time or token count appears in the text.
- [ ] 5.2 Add the stop variants of the blind review's system prompt and the grounded review's
  instructions in `prompts.py`. Each replaces "evidence coverage was judged elsewhere" and carries
  that review's own stop instruction: the blind review's among its checks, the grounded review's
  among its rules, before what is not its job. `render_blind_review_system_prompt` receives the
  stop on every call. `make_report_review_node` renders both variants of the grounded instructions
  when the graph is built and selects one by `research_stopped_by`. Add prompt tests:
  - a stopped run uses both variants in every review round, and a run with no stop uses today's
    texts;
  - the review request is the same with and without a stop;
  - the blind instruction does not name "Qualifying context next to its value", and the grounded
    instruction does not mention the Removal rule;
  - each instruction says that a statement about one retrieved source is not a "no source gives"
    statement.
- [ ] 5.3 Put `research_stopped_note` before the delivered text after the citation step, separated by
  a blank line, in the runner's delivery. Add tests to `tests/test_report_delivery.py`: a stopped
  run's content starts with the note; the separator rule when preparation streamed text; no note on
  a complete run; every annotation still claims its marker tag; the citation step does not process
  the note.
- [ ] 5.4 Add the `[RESEARCH STOPPED]` stage formatter to `utils/dial_stages.py` and emit it through
  `emit_debug_stage`. Add tests to `tests/test_dial_stages.py` and `tests/test_debug_stages.py`: the
  title names the limit; the body gives the measured value, the limit and, for a context stop, the
  window; the stage is absent when `SHOW_DEBUG_STAGES` is false, and the note is still delivered.

## 6. Integration

- [ ] 6.1 Run `make format`, `make lint` and `make test`. Done when all three pass.
- [ ] 6.2 On the local stack, run one research turn with `max_research_minutes` 1 and one with a
  small `max_research_context_fraction` in a local channel, through `scripts/send_conversation.py`,
  with the conversation files under `$TMPDIR`. Done when each turn delivers a report that starts
  with the note, the `[RESEARCH STOPPED]` stage shows the right limit, the logs carry the (7b)
  record, and no turn fails.
- [ ] 6.3 Tell the eval owner that the eval needs to cover a run that stops at each limit, and the
  report that such a run delivers.

## Workflow follow-up

- Before each commit, run the `pre-commit-safety-check` subagent on the staged changes.
- Sync the delta specs with `openspec-sync-specs` and archive the change with
  `openspec-archive-change` once it is implemented and verified.
