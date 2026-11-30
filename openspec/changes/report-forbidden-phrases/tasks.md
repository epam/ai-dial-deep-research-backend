# Tasks

## 1. Configuration

- [x] 1.1 Add `forbidden_phrases` and `allowed_names` to `QualityRule`, with the checks for a phrase
  without a word, a phrase given twice, an allowed name without a phrase, allowed names without
  phrases, phrases without a writer or preparation part, and one phrase in two client rules. Verify
  with the configuration tests in `tests/test_phrase_guard.py`.
- [x] 1.2 Regenerate `docs/generated-app-schema.json` and verify that the schema check reports no
  drift.

## 2. The guard

- [x] 2.1 Add `app/phrase_guard.py`: finding a phrase across case, separators and emphasis; the
  parts; the known source names; the model call with each part's context; the checks on each
  answer; the second ask; the patch; the per-turn memory; and the log records. Verify with the
  guard tests in `tests/test_phrase_guard.py`, one per scenario of the **forbidden-phrases** spec.
- [x] 2.2 Measure the guard's prompt on the real model, with made-up drafts and plans that use the
  phrase in prose, a heading, a table cell, a list item with emphasis, a series name in another
  case, a publication title, a real quotation, a made-up quotation and copied source text. Verify
  that every part passes in every run.

## 3. Where the guard runs

- [x] 3.1 Run the guard on the settled draft in the delivery step, before the citation step, with
  the report's sources: the catalogue's dataset names, the cited documents' titles, the
  data-sources string and the transcript's tool results. Verify with
  `tests/test_report_phrase_guard.py`: an approved draft, the unreviewed last version, the draft
  kept after a failed revision, a failing guard, the cited titles, and a channel without phrases.
- [x] 3.2 Run the guard in `update_query` before the clarity check and in `update_plan` before the
  plan is recorded. Verify with the preparation-tool tests in `tests/test_report_phrase_guard.py`.
- [x] 3.3 Update `docs/architecture.md`: the guard in the delivery step and in the preparation
  tools.

## 4. Integration

- [x] 4.1 Run the formatter, the linters and the full test suite, and verify all pass.

## Workflow follow-up

- Deploy `gpt-5.6-luna` on each environment.
- A channel that needs the guard adds `forbidden_phrases` and `allowed_names` to its client rule;
  a `report_review_blind` part that only checks the same phrase can then go.
- Archive this change after `preparation-client-rules`, whose deltas it builds on.
