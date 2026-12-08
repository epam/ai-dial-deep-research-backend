# Proposal

## Why

A client rule can ask the writer, the reviews and the preparation agent not to use a phrase. All
of them are models, so the phrase still reaches the user now and then. The last permitted report
version also reaches the user with no review at all. The channel's own source names can hold the
same phrase, such as a data series or a publication title. There, the user must see the name as the
source writes it.

## What Changes

- **A client rule lists the phrases it forbids** in two new optional fields: `forbidden_phrases`,
  and `allowed_names` for names that always keep a phrase. The phrases live in the rule that says
  what to write instead, so the two cannot drift apart.
- **The app guards the text the user sees**: the delivered report, once per turn on whichever draft
  the report loop settled on, and the query and the plan that `update_query` and `update_plan`
  record. The guard does not run inside the report loop, and a draft under review is judged by the
  reviews alone. The research record keeps each draft as the writer wrote it.
- **The query and the plan use the channel's term, also when the user wrote the phrase.** Research
  still searches the sources under the phrase they use: that is the research agent's part of the
  client rule, not the plan's wording.
- **A phrase stays only in a source name**: the name of a publication, a publication series, a
  dataset or a data series. A phrase in a quotation is changed like any other use, also when a
  source or the user wrote it.
- **Code finds each use; a small model rewords only the sentence around it.** A use is found in any
  case, across spaces, line breaks, hyphens, dashes and Markdown emphasis. A match inside a link
  address is not a use. A use inside a known source name, in its own case, keeps the phrase without
  a call. The known names are the rules' allowed names, the catalogue's dataset names and the
  titles of the documents a report cites. Each other sentence, heading or table cell goes to the
  model, with its location, what it cites, the names the sources give that it uses, and excerpts of
  the sources that use the phrase.
- **Code checks every answer.** A kept source name must be written in the sources word for word,
  in at most 12 words. A rewording keeps every number, citation marker, link address, table bar
  and source name. When the part writes a source name in another case, the app changes the case
  of its letters to the sources'. A failed answer is asked about once more, then the part stays as
  written and a WARNING is logged.
- **The preparation agent's own messages stay prompt-only.** They are streamed as they are written,
  so the app cannot check them before the user reads them. The plan block that the agent presents
  verbatim comes from `update_plan`, so it is checked.

## Capabilities

### New Capabilities

- `forbidden-phrases`: the guard that keeps a client rule's forbidden phrases out of the delivered
  report, the query and the plan, and keeps them in source names.

### Modified Capabilities

- `application-config-schema`: a client rule may list forbidden phrases and allowed names.
- `clarification-and-plan-alignment`: the preparation flow makes a fourth kind of LLM call, the
  phrase guard.
- `research-execution`: the phrase guard is the second permitted transformation of the settled
  draft, before the citation step.

The deltas for `application-config-schema` and `clarification-and-plan-alignment` modify
requirements that the change `preparation-client-rules` also modifies, and build on its text. This
change is archived after that one.

## Impact

- `src/dial_deep_research/app_properties.py`: the two `QualityRule` fields and their checks.
- `src/dial_deep_research/app/phrase_guard.py`: the guard.
- `src/dial_deep_research/app/research/report_guard.py`, `runner.py`: the report's sources and the
  check at delivery.
- `src/dial_deep_research/app/preparation/agent.py`, `tools.py`: the check in `update_query` and
  `update_plan`.
- `docs/generated-app-schema.json`, `docs/architecture.md`.
- Every environment needs a deployment of `gpt-5.6-luna`, the guard's model (it may be renamed with
  `LLM_MODELS_GPT_5_6_LUNA`).
- Deployment configuration: a channel adds `forbidden_phrases` to the client rule that needs it. A
  rule's `report_review_blind` part that checks the same phrase can then go, since a draft it sends
  back for the phrase costs a whole revision.
