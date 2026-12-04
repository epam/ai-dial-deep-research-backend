## Why

The stated date of a source is the publication date of a publication and the last-update date of a
dataset. The citation popup card shows the stated date of a dataset (`<name> dataset - last update
<date>`), but not of a publication: a document card ends at `, page <ix>`. The report writer is told
that "the citation popup of each source shows its stated date", so it does not write the date in the
text, and the reader of a publication citation sees no date at all.

## What Changes

- A document citation's popup card title (`body.title`) goes on to ` - published <date>` when the
  cited document's metadata carries a publication date, for example
  `Market Outlook 2025, page 13 - published 2025-11-20`. Without a date, the card ends at
  `, page <ix>`, as it does now. The pill (`body.source.attachment.title`) carries no date, as for a
  dataset. The date is carried exactly as the metadata gives it.
- The date is read from the same document-metadata resource read that gives the title, under a new
  optional `generic_rag` server field `document_date_key`, beside `document_title_key`.
- **BREAKING**: `document_stats.document_date_key` is removed. The document statistics read the
  server's `document_date_key` instead, so one key says where a channel keeps the publication date.
  A `document_stats` object that still sets `document_date_key` fails validation (the object rejects
  unknown fields), and a server that sets `document_stats` without `document_date_key` fails
  validation, because the statistics need the dates.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `report-citations`: the document-metadata contract also yields the publication date under the
  configured date key, and a document card's title carries ` - published <date>` when one resolved.
- `application-config-schema`: a `generic_rag` server may name `document_date_key`;
  `document_stats` no longer carries its own date key and requires the server's one.

## Impact

- Code: `app_properties.py` (new field, validators, `DocumentStats`), `document_stats.py` (reads the
  server's key), `data_sources.py` (passes it), `research/document_metadata.py` (reads the dates),
  `research/citations.py` (card title), `research/runner.py` (passes the dates).
- Generated schema `docs/generated-app-schema.json`, README config notes, `docs/architecture.md`.
- Tests: `tests/test_app_properties.py`, `tests/test_document_stats.py`, the citation tests.
- Deployments: every channel that sets `document_stats.document_date_key` must move the key to the
  server entry when this change deploys, or its application properties fail validation.
  `dial_conf/core/applications-template.json` does not change, because the field is optional.
