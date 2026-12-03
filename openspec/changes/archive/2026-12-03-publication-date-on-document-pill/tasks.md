## 1. Pill label

- [x] 1.1 In `_build_annotation` (`src/dial_deep_research/app/research/citations.py`), append
      ` - published <date>` to a document's pill label after the page, after the shortening, and
      update its docstring
- [x] 1.2 Keep dataset and data-query pills, and the References rows, without a date

## 2. Tests

- [x] 2.1 In `tests/test_citations.py`, assert the date on a document's pill, for a titled and an
      untitled document, and that a pill budget never cuts it
- [x] 2.2 In `tests/test_citations.py`, assert that a dataset's pill still carries no date
- [x] 2.3 In `tests/test_report_delivery.py`, assert the date on the delivered document pill and none
      on the References rows

## 3. Docs and checks

- [x] 3.1 Update the citation-step paragraph in `docs/architecture.md`
- [x] 3.2 Run `make format`, `make lint` and `make test`
