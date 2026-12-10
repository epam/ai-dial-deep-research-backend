## 1. Configuration

- [x] 1.1 `app_properties.py`: the `ForbiddenPhrase` model (`phrase`, `replacement`, unknown fields rejected, blank values rejected) and `QualityRule.forbidden_phrases` (a list, empty by default), with the field description the application-config-schema delta asks for
- [x] 1.2 A rule that sets only `forbidden_phrases` validates; the "no part" error names `forbidden_phrases` among what a rule may set
- [x] 1.3 `research/prompts.py`: `GenericPolicy` rejects a generic rule that sets `forbidden_phrases`, naming the rule
- [x] 1.4 Regenerate `docs/generated-app-schema.json`; `dial_conf/core/applications-template.json` stays unchanged (the field has a default)

## 2. Finding and replacing candidates

- [x] 2.1 `app/forbidden_phrases.py`: build the phrase pattern (whole words, any case, the separators of "Which text is a candidate") and find candidates on the text with the Markdown marks left out, each mapped back to its span in the original text
- [x] 2.2 Drop a match whose separator holds a blank line, a line break that ends a heading line, or a line break that starts a list item, a quotation line, a heading or a table row
- [x] 2.3 Leave out candidates inside link addresses and citation markers (`find_citation_markers`, with `glossary` set as the citation step sets it), computed on the original text
- [x] 2.4 Write the replacement: the case rule, the hyphen rule, the Markdown mark rule; apply the replacements from the last span to the first
- [x] 2.5 Unit tests for 2.1–2.4: one case per scenario of "Which text is a candidate", "Candidates that stay as written" and "How a candidate is replaced", and the cases agreed during planning (hyphenated compounds, boundaries, white space and line breaks, Markdown, links, markers, repeats)

## 3. Where the replacement runs

- [x] 3.1 `research/runner.py`: `_deliver_report` replaces the phrases in `self._report` before `_run_citation_step`, and passes the replaced draft to the citation step and to its failure fallback; the citation step keeps its own activity stage and timer, as on `development`
- [x] 3.2 `_handle_status_calls` replaces the phrases in the joined status title before `_set_activity` opens the stage
- [x] 3.3 `preparation/tools.py` and `preparation/agent.py`: `update_query` replaces the phrases before the clarity check, and `update_plan` replaces them in each step before recording
- [x] 3.4 Logging: one INFO record per call that finds a candidate (target, counts, duration) and one WARNING per failed replacement; no text in any record
- [x] 3.5 Tests: a cited title in the report is replaced; the delivered report after an approved draft, the last permitted version and a failed revision; the research record keeps the writer's drafts; a citation-step failure delivers the replaced draft; a status with the phrase opens its stage with the replacement; the recorded query and plan

## 4. Documentation

- [x] 4.1 `docs/architecture.md`: the delivery step, the activity stage and the two preparation tools

## 5. Tests and checks

- [x] 5.1 Format, lint and tests pass
