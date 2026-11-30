# Tasks

## 1. Configuration

- [x] 1.1 Add the `ForbiddenPhrase` model and the optional `forbidden_phrases` property, with the
  checks that a phrase has a word, an allowed name contains its phrase and phrases are unique.
  Verify with tests of each check and of the empty default.
- [x] 1.2 Regenerate `docs/generated-app-schema.json` and verify the schema check reports no drift.

## 2. The check

- [x] 2.1 Add the forbidden-phrase rule to the app's report rules: the matching, the allowed names,
  the quotation exception, the violation and the writer instruction. Build it only for a channel
  that configures a phrase. Verify with tests of each scenario in the spec.
- [x] 2.2 Pass the channel's list to the report node and the report-review node. Verify with a test
  that a draft both reviews approve is sent back when it holds a forbidden phrase.

## 3. Integration

- [x] 3.1 Run the formatter, the linters and the full test suite, and verify all pass.

## Workflow follow-up

- Add `forbidden_phrases` to each deployed channel that needs the check.
- Sync the delta specs and archive the change after review.
