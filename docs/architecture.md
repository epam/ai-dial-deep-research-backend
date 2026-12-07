# How Deep Research works

Diagrams of the current runtime flow: the preparation flow, which spans several turns, and the
research graph, which runs autonomously inside one turn, though a run that fails can be resumed in
a later one. **Turn** here means a DIAL turn between
the user and the assistant: one chat completion request carrying the user's new message, and the
assistant reply streamed back for it. The app keeps nothing between turns, rebuilding each one from
the request it arrives in.

The [OpenSpec specs](../openspec/specs) are the authority on the behaviour. This page is a map:
each section links the specs that own its requirements and quotes only short excerpts from them, so
when a spec changes the diagram points at the new wording instead of restating stale rules.

- [Data-sources fetch](#data-sources-fetch)
- [Preparation flow](#preparation-flow)
- [When a turn fails](#when-a-turn-fails)
- [Research graph](#research-graph)

## Data-sources fetch

Specs: [data-sources-discovery](../openspec/specs/data-sources-discovery/spec.md).
Code: `app/data_sources.py`, `app/glossary.py`, `app/document_stats.py`,
`app/data_source_calls.py`, `app/completion.py`.

Every turn on a channel with a `statgpt` server, or with a `generic_rag` server that sets
`document_stats`, starts with one fetch of what those servers report, before the preparation
agent's first model call. A conversation that already handed off to research is refused before it.
The fetch has up to three parts, run concurrently:

- **the datasets**, on a channel with a `statgpt` server: the list-datasets tool's answer, and, when
  `dataset_structure_tool` is set, the structure of every listed dataset, one call per dataset, all
  at once;
- **the glossary**, when the `statgpt` server sets `glossary`: the list-terms tool's answer, then
  the definitions of the listed terms in batches of at most `max_terms_per_definitions_call`, in at
  most three rounds;
- **the documents**, when the `generic_rag` server sets `document_stats`: the list-documents tool's
  pages of `page_size` documents, one after another until the first page's `total_count` is
  reached, at most `MAX_DOCUMENT_PAGES` pages, reduced to the document count and the
  publication-date range, overall and per type.

```mermaid
flowchart LR
    turn["Turn arrives<br/>(research not yet handed off)"] --> fetch
    subgraph fetch["Data-sources fetch — once per turn"]
        direction TB
        list["list-datasets call"] --> structures["one structure call<br/>per listed dataset"]
        terms["list-terms call"] --> definitions["definitions batches,<br/>up to three rounds"]
        pages["list-documents pages,<br/>one after another"] --> stats["document statistics"]
    end
    fetch --> string["data-sources string:<br/>document statistics, document server's description,<br/>datasets section, dataset server's description, glossary"]
    string --> prep["preparation agent<br/>and clarity check"]
    string --> research["every research graph node"]
    fetch --> catalogue["catalogue seeds<br/>CitationLookups"]
```

Each list call, structure call and page call gets up to three attempts, about one and then two
seconds apart, and every call, its session open included, runs in an MCP session of its own under a
20-second deadline. The tools are called by their configured names, whatever `tools_to_include`
says. No failure ends the turn: a failed list becomes the text `failed to obtain list of datasets`
or `failed to obtain list of terms`, a structure not obtained becomes a failure entry, a term not
resolved stays listed with `"definition": null`, and an incomplete documents listing becomes
`failed to obtain list of documents`.

The **data-sources string** is the document statistics, the document server's `description`, the
datasets section, the dataset server's `description` and the glossary, in that order. Each part is
present only when its server is configured and the part has content, and the parts are joined by
blank lines. Each description is wrapped in a tag of its own, `<documents_description>` or
`<datasets_description>`, so the Markdown headings an admin writes in it do not take in the part
that follows. The string goes to the preparation agent, the clarity check inside `update_query`,
the playground agent, and every node of the research graph; the plan approval check receives none
of it. A `generic_rag` server must set a `description`, `document_stats`, or both. A channel with
neither a `statgpt` server nor `document_stats` makes no call, and its string carries the servers'
descriptions alone. The research agent and the playground agent are also told which of the app's
calls failed, so they call those tools themselves, at most three times each; the research agent is
also told not to repeat a call whose answer the string already shows. When the list of datasets
failed, the preparation agent is told to plan a search of the available datasets instead of naming
them.

The playground has a completion of its own and runs the same fetch at the start of its turn. The
fetched data is never persisted: the next turn fetches it again.

## Preparation flow

Specs: [clarification-and-plan-alignment](../openspec/specs/clarification-and-plan-alignment/spec.md).
Code: `app/preparation/`, `app/completion.py`, `app/history.py`.

The preparation agent advances a clarify → plan → approve → launch flow by calling tools, and the
ordering is enforced by the tools, not by the agent:

> The flow's ordering SHALL be enforced by tool preconditions (hard gates), not by the agent's
> discretion: research SHALL NOT be startable until the working query's clarifications are resolved
> and the plan is user-approved.

Two of the tools make their own independent structured LLM calls — the clarity check inside
`update_query`, and the approval reviewer inside `approve_plan`. The agent cannot approve its own
plan, nor write the readiness flags: only tool code mutates `CrossTurnPrepState`.

Turns are stateless. Each turn rebuilds the preparation agent's history and `CrossTurnPrepState` from the
request and persists its own state into the assistant message's `custom_content.state`; the same
property is what makes a rewind work with no rewind-detection logic.

A turn's state keeps the two graphs apart, under two keys of their own:

- **`preparation`** holds every `CrossTurnPrepState` field directly (StatGPT reads
  `preparation.research_started`), and next to them the preparation agent's model replies and tool
  results of this turn (`agent_messages`) and the whole response of each clarity check and each
  approval check it made (`query_reviews`, `plan_reviews`). Nothing in the app reads the two review
  lists; they show a developer why preparation decided what it did.
- **`research`** is the research record, saved by every turn whose research graph ran (see
  [The research record](#the-research-record)).

The preparation agent's history is built from the user messages and each earlier turn's
`preparation.agent_messages` only. A turn without them, such as one without state, contributes one
assistant message of its visible text. No research-agent message, draft or image ever enters it,
so rebuilding the history downloads nothing. See
[dial-agent-with-mcp](../openspec/specs/dial-agent-with-mcp/spec.md), "Reconstruction of the
preparation agent's history from DIAL request", and [research-resume](../openspec/specs/research-resume/spec.md), "The
turn's state keeps preparation and research apart".

```mermaid
sequenceDiagram
    actor U as User
    participant C as DIAL Core
    participant A as Preparation agent
    participant T as Preparation tools
    participant L as Check LLM calls
    participant G as Research graph

    loop one turn per exchange, until the query is clear
        U->>C: research request, or an answer to the questions
        C->>A: turn — history + CrossTurnPrepState
        Note over A: every turn starts with the<br/>data-sources fetch, whose string<br/>the agent's prompt carries
        A->>T: update_query "restated or refined query"
        Note over T: a new query discards<br/>any plan and its approval
        T->>L: clarity check
        L-->>T: clarifying questions, or none
        T-->>A: questions to relay, or "query is clear"
        opt query not yet clear
            A-->>C: questions + state (query, outstanding questions)
            C-->>U: questions, then the turn ends
        end
    end

    loop one turn per exchange, until the plan is approved
        A->>T: update_plan [steps]
        Note over T: gate: requires a clear query
        T-->>A: recorded query + plan
        A-->>C: query + plan verbatim + state (plan recorded)
        C-->>U: plan to review
        U->>C: approval, or requested changes
        C->>A: turn — history + CrossTurnPrepState
        alt user signals approval
            A->>T: approve_plan
            Note over T: gate: requires a recorded plan
            T->>L: independent approval reviewer
            L-->>T: approved, or not approved / recorded plan is stale
            T-->>A: verdict
        else user asks for changes
            Note over A: revise the steps and<br/>call update_plan again
        end
    end

    A->>T: start_research
    Note over T: gate: requires an approved plan
    T-->>A: research is ready
    Note over A: middleware ends the agent loop:<br/>no further model call, no closing message
    A->>G: hand off — same turn
    G-->>C: report appended once + state (research_started)
    C-->>U: report

    U->>C: follow-up in the same conversation
    C->>A: turn — CrossTurnPrepState says research_started
    A-->>C: DIAL error: research already handed off
```

The final turn is where preparation hands off: `start_research` fires and research runs in the
**same** turn, so preparation and research are persisted together, once, at the end of it
(`app/completion.py`). Once the report is delivered, a later message on the same conversation is
refused — see the research-already-handed-off scenario in
[dial-agent-with-mcp](../openspec/specs/dial-agent-with-mcp/spec.md). A turn whose research
failed persists `research_started` reset, so its conversation stays open (see
[When a turn fails](#when-a-turn-fails)).

The hand-off is silent, and by control flow rather than by prompt wording: a `before_model`
middleware ends the preparation agent's loop as soon as `CrossTurnPrepState` says research has started, so
no model call follows the gate and nothing announces that research is starting. One case stays
outside that guarantee, knowingly: text the model wrote on the same assistant message that carries
the `start_research` call was already streamed before the tool ran, and DIAL content cannot be
retracted, so such a sentence can still appear ahead of the report.

## When a turn fails

Specs: [research-resume](../openspec/specs/research-resume/spec.md),
[dial-agent-with-mcp](../openspec/specs/dial-agent-with-mcp/spec.md) (error delivery).
Code: `app/completion.py`, `app/research/snapshot.py`, `app/history.py`.

A failed turn is delivered as a DIAL protocol error, as any turn-aborting failure is. Before the
error goes out, the turn persists a state with its one state write, and the client sends that state
back with the failed answer on the next message.

Every turn that persists a state saves one of four, chosen by how the turn ended. Each candidate
is encoded as JSON first, so one that cannot be built or encoded leaves the write free and falls
back to the next; a closed choice takes no state at all. The research-resume requirement "A turn's
one state write falls back in a fixed order" owns the four states and the order:

```mermaid
flowchart TD
    ended{"How did the turn end?"}
    ended -->|"its report was written"| full["The full state: the preparation part<br/>and the completed run's research<br/>record, its images as placeholders"]
    full -->|"cannot be built<br/>or encoded"| closing["The closing state: only the<br/>CrossTurnPrepState with research started,<br/>no research record, no failure flag"]
    full --> closed(["The conversation is closed:<br/>the next request is refused"])
    closing --> closed
    ended -->|"it completed<br/>without research"| prep_full["The full state: the<br/>preparation part"]
    prep_full -->|"cannot be built or<br/>encoded: the turn fails"| record
    ended -->|"its research failed after<br/>the graph streamed state"| snapshot["The snapshot state: the preparation<br/>part with approval and research-started<br/>reset, and the snapshot, marked not<br/>resumable when a resume would repeat<br/>the failure or an image was not stored"]
    snapshot -->|"cannot be built<br/>or encoded"| record["The failure record: only the<br/>CrossTurnPrepState the turn started from"]
    ended -->|"it failed in any other way:<br/>in preparation, or before the graph<br/>streamed state"| record
    snapshot --> flag(["The state carries the failure flag;<br/>then the error is delivered"])
    record --> flag
```

- **The failure flag puts a note into every later history.** History reconstruction adds one fixed
  failed-turn note, as a system message, after every answer whose state carries the flag. The
  preparation agent and both checks learn of the failure from that note alone; it says nothing
  about whether progress was saved.
- **Some failures persist nothing**: a failure while the application properties are fetched or
  validated, which comes before the conversation's state is loaded; a cancellation; a
  non-streaming request, whose state the SDK drops; and the refusal of a conversation whose report
  was delivered.
- **A turn never fails once its report is written.** Every step after the report loop settled a
  draft absorbs its own failure and logs one WARNING: the citation step, appending the report, the
  annotations, the citation log record and the final save, which makes no files call and saves the
  closing state when the full state cannot be saved.

### Resuming a failed research run

A resume goes through the normal preparation turn. The user asks to continue, the failed-turn note
tells the preparation agent to call `approve_plan`, then `start_research`, and the approval
reviewer accepts the request as approval of the plan the user approved before the failure. Once
research starts, the coordinator (`app/completion.py`) decides whether the run resumes:

```mermaid
sequenceDiagram
    actor U as User
    participant C as DIAL Core
    participant A as Preparation agent
    participant T as Preparation tools
    participant K as Coordinator
    participant G as Research graph

    Note over C: the history holds the failed answer,<br/>with its snapshot and the failure flag
    U->>C: "continue"
    C->>A: turn — history with the failed-turn note
    A->>T: approve_plan
    Note over T: the reviewer reads a request to continue<br/>as approval of the plan approved before the failure
    A->>T: start_research
    T-->>K: research started — same turn
    K->>K: take the latest research record in the history
    opt its plan id is the current one, it is resumable, and it reads
        K->>K: download the snapshot's images
    end
    alt every image downloaded
        K-->>C: closed stage "[DEBUG] reusing snapshot"<br/>(a debug stage)
        K->>G: enter at the snapshot's resume point,<br/>every channel from the snapshot
    else the plan changed, it is not resumable or cannot be read, or an image is gone (404)
        K-->>C: closed stage "[DEBUG] existing snapshot discarded"<br/>(a debug stage)
        K->>G: start fresh from the approved plan, in this turn
    end
    G-->>C: report appended once + state (research_started)
```

- **Only the latest research record counts**, and turns in between do not hide it, failed turns
  that saved no snapshot included. A record marked not resumable hides older ones on purpose,
  whatever its reason; research then starts fresh, and the new turn's own record becomes the latest.
- **The plan id ties a snapshot to one query and plan.** `update_plan` sets a fresh id on every
  call, `update_query` clears it with the plan, and `start_research` gives one to a plan an earlier
  release recorded without it. So any change to the query or the plan starts research fresh.
- **A snapshot that cannot be read is discarded**, and so is a matching snapshot of a format
  version this code does not read. Research then runs fresh in the same turn, and one WARNING
  names what failed. No turn fails because of what a snapshot contains.
- **Its images are downloaded before the stage**, so the stage says what the turn does. An image
  whose file is gone discards the snapshot, and research runs fresh in the same turn. An image that
  still fails to download for another reason fails the turn with a retryable error, before the
  graph starts, and the snapshot stays the latest one.
- **A resumed run behaves like any run.** The graph enters at the snapshot's resume point (see
  [Research graph](#research-graph)), the data-query records the failed run captured are
  restored, and its tool calls get no stage again.

See [research-resume](../openspec/specs/research-resume/spec.md), "Research resumes only when the
latest research record is a resumable snapshot of the current plan".

### The research record

Every turn whose research graph streamed state saves a research record under `research`: a header
(the format version, the plan id current when research started, whether the record may be resumed,
why not, and the resume point), the research graph's state (see
[The graph's state](#the-graphs-state)) and the turn's data-query records. A failed run's record is
the snapshot a later turn resumes. A run that delivered its report saves the same shape, marked not
resumable with the reason `completed`; the next request is refused before its history is rebuilt,
so it is kept for observability only. The delivered report itself is the assistant content, and
the record holds no message of it.

Only a failed run's snapshot keeps its images: each one is uploaded to DIAL files at save time.
Every image that is not stored, all of a completed run's and any whose upload still fails, becomes
a placeholder in its own slot, with its MIME type and SHA-256 hash; a snapshot with such a
placeholder is marked not resumable. See
[research-resume](../openspec/specs/research-resume/spec.md), "A research record's images are
uploaded only when the run failed".

## Research graph

Specs: [research-execution](../openspec/specs/research-execution/spec.md),
[report-composition](../openspec/specs/report-composition/spec.md) (what the report must look like
and the loop that enforces it),
[report-citations](../openspec/specs/report-citations/spec.md) (what the delivery step does to the
settled draft),
[dial-agent-with-mcp](../openspec/specs/dial-agent-with-mcp/spec.md) (the research-agent node, MCP
tool loading, stages, error delivery).
Code: `app/research/`.

A deterministic LangGraph with four nodes, where every phase transition is Python over the state,
never a model decision:

> `START → (research-agent on a fresh run; on a resumed run, the node the snapshot's resume point
> names — research-agent, research-review, report or report-review) →` and from research-agent
> on: `research-agent → (report when research stopped at a limit; else research-review when
> another iteration may still run, else report — the last permitted iteration's findings go to the
> report without a review call) → (report when research stopped at a limit; else research-agent
> when research-review returns a non-empty next plan, else report) → (END when this call was a
> revision whose own model call failed, or when the draft is the last version the budget permits —
> it is delivered without review — else report-review) → (report when the draft's measured word
> count exceeds the ceiling or report-review asks for a revision, else END)`

```mermaid
flowchart TD
    start(["START"]) --> entry{"fresh run, or resumed<br/>from a failed run's snapshot?"}
    entry -->|"fresh"| seed["Seed state from CrossTurnPrepState:<br/>query + approved plan as the<br/>first iteration's instruction"]
    seed --> hook
    entry -->|"resumed: every channel<br/>seeded from the snapshot"| resume_point{"the snapshot's<br/>resume point"}
    resume_point -->|"research"| hook
    resume_point -->|"research review"| review_gate
    resume_point -->|"report"| report
    resume_point -->|"report review"| report_review

    subgraph research_agent_sub["research-agent node — one iteration of a create_agent loop,<br/>counted when it returns"]
        hook{"limits middleware, before every<br/>model call: the image budget, then<br/>the time and context limits"}
        hook -->|"below both limits"| model["Model call<br/>tool_choice = any → it must call a tool"]
        hook -->|"a limit is reached"| stopped["The loop ends before the call;<br/>every tool call already has its result"]
        model --> which{"which tool<br/>did it call?"}
        which -->|"an MCP tool"| mcp["The tool runs; its result, or an<br/>error result with a retry verdict,<br/>is appended to the transcript"]
        mcp --> hook
        which -->|"update_status, alongside<br/>the step's first real tool call"| status["The runner replaces the open<br/>activity stage with this title;<br/>no result stage, no research done"]
        status --> hook
        which -->|"finish_iteration"| fin["finish_iteration is declared<br/>return_direct = True:<br/>the loop returns as soon as this tool<br/>runs, with no further model call"]
        which -.->|"a message with no tool call —<br/>the loop's other exit"| blocked["unreachable:<br/>tool_choice = any forbids it"]
    end

    stopped -->|"research stopped at a limit: the node<br/>records it, announced by a closing stage"| report
    fin -->|"the model's only way to<br/>end an iteration"| itgate{"another iteration<br/>permitted by the cap?"}
    itgate -->|yes| review_gate{"research-review node, first:<br/>is a research limit reached?"}
    itgate -->|"no — a 'continue' verdict could<br/>not be acted on, so the last<br/>iteration is not reviewed,<br/>announced by a closing stage"| report
    review_gate -->|"yes — no call and no activity stage;<br/>the stop is recorded and<br/>announced by a closing stage"| report
    review_gate -->|no| research_review["research-review call<br/>independent structured LLM call<br/>→ assessment + next_steps,<br/>and one DIAL stage"]
    research_review --> route{"next_steps non-empty?"}
    route -->|yes| nextplan["Inject the next steps as<br/>the next iteration's instruction"]
    nextplan --> hook
    route -->|no| report["report node<br/>LLM call over the whole findings<br/>transcript → the first draft, or a<br/>revision when a draft already exists"]
    report --> afterreport{"deliver now,<br/>or review the draft?"}
    afterreport -->|"this call was a revision whose<br/>own model call failed —<br/>the previous draft stands,<br/>announced by a closing stage"| finaldone(["END"])
    afterreport -->|"the last version the budget<br/>permits — delivered without review,<br/>announced by a closing stage"| finaldone
    afterreport -->|"otherwise"| report_review["report-review node<br/>two concurrent LLM calls → one list:<br/>the blind review over the draft and<br/>the configured sections, and the<br/>grounded review over the draft<br/>and the findings transcript<br/>(the app adds the length one itself),<br/>and one DIAL stage"]
    report_review --> reroute{"over the word ceiling,<br/>or a revision asked for?"}
    reroute -->|yes| report
    reroute -->|no| finaldone
```

**A research-agent iteration ends when `finish_iteration` is called, or when research stops at a
limit.** Two mechanisms make `finish_iteration` the model's only exit, and together they mean
research-agent cannot stop early, cannot write its own summary, and cannot reach the report
without a research-review verdict unless the app stops research:

- **Forced tool choice** — every model call is issued with `tool_choice="any"`, so each step calls
  some tool. A message carrying no tool call is what would normally end a `create_agent` loop, so
  that exit is unreachable.
- **`return_direct=True` on `finish_iteration`** — the loop returns as soon as that tool executes,
  with no further model call. The tool is a no-op signal: it ends the iteration and nothing more,
  leaving review-vs-report to the graph.

The other exit is the app's: research-agent's limits middleware ends the loop before a model call
once research reaches a limit (see the research limits below).

The spec sentence that owns the rule:

> A research-agent iteration SHALL therefore end only when research-agent calls
> `finish_iteration`, or when research stops at a limit (see **research-wind-down**).
> `finish_iteration` SHALL be declared `return_direct=True`, so the agent
> loop returns as soon as it executes, with no further model round-trip.

**A resumed run enters where the failed run stopped.** The entry from `START` is a conditional
edge whose router is fixed when the graph is built (`route_from_start` in
`app/research/graph.py`): research-agent on a fresh run, the snapshot's resume point on a resumed
one. The nodes themselves cannot tell the two apart, because every node reads its inputs from the
state and the snapshot fills every channel. Inside research-agent, a resumed iteration continues
after its last completed agent turn. See
[research-resume](../openspec/specs/research-resume/spec.md), "A resumed run re-enters the graph
at the node that failed".

### The graph's state

Each node appends its model's response to the state whole, and builds what it needs from those
lists on every run, so a resumed run builds them exactly as a fresh one does:

| Field | What it holds | Written by |
|---|---|---|
| `research_query`, `approved_plan` | The query and the plan preparation finalized. | The seed |
| `research_agent_messages` | Research-agent's conversation, with the instruction for each iteration. | The seed (the first instruction), research-agent (its calls and results), research-review (each next instruction) |
| `research_iteration` | How many iterations finished. | Research-agent, when an iteration returns |
| `research_reviews` | Each research-review response, whole. | Research-review |
| `reports` | Each draft, in order; the last is the latest. | The report node |
| `report_reviews` | One entry per report-review round: the draft number, the app rules' violations and both reviews' responses (absent when a call failed). | Report-review |
| `report_revision_failed` | Whether the latest revision's call failed. | The report node |
| `research_stopped_by` | The limit that stopped research, `time` or `context`; none while research has not stopped. | Research-agent, when its limits middleware stopped the agent; research-review, when its own check stops research |

The plan list research-review and the writer receive is the approved plan followed by each
review's next steps, with Plan 1 labelled as the approved plan. The report request asks the writer
to cover the research question and every item of Plan 1. The draft number is the length of
`reports`, and the writer's revision
instruction comes from the latest `report_reviews` entry only. Research-agent is a `create_agent`
graph, whose conversation key is fixed as `messages`, so its node maps `research_agent_messages`
in and out and passes the research graph's config on, which carries the step budget. See
[research-execution](../openspec/specs/research-execution/spec.md), "Research runs as a
deterministic graph launched after plan approval", and
[research-resume](../openspec/specs/research-resume/spec.md), "The research record holds the
research graph's state and every model output".

The rest of the loop, in brief — each item is specified in the linked specs:

- **Data sources**: the system prompt of every node — research-agent, research-review, report and
  report-review — carries the turn's data-sources string in a `<data_sources>` block (see
  [Data-sources fetch](#data-sources-fetch)). research-agent alone also gets the instruction about
  which of the app's dataset and glossary calls failed. The report writer may cite a fact from the
  string with the form of the source it describes, and on a glossary channel it gets the rule to use
  the glossary's terminology. report-review gets the matching check when the fetch listed a term or
  research-agent obtained a glossary result; it also receives those results, selected from the
  transcript by the configured glossary tool names, as its one kind of tool result.

- **Quality rules**: the system prompt of every call also carries its part of each quality rule —
  a rule is one bundle of instructions, one per call: research-agent, research-review, the report
  writer, and one of the two report reviews, the blind or the grounded one. So what research-agent
  retrieves, what research-review counts as a gap, what the report writer presents and what a
  review checks are defined together. The generic rules come first, grouped into policies, one
  block each in this order: source selection (`app/research/source_selection.py`), faithful relay
  (`app/research/faithful_relay.py`), whose terms use the source-selection ones, terminology
  (`app/research/terminology.py`), language and style (`app/research/language_style.py`), and
  removal (`app/research/prohibited_content.py`). A policy's terms open its block, and a policy
  with no part for a call adds no block. Some rules render only on a channel that configures a
  glossary. The source-selection block opens with a sentence naming the kinds of source the
  channel's servers give it (publications, datasets or both), so a part about a kind the channel
  lacks does not apply. A channel's `prompts.client_rules` follow in a `<client_rules>` block. See
  [source-selection](../openspec/specs/source-selection/spec.md),
  [faithful-relay](../openspec/specs/faithful-relay/spec.md),
  [terminology](../openspec/specs/terminology/spec.md),
  [language-and-style](../openspec/specs/language-and-style/spec.md) and
  [prohibited-content](../openspec/specs/prohibited-content/spec.md).

- **The blind review and the grounded review**: report-review makes two LLM calls. The blind
  review sees the draft, the configured sections, the query and the plan, but not the findings;
  it judges every rule's blind part, the client rules' included. The grounded review runs beside
  it, in the same `asyncio.gather` as the identifier lookups, so the node takes as long as the
  slower call. It is the one review that sees the findings: a neutral system message, the
  transcript exactly as the report writer receives it, then two system messages — its
  instructions, and the review request ending in the draft. The instructions carry the
  source-selection and faithful-relay blocks with those rules' writer parts, which both reviews
  therefore check, then every other rule's grounded part, the writer's "No calculation by research
  or the report" rule, the
  client rules' grounded parts, and the client rules' writer parts as context it does not check,
  so that it can ask for a missing value without asking for content a client rule excludes. The
  grounded review answers with a plain numbered list, whose
  items follow the blind review's in the node's one list of violations, so the loop routes as
  before. The app's own checks, such as the length, the hyperlinks and the emojis, come first in
  that list. A failed grounded review adds no item and fails nothing. See
  [faithful-relay](../openspec/specs/faithful-relay/spec.md), "The grounded review checks the draft
  against the sources".

- **Research-review**: an independent structured LLM call judging coverage; an empty next plan means
  the plan and the gaps the quality rules define are covered, so research is complete. It runs
  after every iteration except the last one the cap permits — a "continue" verdict there could not
  be acted on, so that call is not made. The node checks the research limits first; after a stop
  it makes no call and opens no activity stage.
- **Iteration cap**: `max_research_iterations` (an application property). The last permitted
  iteration hands its findings straight to the report, unreviewed, so a turn always ends with a
  report; the hand-off is logged. A stop at a research limit on that iteration is reported as a
  stop instead, because both research routers read the recorded stop first.
- **Research limits** (the [research-wind-down](../openspec/specs/research-wind-down/spec.md)
  spec, `app/research/limits.py`): research stops at the first of two limits, and the report is
  written from the findings so far. The time limit is `max_research_minutes`, on a clock that
  starts when the graph starts, so a resumed run starts its own. The context limit is reached when
  research-agent's next model call would send at least `max_research_context_fraction` of the
  model's context window. The runner reads that window from DIAL Core while the MCP tools load;
  when DIAL Core reports no limit or the read fails, the run has no context check and one WARNING
  says so. Research-agent's limits middleware checks both limits before every model call, and
  research-review checks them before its call. The node that ends research records the stop in
  `research_stopped_by`, emits the `[RESEARCH STOPPED]` stage and logs the INFO record. The research
  record keeps the stop, so a run resumed at the report still knows of it.
- **Report node**: the only node whose text becomes assistant content, and it is **appended once**,
  after the review loop settles on the draft to deliver. Nothing is streamed: a draft may still be
  revised and DIAL content is append-only, so no rejected draft ever reaches the user. The same node
  writes the first draft and every revision, branching on whether a draft already exists.
  Research-agent, research-review and report-review output never become assistant content;
  research-agent tool calls surface as timed DIAL debug stages. What reaches the user is that draft
  after the delivery step below. After a stop at a research limit, the channel's
  `research_stopped_note` comes before it, as a paragraph of its own; that note is the one other
  addition. After a stop, the writer's system prompt and both reviews' instructions are their stop
  variants, selected by `research_stopped_by`.
- **Report delivery** (`ResearchRunner._deliver_report`, `app/research/citations.py`,
  `app/research/references.py`, `app/research/file_sharing.py`,
  `app/research/document_metadata.py`,
  `app/research/dataset_metadata.py`, `app/research/citation_lookups.py`): the citation step,
  run once per turn between the graph finishing
  and the report being appended. It makes three alterations to the settled draft, in this order:
  every hyperlink form goes (a link keeps its label, an image is dropped whole, an autolink or bare
  URL is deleted), then each convertible citation marker is replaced by an empty marker tag,
  `<cit data-id="…"></cit>`, then the References section is built and appended. Each kind of
  citation has its own condition, and each is about whether the reader can open what the pill points at: a `[doc <id>, page <ix>]` marker converts
  when the file-sharing tool returned a PDF URL for that document, a `[dataset <urn>]` marker
  converts when the list-datasets tool reported, for that URN, an absolute `http` or `https`
  data explorer link or page URL (the explorer link wins when both are usable), and a `[data_query <id>]` marker converts when the turn captured, for exactly that query
  id, a data explorer URL that is absolute `http` or `https` (see the data-query capture bullet
  below). Whether the query returned data is not part of that condition, and a query without a
  URL never falls back to its dataset's page. A marker whose condition fails keeps its text exactly
  as the writer wrote it. Markers
  standing next to each other, separated
  only by spaces, commas or semicolons, share one tag and render as one pill, a document and a
  dataset among them. On a glossary channel a `[glossary <term>]` marker becomes no pill: each
  run's glossary markers leave their place, so the run's other markers fold as if they were absent,
  and one readable group ends the run, `(<term> - glossary term)` or
  `("<term 1>", "<term 2>" - glossary terms)`. The post-processed
  text is what is appended **and** what is persisted, so a later turn reads back what the user saw.
  One `custom_content.annotations` array follows the content, one entry per converted citation,
  each naming its tag's id. Every label is a leading part naming the source plus a fixed trailing
  part, the trailing part appended after any shortening: a document reads
  `<publication title>, page <ix>`, a dataset reads `<dataset name> dataset`, and a data query
  reads the same as the dataset it ran against, the name coming from the catalogue record of the
  query's structured `datasetUrn`. A lookup that
  resolved nothing changes only the leading part — `doc <id>` for a document, the URN for a
  dataset — so no label says which citations fell back. A data query that reported no dataset URN
  reads `data_query <id>`, unshortened. The pill's copy of the leading part is
  shortened to `max_pill_title_chars` where a channel sets it (null, the default, shows it whole),
  because the client does not trim an overflowing label; the card keeps it whole. One label that is never
  shortened is an unresolved document's, `doc <id>, page <ix>` being short by construction. A
  document annotation carries the cited page in a zero-size `pdf_bbox` selector, an
  `application/pdf` attachment type and no `body.quote`; a dataset annotation carries no selector,
  a `text/html` type — which is what makes the client's card offer "open in browser" rather than a
  download — and no `body.quote`, its card title going on to ` - last update <date>` when the
  catalogue reported one. A data-query annotation is a dataset one with the data explorer URL in
  place of the dataset's page and with a `body.quote`: one `* <dimension>: <value>, …` item per
  `in` filter, in display names, each cut to `data_query_card_filter_max_line_chars` (80 by
  default), then one `From … until …`, `From …` or `Until …` item from the requested period. Two
  citations of one query id are one source and two query ids are two, even on one dataset. The
  payload is dumped with `exclude_none=True`, so a field that does not
  apply is absent rather than null. No label carries a URL: a dataset's page is reached by
  clicking the pill and then the card's open-in-browser action, both of which belong to the client.
  The **References section is written by the app**, not by the report writer, from the metadata
  the same step already resolved — so its rows are a server's facts rather than a model's
  recollection. It carries a `##` heading with `references_section_name` and one `###` table per
  configured MCP server whose sources the report cites, in a fixed order — the dataset table, then
  the document table, whatever order the servers are configured in — and then, on a glossary
  channel, a glossary table with one row per cited term, configured by `glossary.references_table`.
  A term's record comes from the fetch, then from research-agent's term-definitions results, then
  from its list-terms results, one with a definition preferred. A server with nothing cited
  contributes no table, and a report that cited nothing carries `references_section_empty_text`
  instead. Each table's sub-heading and its
  ordered columns come from `mcp_servers[].references_table`, each column a heading a reader sees
  and the metadata key or catalogue field it reads. Every cited source gets a row whether or not
  its metadata resolved and whether or not its citations became pills; the first column names the
  source and falls back to `doc <id>` or the URN when its key resolves nothing, while every other
  column is left blank, and nothing marks a row as degraded. The dataset table lists the datasets
  cited either way: a `[data_query <id>]` citation of a query with an explorer link counts as a
  citation of its dataset, at that marker's position, so a dataset cited both ways is one row at
  its first citation, and it opens the dataset's page. Such a query that reported no dataset URN
  gets a text row of its own reading `data_query <id>`; a query without an explorer link adds no
  row, so a data-query citation is either a pill with a row or text with neither. A cell renders
  a string as written, a number or boolean as its text and a list joined with `, `, escaping `|` and collapsing line
  breaks so a value cannot break the table. A row whose source can be opened — on the
  same condition its inline citations convert on — carries only a marker tag in its first cell, and
  an annotation of the row's own claims it, so the source's name is the pill. That annotation is an
  inline one's with two differences: both labels are the first cell's value alone, with no page and
  no `dataset` (shortened on the pill to `max_pill_title_chars` like any pill, except a `doc <id>`
  fallback), and a document row opens its document at page 1. Row annotations
  follow the inline ones in the same array, their indices continuing it. The row is opened through
  an annotation rather than a link because a cited document's shared URL is storage-relative, so an
  ordinary Markdown link to it opens nothing; nothing here writes a link, so the no-hyperlink rule
  needs no exemption. The
  section is appended and nothing is taken out of the draft: a draft that wrote its own references
  section is reported for the extra `##` heading while a version remains, and its words count
  toward the ceiling, but a draft that spends its last version still carrying one is delivered with
  that section followed by the app's. Removing it would mean removing a heading and everything
  below it, which takes whatever the writer put after it. The section is built for every delivered
  report; no configuration switches it off.
  The build is the last pass, so its failure costs the section and its row pills alone and is one
  WARNING (`kind=references_build_failed`); every pill the conversion earned is already in the
  text.
  The step's three resolutions are issued together in one `asyncio.gather`, each failing
  independently into an empty mapping, so the step costs one round trip. The
  document metadata comes from one MCP resource read per turn, at the URI named by
  `mcp_servers[].document_metadata_resource` with the cited ids substituted. It answers with each
  document's stored metadata whole; the label takes the value under
  `mcp_servers[].document_title_key` and a References row takes its configured columns out of the
  same answer, so a pill's title and its row's first cell are one fact rather than two lookups. A `generic_rag` server must name both, and the read asks about
  every cited document — which is what frees it from the file-sharing answer — while only the titles
  of documents that resolved a URL reach a label or the titled count. Its failures are graded one step
  below the file-sharing ones because a title costs a label rather than a link: naming no resource
  is DEBUG, a failed or unreadable read is one WARNING, and a document whose metadata simply
  carries no title is recorded only as the gap between the resolved and titled counts. The
  document URLs come from one call per turn to the tool named by `mcp_servers[].file_sharing_tool`,
  invoked tool-call-shaped so its structured result is reachable, and with the agent tools' error
  handling cleared so a failure reaches the app instead of arriving as result text. The dataset
  names, addresses and last-update dates come from the answer of the tool named by
  `mcp_servers[].list_datasets_tool`, the channel's whole catalogue, from which the app selects the
  cited URNs — those of the dataset markers and those of the cited queries with an explorer link —
  by exact string match. A dataset's address is the data explorer link the answer's `_meta` payload
  reports for it under `mcp_servers[].client_meta_key`, and the record's `url` (its page) when the
  payload reports no usable link; `parse_catalogue` decides it once, so the pill, the References row
  and the resolved count all read the same `DatasetSource.url`. The data-sources fetch's answer seeds the catalogue at the start of the
  turn; only when that call failed does the first check or the delivery that needs the catalogue
  call the tool, once successfully per turn, in an MCP session of its own, because the tool message
  the agent would read drops `_meta`. The catalogue and the document metadata are read
  through one `CitationLookups` object per request, which the report review's identifier checks
  fill first, so the delivery asks only for what no check has looked up. A `statgpt`
  server must name that tool and only a `statgpt` server may, and it **stays in the research
  agent's tool list**, because a catalogue listing is how the agent discovers which datasets exist. Each metadata surface is required of the server type whose citation
  ids it resolves, so a channel that resolves none of a kind is one that configures no server of
  that kind: it converts nothing of that kind and records the absence at DEBUG. Every other failure — a tool the
  server does not advertise, a failed call, an unreadable answer, an id the answer omitted, and a
  failure of the step's own passes — is one WARNING naming the kind, and none of them can fail the
  turn or withhold the report. A cited dataset the catalogue reports without a page URL is no
  failure at all, and reads only as the gap between the requested and resolved dataset counts.
  On a turn whose report cites a query id, the step also warns once when the turn captured no
  data-query record at all, once when cited ids match no captured record (not both), and once when
  tool results carried an unreadable payload; the (8c) event counts the query ids requested and
  those with an explorer link beside the dataset counts, which cover `[dataset <urn>]` markers
  only. Every record of the step carries counts and never a URL, a file name,
  a document title, a dataset name, a filter value, or a cited document's, dataset's or query's id.
- **Report structure**: `default_report_structure` (an application property) — an ordered list of
  `{name, description, protected}` sections, Overview → Key Findings → Additional context by
  default. Unknown fields are refused, so a stored entry still carrying the
  withdrawn `references_section` flag fails validation rather than becoming a section the writer is
  asked to write beside the app's own. Every section is rendered as a `##`
  heading, and the app checks that itself (see the rules bullet below). A section's `description`
  is the single home for its content rules and is passed verbatim to both the report node and
  report-review. A protected section (Key Findings, by default) may be neither dropped
  nor restyled by anything the user asked for; at least one section must be protected. Both models
  are told which sections are protected as a rule of their own — the marker is never rendered next
  to a section name, which the report node is told to use as the heading. The References section is
  no section of this list: the app appends it, so the structure both prompts are given is the
  configured structure entire. The writer is told not to write one, and report-review holds the
  same prohibition as one of its checks — so it reports a list the draft wrote and has no ground to
  demand one, whatever the question or the plan said. What both rules forbid is an **enumeration**,
  a list carrying one entry per source; describing the evidence in prose is not that, and a section
  whose description asks for it — the Overview names the kinds of source the research covered — is
  correct to do so.
- **Word ceiling**: `max_report_words` (default 2750). A report's length is the number of
  whitespace-separated tokens left after dropping the inline citations,
  so the ceiling bounds the report's prose rather than its sourcing — `count_report_words` in
  `app/research/report_length.py` is the one definition. The references section needs no
  exemption, being no part of a draft: the app appends it after the loop settles. A draft that
  writes one anyway is measured with it, so a structure violation earns no length budget. The
  count is computed in Python and given to the report node
  as a number, so no model has to count; report-review never sees the count — the app's own length
  rule adds the violation when the count exceeds the ceiling. The ceiling is enforced by
  rewriting, never by truncation: no token cap is placed on the report call, and a shortening
  revision rewrites to fit instead of cutting, so the report ends at a clean boundary. A draft over
  the ceiling forces a revision deterministically, even when report-review approved it.
- **App-checked rules** (`app/research/report_rules.py`): the report rules the app decides
  itself — over the draft text, the section structure (every configured section present, named
  exactly as configured, in order, as a `##` heading), the word ceiling, and the absence of
  hyperlinks (no Markdown link or image, no reference-style link or its definition line, no raw
  HTML anchor or image tag, no autolink, no bare URL); over the draft and what the turn learned,
  the cited identifiers. Every cited query id must be one the turn captured, of a query whose
  structured result carries a `seriesCount` above zero, the explorer link playing no part; the
  violation for an unknown id asks for the reported id, and the one for a query without data
  redirects a statement about the dataset to `[dataset <urn>]` and any other to dropping the
  citation or the statement. Every cited dataset URN must be in the catalogue, and every cited
  document id known to the document-metadata resource; the cited page is not checked, and an id
  whose lookup failed, or of a kind the channel has no server for, raises nothing. Report-review
  first awaits `CitationLookups.prefetch(draft)` concurrently with its model call, since the rules
  themselves are synchronous (the
  [report-composition](../openspec/specs/report-composition/spec.md) spec owns the checks'
  wording). Each rule owns three things in one class:
  the instruction rendered into the report writer's prompt, the check over the finished draft, and
  the wording of the violation a revision acts on, so the writer can never be told something
  different from what its draft is judged against. Their violations are prepended to
  report-review's own, and report-review is told the app checks all of them — leaving it what
  needs a reader: a padded section, the protected-section rules, the banned annotations, valid Markdown,
  the citation format. The hyperlink rule's violation asks for the **sentence** to be rewritten
  rather than for the URL to be deleted, because only the report writer can produce a sentence that
  still reads well without it; the delivery step's removal is the guarantee behind it, for a draft
  the review never got to revise. The detection is shared — the rule and the delivery step both
  call `citations.find_hyperlinks` — so the two cannot disagree about what a hyperlink is. Because the structure check passes only when every heading matches the
  configuration, a references section a draft wrote is always reported while a version remains.
- **Version budget**: `max_report_versions` (default 3) — at most that many report versions, the
  first draft included, so at most three report calls. The last permitted version is delivered as
  it stands, without another review call: its verdict could not be acted on. A failed
  report-review call or a failed revision is absorbed rather than failing the turn. `1` skips
  report-review entirely.
- **Debug stages**: the tool result stages, the research-review and report-review stages, the
  exhausted-budget stages, the failed-revision stage, the `[RESEARCH STOPPED]` stage and the
  snapshot stages are debug stages. The note at the top of a stopped run's report is assistant
  content, so hiding the debug stages does not hide it. The
  app emits them only when the `SHOW_DEBUG_STAGES` env var is `true`, and it is `false` by default.
  The activity stage is always emitted, and logs and state do not depend on the setting. The
  bullets below describe each stage when it is emitted. See
  [debug-stages](../openspec/specs/debug-stages/spec.md).
- **Research-review stage**: each research-review call emits one DIAL stage, titled
  `[RESEARCH REVIEW RESULT]`, carrying the reviewed iteration with the iteration cap, the
  reviewer's assessment, and the next steps as a numbered list — or a line stating that research is
  complete, which is what an empty step list means. Its title names the route the graph then takes,
  `continue` or `report`, taken from the same function the router calls. The assessment and the
  steps are LLM response text, so the matching INFO record carries the step *count* only. A failed
  review call emits no stage: research-review re-raises, so the turn ends and the open activity
  stage closes as failed. An iteration the cap left unreviewed is announced by a stage of its own,
  emitted by the router as it hands over so that it precedes the report's stages: it states that the
  review budget is exhausted and carries the iteration with the cap, without a duration — no call
  was made, so it has no findings and no elapsed time. A cap of one emits nothing — one permitted
  iteration means review is off by configuration, not exhausted, the same rule a version budget of
  one follows.
- **Report stage**: the report step emits one stage in a single case — a revision whose own model
  call failed, where the previous draft is delivered instead. It carries its own
  `[REPORT REVISION FAILED]` prefix, because a prefix names the step the stage speaks for and this
  one is the report step reporting on itself, and names the draft that was not written, the draft
  delivered, and the failure kind. No draft text: only the draft the loop settles on reaches the
  response.
- **Report-review stage**: each review of a draft emits one DIAL stage, titled
  `[REPORT REVIEW RESULT]`, carrying the draft number,
  the measured word count with the ceiling, and the violations as a list — the app-checked
  violations, the app-measured length violation among them when the draft exceeds the ceiling, then
  the blind review's, then the grounded review's items. A failed call of either review is
  recorded in the same stage. Each review logs its own INFO record, with its duration, message
  count, item count, error and token usage.
  The node's `Report reviewed` record carries the stage's numbers and only the *count* of
  violations — their text is LLM response content, which the logging content allowlist keeps out
  of log records at any level. A delivery whose draft the budget left unreviewed gets a closing stage and INFO
  record of its own, rendered without any model call, so "review approved the draft" and "the
  budget ran out, violations may remain" stay distinguishable.
- **Activity stage**: one DIAL stage is open at every moment of the research run, titled with what
  is happening right now. The runner opens the first before the graph starts; each later one
  replaces the one before it, which is what closes it — a stage name can only be appended to, never
  rewritten. research-agent sets the title by calling `update_status`, and research-review, report
  and report-review each set it on entry, so no LLM call in the graph runs behind a silent screen.
  Research-review sets none when it starts after a stop at a research limit, because it then makes
  no call; the report's stage replaces the open one.
  The citation step replaces it once more after the graph finishes, and closes it before the report
  text is appended, so the content never arrives under an open stage; that step opens a stage only
  once it has work — a file-sharing call to make, or an edit to apply — because a draft citing
  nothing and carrying no link would otherwise open and close one in the same instant.
  The stage carries a title only: no body, no `[TOOL]`-style prefix, and no elapsed time — it ends
  because a new step started, not because the announced work finished, so a duration would claim
  something untrue. Several statuses in one assistant message are joined into one title rather than
  opening a stage that closes an instant later and so reads as a finished step; a status sent
  together with `finish_iteration` is ignored. `update_status` gets no result stage of its own and
  no INFO tool-call event, and its text never enters a log record, being a tool-call argument value.
  The announcements are stripped from the transcripts research-review and the report node receive,
  and kept in the one the app persists.
- **Step budget**: `max_research_graph_steps` (an application property, default 500) is passed as
  LangGraph's `recursion_limit` — the most node executions one graph run may make, counted afresh
  for each nested run. Research-agent's node runs a compiled agent graph. The node passes its own
  config to that graph, because `create_agent` sets a `recursion_limit` of its own that only an
  explicitly passed config overrides. So every iteration gets its own budget of the channel's
  size, and that loop is what the budget really limits, unless a research limit stops it first;
  the limits check shares the image budget's `before_model` hook, so it costs no super-step. The
  outer graph's length is already fixed by its own caps, at
  `2 × max_research_iterations + 2 × max_report_versions − 2` super-steps —
  24 at the default caps; the same formula gives 20 for a version budget of one, where the single
  report call is never reviewed. A research-agent that never calls `finish_iteration` exhausts the budget
  and the turn fails through the DIAL error protocol rather than returning a half-finished answer. A
  failed tool call ends neither the iteration nor the turn; see the next item.
- **Tool failures** (the
  [tool-call-fault-tolerance](../openspec/specs/tool-call-fault-tolerance/spec.md) spec): a failed
  tool call reaches research-agent as an error `ToolMessage`. `ToolFailureMiddleware`
  (`app/tool_failures.py`, also on the playground agent) handles each call below the tool node's
  fan-out, so the other calls of the same step keep their results. It retries a transient
  transport failure — a connection that failed or timed out while connecting, was reset, or died
  mid-response — or an HTTP 502 or 503, twice, about one and then two seconds apart. A read timeout
  means nothing arrived for the whole 300-second read bound, which from a server built on the `mcp`
  SDK, pinging its stream every 15 seconds while a tool runs, marks a stuck path; it is relayed at
  once as not worth retrying. Every other failure, and one
  whose retries are spent, it relays as a message the app composes — the tool, the failure kind,
  the HTTP status, and one of three verdicts: retrying may help, retry later, retrying will not
  help — never the failure's own text, which names internal endpoints. Research-agent acts on the
  verdict within an allowance of two repeat calls to the failed tool across the whole research.
  Research-review does not plan the missing evidence again, and the report states that it could not
  be retrieved when the answer depends on it. The failure is classified by what the `ExceptionGroup`
  raised by the MCP client holds, not by the group. A result the MCP server itself marks as an error
  does not raise: the adapter converts it, and it arrives with the server's own content and no
  verdict. A retried call still renders as one stage and one tool result; a WARNING record is its
  only trace. A tool whose response stream falls silent after its headers for longer than that bound
  is not failed at all: `mcp` 1.x logs the read timeout at DEBUG and leaves the call waiting, so
  the iteration waits with it.
- **Image budget** (the [image-budget](../openspec/specs/image-budget/spec.md) spec): image-carrying
  tool results over the budget are substituted before each model call, so no request exceeds the
  provider's per-request image limit.
- **Data-query capture** (`app/mcp_tools.py`, `app/research/data_queries.py`): the per-request MCP
  client carries a tool-call interceptor on the `statgpt` server, because the MCP adapter drops a
  tool result's `_meta` before any tool message exists. The interceptor awaits the call, and on a
  successful result whose `_meta` carries, under the key named by `mcp_servers[].client_meta_key`,
  a payload with a `queries` field, it keeps one record per query id: that query's element of the `_meta` payload and its element of the
  structured result (or a candidate dataset's `query`), each whole, joined by `queryId`. It returns
  the same result object, so what the agent reads is unchanged, and a payload it cannot read costs
  that result's records alone. The records live on `LoadedMcpTools.data_queries` for the rest of
  the request, outside graph state; the report review and the citation step read them. Only the
  data explorer URL is read from `_meta`; the dataset URN, the series count, the filters and the
  requested period are read from the structured element.
