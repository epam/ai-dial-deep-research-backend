## Why

A channel can ask for its own term instead of a phrase, for example "unemployment rate" instead of
"jobless rate". Today only prompts carry such a rule. The writer, the reviews and the preparation
agent are models, so the phrase still reaches the user now and then, and the last permitted report
version reaches the user with no review at all. The phrase must never reach the text the app
writes for the user, also not inside the title of a cited publication: a changed title is a smaller
harm than a forbidden phrase that stays. What the citation step adds from source metadata, such as
the citation pills and the References section, shows the sources as they are.
A model check that keeps cited titles is rejected, because its answer is not deterministic and it
can both keep the phrase and change a title (see design, "Alternatives").

This change replaces the guard of the unmerged change `report-forbidden-phrases` (pull request
#135). That guard had a model reword each sentence and code verify the answer. A review found two
gaps: a piece of a source sentence passed as a source name, so the phrase stayed, and a rewording
that changed the meaning passed every check. A rule that swaps one term for another needs no
rewording, so code can do the swap, with the same result on every run.

## What Changes

- **A client rule lists its forbidden phrases, each with its replacement.** A new optional field
  `forbidden_phrases` on a client rule holds pairs of `phrase` and `replacement`. Only client rules
  set it.
- **Code replaces each use of a phrase** in the text the user reads: the delivered report, once per
  turn, on the draft the report loop settled on and before the citation step; the query that
  `update_query` records; each plan step that `update_plan` records; and each research status that
  `update_status` announces in the activity stage. A use is found in any case, across spaces,
  hyphens, dashes, a line break inside a paragraph, and Markdown emphasis.
- **A use stays only inside markup**: a link address or a citation marker. Every name that holds
  the phrase is replaced, a cited publication title included. The replacement makes no model call.
- **The replacement keeps the text intact**: it copies the case of the use, joins its words with
  a hyphen when the use had one, and keeps the Markdown emphasis balanced.
- **The replacement never fails a turn.** A failure leaves the text as given and logs a WARNING.

## Capabilities

### New Capabilities

- `forbidden-phrases`: where the app replaces a client rule's forbidden phrases, how a use is found,
  which uses stay, and how a use is replaced.

### Modified Capabilities

- `application-config-schema`: a client rule may list forbidden phrases with their replacements.
- `research-execution`: the phrase replacement is a second permitted transformation of the settled
  draft, before the citation step.
- `clarification-and-plan-alignment`: `update_query` and `update_plan` record the query and the
  plan steps with each forbidden phrase replaced.
- `report-citations`: the citation step runs on the draft after the phrase replacement, and stays
  the only alteration after it.
- `report-composition`: the settled draft's wording is final except for the phrase replacement and
  the citation step.
- `research-resume`: the phrase replacement is one of the later steps that absorb their own
  failure, and a failed citation step delivers the replaced draft.
- `logging-policy`: the INFO request skeleton gains the phrase-replacement record.

## Impact

- `src/dial_deep_research/app_properties.py`: the `ForbiddenPhrase` model, the
  `QualityRule.forbidden_phrases` field and its validation, and the phrase-pattern helpers.
- `src/dial_deep_research/app/forbidden_phrases.py` (new): finding uses, protected spans and the
  replacement.
- `src/dial_deep_research/app/research/runner.py`: `_deliver_report` replaces the phrases in the
  settled draft before `_run_citation_step`, and `_handle_status_calls` replaces them in a status
  before its activity stage opens.
- `src/dial_deep_research/app/preparation/tools.py`: `update_query` and `update_plan` record the
  replaced text.
- `src/dial_deep_research/app/preparation/agent.py`: `build_prep_agent` gives `PrepTools` the
  channel's rules.
- `src/dial_deep_research/app/research/prompts.py`: `GenericPolicy` rejects a generic rule that sets
  `forbidden_phrases`.
- `docs/generated-app-schema.json` (regenerated) and `docs/architecture.md` (the delivery step,
  the activity stage and the two preparation tools).
- Tests: `tests/test_forbidden_phrases.py` (new), `tests/test_report_phrase_replacement.py` (new),
  the application-properties tests and the preparation-tool tests.
- Deployment: none. The replacement makes no model call and needs no new deployment. A channel
  without `forbidden_phrases` runs as before.
