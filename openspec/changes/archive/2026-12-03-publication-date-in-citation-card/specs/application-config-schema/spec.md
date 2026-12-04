## MODIFIED Requirements

### Requirement: A generic_rag MCP server may configure its document statistics

`MCPClientSettings` SHALL expose one optional field, `document_stats`, default `None`. When set, it
SHALL be a nested object that rejects unknown fields, with these fields:

- `list_documents_tool: str`, required, non-empty: the name of the server's tool that lists the
  indexed documents with their metadata.
- `document_type_key: str | None`, default `None`, non-empty when set: the metadata key that holds
  a document's type, for example `publication_type`. When set, the statistics are also reported
  per type.
- `page_size: int`, default `1000`, constrained `ge=1`: how many documents one call of the list
  tool requests.

The statistics read each document's publication date under the server's `document_date_key`
(see the requirement on the document date key). **A server that sets `document_stats` SHALL name
`document_date_key`**, and a configuration where it does not SHALL be rejected with a validation
error naming that server and both fields: the statistics report which publication dates the
documents cover, and without the key they have no dates to report. `document_stats` SHALL NOT carry
a date key of its own, so one key says where a channel keeps the publication date.

The keys are configured rather than discovered because a Generic RAG channel defines its own
metadata schema, so the names of its date and type fields differ between channels. Setting the
same key for the date and the type SHALL NOT be a validation error: no channel is known to need it,
and nothing breaks when one does.

The field description SHALL tell the admin that with `document_stats` the app lists every
document at the start of every turn and shows the models how many documents there are and which
publication dates they cover, overall and per type when `document_type_key` is set. It SHALL
also say that the app requests at most `MAX_DOCUMENT_PAGES` pages, and that when a page cannot be
listed or the cap does not reach the total, the models are told for that turn that the list of
documents could not be obtained. Without it, the app makes no document call. The `page_size` field
description SHALL say that a collection the cap does not cover gets no statistics.

**Only a `generic_rag` server may set it**, and a configuration where any other server type does
SHALL be rejected with a validation error naming the offending server. The documents are served by
the document server.

Naming a tool the server does not advertise, or a key no document carries, SHALL NOT be a
validation error, because the advertised tools and the stored metadata are only known at request
time. A missing tool surfaces as a failed call, which **data-sources-discovery** handles without
failing the turn, and a missing key leaves the dates or the types unknown.

`list_documents_tool` SHALL NOT need to appear in `tools_to_include`, because the app makes the
calls itself. Whether the tool is offered to the research agent remains that filter's decision.

Because the field is optional, `dial_conf/core/applications-template.json` SHALL NOT set it.

#### Scenario: A generic_rag server configures document statistics

- **WHEN** a `generic_rag` server entry sets `document_date_key` `publication_date`, and
  `document_stats` with `list_documents_tool` `list_documents` and `document_type_key`
  `publication_type`
- **THEN** validation SHALL pass, the statistics SHALL read the dates under `publication_date`, and
  `page_size` SHALL equal `1000`

#### Scenario: A statgpt server configuring document statistics is rejected

- **WHEN** a `statgpt` server entry sets `document_stats`
- **THEN** validation SHALL fail with an error naming that server and stating that only a
  `generic_rag` server may configure document statistics

#### Scenario: An incomplete or malformed object is rejected

- **WHEN** a `document_stats` object omits `list_documents_tool`, sets `page_size` to 0, or carries
  an unknown field such as `document_date_key`
- **THEN** validation SHALL fail with an error identifying that field

#### Scenario: The type key is optional

- **WHEN** a `document_stats` object sets no `document_type_key`
- **THEN** validation SHALL pass, and the statistics SHALL carry no per-type part

#### Scenario: Document statistics without the server's date key are rejected

- **WHEN** a `generic_rag` server entry sets `document_stats` and no `document_date_key`
- **THEN** validation SHALL fail with an error naming that server, `document_stats` and
  `document_date_key`

## ADDED Requirements

### Requirement: A generic_rag MCP server may declare its document date key

`MCPClientSettings` SHALL expose one optional string field, `document_date_key`, default `None`,
non-empty when set: the metadata key that holds a document's publication date in this channel's
schema, for example `publication_date`. Two features read the value under it: the citation card of a
cited document (**report-citations**), and the document statistics when `document_stats` is set.

The field description SHALL tell the admin that with it, a document citation's popup card shows the
publication date, and the document statistics read the dates under it. Without it, no card shows a
publication date, and `document_stats` cannot be set.

**Only a `generic_rag` server may set it**, and a configuration where any other server type does
SHALL be rejected with a validation error naming that server. It is a plain string field on
`MCPClientSettings`, for the reason the title key is one.

Naming a key no document carries SHALL NOT be a validation error, because the stored metadata is
only known at request time. A missing key leaves the cards without a date and the statistics without
dates.

Because the field is optional, `dial_conf/core/applications-template.json` SHALL NOT set it.

#### Scenario: A document server names its date key

- **WHEN** a `generic_rag` server entry sets `document_date_key` to `publication_date`
- **THEN** validation SHALL pass, and the value SHALL be available to the citation step and to the
  document statistics

#### Scenario: A document server without a date key is valid

- **WHEN** a `generic_rag` server entry sets no `document_date_key` and no `document_stats`
- **THEN** validation SHALL pass

#### Scenario: A dataset server setting a date key is rejected

- **WHEN** a `statgpt` server entry sets `document_date_key`
- **THEN** validation SHALL fail with an error naming that server and stating that only a
  `generic_rag` server may set it

#### Scenario: An empty date key is rejected

- **WHEN** a server entry sets `document_date_key` to an empty string
- **THEN** validation SHALL fail with an error identifying the field
