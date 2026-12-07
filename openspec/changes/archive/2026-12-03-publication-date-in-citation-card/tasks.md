## 1. Configuration

- [x] 1.1 Add the optional `document_date_key` field to `MCPClientSettings`, with its description, and reject it on a non-`generic_rag` server
- [x] 1.2 Remove `document_date_key` from `DocumentStats`, and reject a server that sets `document_stats` without `document_date_key`
- [x] 1.3 Carry the date key in `DocumentMetadataSource`
- [x] 1.4 Tests in `tests/test_app_properties.py` for every config scenario of the delta spec

## 2. Document statistics

- [x] 2.1 Make the statistics read the dates under the server's `document_date_key`
- [x] 2.2 Update `tests/test_document_stats.py`

## 3. Citation card

- [x] 3.1 Read the dates out of the metadata answer under the date key, with the rule the titles use
- [x] 3.2 Pass the dates of the documents that resolved a URL to the conversion, and add ` - published <date>` to the document card title
- [x] 3.3 Tests for every card scenario of the delta spec, and for the runner passing the dates

## 4. Docs and checks

- [x] 4.1 Regenerate `docs/generated-app-schema.json`, and update the README config notes and `docs/architecture.md`
- [x] 4.2 Run `make format`, `make lint` and `make test`
- [x] 4.3 Check the card on the local stack with a real report that cites a publication
