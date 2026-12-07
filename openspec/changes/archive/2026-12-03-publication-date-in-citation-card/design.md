## Context

The citation step reads the document-metadata resource once per turn for every cited document. The
answer is each document's stored metadata whole, and the step takes the title out of it under the
configured `document_title_key`. A dataset card already ends with ` - last update <date>`, built in
the one function that builds every inline annotation. The document statistics read the publication
date under `document_stats.document_date_key`, from the list-documents tool's answer, which carries
the same stored metadata.

## Goals / Non-Goals

**Goals:**

- One configured key says where a channel keeps the publication date, for both readers.
- The date reaches the card from the metadata read that the step already makes.

**Non-Goals:**

- The References row cards keep their labels. A row already shows a publication date when the
  channel configures a column for it.
- The annotations demo passes no dates: an attached PDF carries no publication date that the demo
  could show.
- The prompts do not change. The writer is already told that the popup shows the stated date.

## Decisions

- **The date key is a server field beside the title key, and `document_stats` loses its own.** The
  alternatives were a second, independent field (the same key configured twice, which can drift) and
  reading `document_stats.document_date_key` (a channel without statistics gets no card date). The
  person who owns the configuration chose the breaking move for one source of truth.
- **The field is optional.** A channel without it gets cards without a date, the same outcome as a
  document whose metadata carries no date. `document_stats` requires it, because the statistics
  report dates.
- **The value is a non-empty string, carried verbatim.** This is the rule the title already uses and
  the rule the dataset date uses. The statistics keep their own stricter rule: they compare dates, so
  they parse them; the card only shows the value.
- **One reader for a text value of the metadata.** The title and the date are read under the same
  rule, so one function reads a non-empty string under a key, and the step calls it for both keys.
- **Only converted citations get a date**, as for titles: the step keeps the dates of the documents
  that resolved a URL.

## Risks / Trade-offs

- [A channel's properties still set `document_stats.document_date_key` when this deploys] → its
  properties fail validation, and the user sees "application not configured". Mitigation: the
  change is announced as breaking, and every deployed channel moves the key to the server entry
  when the release deploys.
- [A channel names no date key] → its document cards show no date, while the writer is told that the
  popup shows the stated date. This is the person's decision to keep the field optional.

## Migration Plan

For every channel with a `generic_rag` server: move `document_stats.document_date_key` to the server
entry as `document_date_key`. A channel without `document_stats` adds `document_date_key` to get the
dates on its cards. Rollback: move the key back.
