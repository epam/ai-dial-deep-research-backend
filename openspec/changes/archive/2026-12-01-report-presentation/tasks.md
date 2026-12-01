## 1. Section descriptions

- [x] 1.1 Key Findings gives the direct answer to what the query asks for, whatever kind of ask it
  is, and the nearest answer when there is no exact one; it opens with the answer in one to three
  sentences, then the values and details behind it, with a `###` sub-heading per topic when the
  query asks about more than one topic; no context
- [x] 1.2 Additional context gives the content that the query does not ask for but that helps the
  reader read the answer; no answer
- [x] 1.3 Each description gives the forecast-and-scenarios example for its own side ("asks only
  for" in Additional context), and uses no defined term to decide a section
- [x] 1.4 Regenerate `docs/generated-app-schema.json`

## 2. Report format

- [x] 2.1 The generic policy "Report format" in `app/research/report_format.py`, with the rules
  "Tables of one source" (writer and grounded-review parts) and "Table titles and citations"
  (writer and blind-review parts)
- [x] 2.2 The writer's Formatting section keeps the preference for short paragraphs and bullet
  lists, and points to "Report format"
- [x] 2.3 "Tables of one source" and "Table titles and citations" use the count of three values and
  one place per table (one page of a publication, or one dataset), in the writer part and in both
  review parts

## 3. Source selection

- [x] 3.1 The writer's part of "Every requested fact, each on its own": remove the example phrase
- [x] 3.2 The blind review of "Nearest matches when no exact match exists" accepts a near match
  given as context, not as the answer, instead of naming Additional context
- [x] 3.3 Add the `source-selection` delta for that sentence

## 4. Checks

- [x] 4.1 `make format`, `make lint` and `make test` pass
- [ ] 4.2 The eval covers the changed Key Findings and Additional context behaviour
- [x] 4.3 Sync the deltas into the main specs
