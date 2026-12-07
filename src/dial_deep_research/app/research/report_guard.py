"""What the phrase guard knows about a report's sources when it checks the settled draft.

The guard keeps a forbidden phrase where it names a source or quotes one, so it needs what the
sources said: the names the turn knows, and the text the research read. Nothing here logs a name,
a title or any source text.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from langchain_core.messages import BaseMessage, ToolMessage

from dial_deep_research.app.phrase_guard import DATA_SOURCES_ORIGIN, GuardSources, SourceText
from dial_deep_research.utils.content import extract_text_from_content

from .citation_lookups import CitationLookups
from .citations import DatasetSource, cited_document_ids, find_citation_markers
from .document_metadata import read_text_values


async def report_guard_sources(
    draft: str,
    *,
    lookups: CitationLookups,
    catalogue: Mapping[str, DatasetSource] | None,
    data_sources: str,
    transcript: Sequence[BaseMessage],
) -> GuardSources:
    """The sources of `draft`: its known names, what the sources said, and its citations.

    The names are the catalogue's dataset names and the titles of the documents the draft cites.
    The texts are the data-sources string and each successful tool result of the research
    transcript. A failed title read leaves the titles out: the citation step reads them again and
    warns about its own failure.
    """
    datasets = dict(catalogue or {})
    titles: dict[int, str] = {}
    document_ids = cited_document_ids(draft)
    source = lookups.document_source
    if document_ids and source is not None:
        try:
            titles = read_text_values(
                await lookups.document_metadata(document_ids), key=source.title_key
            )
        except Exception:
            titles = {}
    names = [record.name for record in datasets.values() if record.name]
    names.extend(titles.values())

    texts = [SourceText(origin=DATA_SOURCES_ORIGIN, text=data_sources)]
    for message in transcript:
        if not isinstance(message, ToolMessage) or message.status == "error":
            continue
        text = extract_text_from_content(message.content)
        if text.strip():
            texts.append(SourceText(origin=f"a result of the tool {message.name}", text=text))

    def describe_citations(part: str) -> list[str]:
        lines: list[str] = []
        for marker in find_citation_markers(part):
            if marker.document_id is not None:
                title = titles.get(marker.document_id)
                lines.append(
                    f'{marker.text}: the publication "{title}"'
                    if title
                    else f"{marker.text}: a publication"
                )
            elif marker.dataset_id is not None:
                lines.append(f"{marker.text}: {_dataset(datasets.get(marker.dataset_id))}")
            elif marker.data_query_id is not None:
                record = lookups.data_queries.records.get(marker.data_query_id)
                urn = record.dataset_urn if record is not None else None
                dataset = _dataset(datasets.get(urn) if urn else None)
                lines.append(f"{marker.text}: a data query on {dataset}")
        return lines

    return GuardSources(names=names, texts=texts, describe_citations=describe_citations)


def _dataset(record: DatasetSource | None) -> str:
    if record is not None and record.name:
        return f'the dataset "{record.name}"'
    return "a dataset"
