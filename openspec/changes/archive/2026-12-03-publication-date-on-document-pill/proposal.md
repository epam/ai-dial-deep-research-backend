## Why

DIAL Chat titles the document preview with the pill's label, `body.source.attachment.title`. A
document card shows its publication date, but the pill does not, so the preview that opens the
cited PDF shows no date. The reader needs the publication date where they read the document.

## What Changes

- A document citation's pill label carries ` - published <date>` after `, page <ix>` when a
  publication date resolved, as in `Market Outlook 2025, page 13 - published 2025-11-20`. The pill
  budget shortens only the title, so the date always shows in full.
- A dataset's and a data query's pill keep no date: they open no preview.
- The References rows keep their labels.
- DIAL Chat adds its own `, p. N` to a pill label only when the label mentions no page. A document
  pill names its page before the date, so the chat adds no second page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `report-citations`: a document's pill label carries the publication date, as its card label does.

## Impact

- `src/dial_deep_research/app/research/citations.py`: `_build_annotation` appends the date to a
  document's pill label.
- `tests/test_citations.py` and `tests/test_report_delivery.py`: the pill assertions.
- `docs/architecture.md`: the citation-step paragraph on where the date goes.
