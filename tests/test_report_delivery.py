"""The citation step, as the research runner runs it between the graph and the report.

What is protected here: the delivered text is the settled draft with its hyperlinks gone and
each convertible citation replaced by a marker tag; that same text is what gets persisted; the
annotations follow the content; the step's stage opens only when it has work; and no failure of
any of it costs the report. The string rules themselves are `test_citations.py`'s — this suite
is about what the runner does with them.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import pytest
from aidial_sdk.chat_completion import Status
from langchain_core.documents.base import Blob
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.types import ValuesStreamPart
from mcp.types import CallToolResult

from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.research import references as references_module
from dial_deep_research.app.research import runner as runner_module
from dial_deep_research.app.research.citation_lookups import CitationLookups
from dial_deep_research.app.research.data_queries import DataQueryRecord, DataQueryStore
from dial_deep_research.app.research.dataset_metadata import CatalogueTool
from dial_deep_research.app.research.runner import CITATIONS_ACTIVITY, ResearchRunner
from dial_deep_research.app_properties import (
    ApplicationProperties,
    DocumentMetadataSource,
    ReferenceColumn,
    ReferencesTable,
    ServerGlossary,
    ServerReferencesTable,
)
from tests.dial_spies import ChoiceSpy
from tests.mcp_fakes import CombinedClient, FakeMcpServer, structured

_TOOL_NAME = "share_documents"
_DATASET_TOOL_NAME = "list_datasets"
_CLIENT_META_KEY = "acme.example.org/client"
_CATALOGUE_TOOL = CatalogueTool(
    server_name="datasets", tool_name=_DATASET_TOOL_NAME, client_meta_key=_CLIENT_META_KEY
)
_TITLE_KEY = "publication_title"
_METADATA_SOURCE = DocumentMetadataSource(
    server_name="publications",
    resource_template="documents://metadata/{document_ids}",
    title_key=_TITLE_KEY,
)
_URL = "files/bucket/appdata/deep-research/docs/outlook.pdf"
_OTHER_URL = "files/bucket/appdata/deep-research/docs/review.pdf"


def _make_runner(*, content_already_streamed: bool = False) -> tuple[ResearchRunner, ChoiceSpy]:
    choice = ChoiceSpy()
    runner = ResearchRunner(  # type: ignore[arg-type]
        choice, content_already_streamed=content_already_streamed
    )
    return runner, choice


def _settle(
    runner: ResearchRunner,
    report: str,
    *,
    transcript: list[Any] | None = None,
    research_stopped_by: str | None = None,
) -> None:
    """Put the runner in the state the graph leaves it in: a transcript and a settled draft, and
    the limit that stopped research, if one did."""
    runner._handle_part(
        ValuesStreamPart(
            type="values",
            ns=(),
            data={
                "research_agent_messages": (
                    transcript if transcript is not None else [HumanMessage(content="q")]
                ),
                "reports": [report],
                "research_stopped_by": research_stopped_by,
            },
            interrupts=(),
        )
    )


def _sharing_tool(
    *,
    urls: dict[str, str] | None = None,
    artifact: Any = None,
    raises: Exception | None = None,
    calls: list[list[int]] | None = None,
) -> BaseTool:
    """A file-sharing tool shaped like the MCP adapter's: the mapping in the artifact."""
    payload = artifact if urls is None else {"structured_content": urls}

    async def share(document_ids: list[int]) -> tuple[str, Any]:
        if calls is not None:
            calls.append(document_ids)
        if raises is not None:
            raise raises
        return "the mapping, serialized as text", payload

    return StructuredTool.from_function(
        coroutine=share,
        name=_TOOL_NAME,
        description="Copy each document into the caller's storage and return its URL.",
        response_format="content_and_artifact",
    )


class _MetadataClient:
    """Answers the document-metadata read, and records the URIs it was asked for.

    A stub rather than a live client: what the read costs the delivery is decided by the answer,
    and every answer shape is exercised in `test_document_metadata.py`.
    """

    def __init__(
        self,
        titles: dict[int, str] | None = None,
        *,
        metadata: dict[int, dict[str, Any]] | None = None,
        raises: Exception | None = None,
    ) -> None:
        # `titles` is the short form for a suite that only cares about the label; `metadata`
        # answers with whole objects, which is what a References row reads its columns out of.
        self._metadata = {i: {_TITLE_KEY: title} for i, title in (titles or {}).items()}
        self._metadata.update(metadata or {})
        self._raises = raises
        self.requested_uris: list[str] = []

    async def get_resources(self, server_name: str, *, uris: list[str]) -> list[Blob]:
        self.requested_uris.extend(uris)
        if self._raises is not None:
            raise self._raises
        body = {str(i): fields for i, fields in self._metadata.items()}
        return [Blob.from_data(data=json.dumps(body), mime_type="application/json")]


class _UnreadableMetadataClient(_MetadataClient):
    async def get_resources(self, server_name: str, *, uris: list[str]) -> list[Blob]:
        self.requested_uris.extend(uris)
        return [Blob.from_data(data="not json at all", mime_type="application/json")]


def _catalogue_tool(
    *,
    datasets: list[dict[str, Any]] | None = None,
    structured_content: Any = None,
    explorer_links: dict[str, str] | None = None,
    raises: Exception | None = None,
    calls: list[dict[str, Any]] | None = None,
) -> FakeMcpServer:
    """A dataset server answering its list-datasets tool with the catalogue as structured content,
    and `explorer_links` by URN in `_meta` under the client meta key."""
    content = structured_content if datasets is None else {"datasets": datasets}
    meta = (
        {
            _CLIENT_META_KEY: {
                "datasets": [
                    {"id": urn, "dataExplorerUrl": url} for urn, url in explorer_links.items()
                ]
            }
        }
        if explorer_links is not None
        else None
    )

    def list_datasets(arguments: dict[str, Any]) -> CallToolResult:
        if calls is not None:
            calls.append(arguments)
        if raises is not None:
            raise raises
        return structured(content, meta=meta)

    return FakeMcpServer({_DATASET_TOOL_NAME: list_datasets})


_DOCUMENTS_TABLE = ServerReferencesTable(
    server_type="generic_rag",
    table=ReferencesTable(
        title="Documents",
        columns=(
            ReferenceColumn(heading="Publication", key=_TITLE_KEY),
            ReferenceColumn(heading="Published", key="publication_date"),
        ),
    ),
)

_DATASETS_TABLE = ServerReferencesTable(
    server_type="statgpt",
    table=ReferencesTable(
        title="Datasets",
        columns=(
            ReferenceColumn(heading="Dataset", key="name"),
            ReferenceColumn(heading="Last update", key="lastUpdated"),
        ),
    ),
)

_REFERENCES_HEADING = "References"
_REFERENCES_EMPTY_TEXT = "This report cites no source."
_RESEARCH_STOPPED_NOTE = "Research stopped early, so this report may be incomplete."


def _with_empty_section(text: str) -> str:
    """The delivered text for a report whose cited sources no configured table lists."""
    return f"{text}\n\n## {_REFERENCES_HEADING}\n\n{_REFERENCES_EMPTY_TEXT}"


async def _deliver(
    runner: ResearchRunner,
    *,
    tool: BaseTool | None = None,
    configured_tool_name: str | None = _TOOL_NAME,
    mcp_client: Any = None,
    metadata_source: DocumentMetadataSource | None = None,
    dataset_tool: FakeMcpServer | None = None,
    configured_dataset_tool_name: str | None = None,
    data_queries: DataQueryStore | None = None,
    lookups: CitationLookups | None = None,
    pill_title_max_chars: int | None = 20,
    filter_line_max_chars: int = 80,
    references_heading: str = _REFERENCES_HEADING,
    references_empty_text: str = _REFERENCES_EMPTY_TEXT,
    references_tables: tuple[ServerReferencesTable, ...] = (),
    glossary: ServerGlossary | None = None,
    data_sources: DataSources | None = None,
    research_stopped_note: str = _RESEARCH_STOPPED_NOTE,
) -> None:
    """Deliver the settled report. Every delivery appends the References section, so a test that
    configures no table for its sources gets the section's cited-nothing text."""
    resources = mcp_client or _MetadataClient()
    await runner._deliver_report(
        file_sharing_tool=tool,
        configured_tool_name=configured_tool_name,
        lookups=lookups
        or CitationLookups(
            dataset_tool=_CATALOGUE_TOOL if dataset_tool is not None else None,
            client=(
                CombinedClient(resources=resources, tools=dataset_tool).client()
                if dataset_tool is not None
                else resources
            ),
            document_source=metadata_source,
            data_queries=data_queries or DataQueryStore(),
        ),
        configured_dataset_tool_name=configured_dataset_tool_name,
        pill_title_max_chars=pill_title_max_chars,
        filter_line_max_chars=filter_line_max_chars,
        references_heading=references_heading,
        references_empty_text=references_empty_text,
        references_tables=references_tables,
        glossary=glossary,
        data_sources=data_sources or DataSources(text="The topics map."),
        research_stopped_note=research_stopped_note,
    )


# --- the delivered text -------------------------------------------------------------------------


async def test_a_convertible_citation_is_delivered_as_a_marker_tag() -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert "[doc 442, page 3]" not in choice.content
    assert '<cit data-id="' in choice.content
    assert len(choice.chunks) == 1
    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == ["doc 442, page 3"]
    assert annotations[0]["body"]["source"]["attachment"]["url"] == _URL


async def test_the_delivered_text_goes_to_the_assistant_content_alone() -> None:
    """The run's messages, which the research record stores, gain no message of the report."""
    runner, choice = _make_runner()
    transcript = [HumanMessage(content="q")]
    _settle(runner, "Defaults rise. [doc 442, page 3]", transcript=transcript)

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert '<cit data-id="' in choice.content
    assert runner._messages == transcript


async def test_a_hyperlink_is_removed_even_with_no_file_sharing_tool() -> None:
    """The hyperlink rule has no configuration switch; the citation conversion does."""
    runner, choice = _make_runner()
    _settle(runner, "See the [latest outlook](https://example.org/o) — [doc 442, page 3].")

    await _deliver(runner, tool=None, configured_tool_name=None)

    assert choice.content == _with_empty_section("See the latest outlook — [doc 442, page 3].")
    assert choice.chunks == []


async def test_one_call_carries_every_cited_document_id_once() -> None:
    runner, _ = _make_runner()
    _settle(
        runner,
        "One [doc 442, page 3]. Two [doc 12, page 1]. Again [doc 442, page 9].",
    )
    calls: list[list[int]] = []

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL, "12": _OTHER_URL}, calls=calls))

    assert calls == [[442, 12]]


async def test_a_partially_resolved_response_converts_what_it_can() -> None:
    runner, choice = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert "[doc 442, page 3]" not in choice.content
    assert "[doc 12, page 1]" in choice.content


async def test_a_report_that_cites_nothing_is_delivered_unchanged() -> None:
    runner, choice = _make_runner()
    _settle(runner, "## Overview\n\nNothing was found.")
    calls: list[list[int]] = []

    await _deliver(runner, tool=_sharing_tool(urls={}, calls=calls))

    assert choice.content == _with_empty_section("## Overview\n\nNothing was found.")
    assert calls == []
    assert choice.chunks == []


async def test_preparation_text_still_gets_its_separator() -> None:
    runner, choice = _make_runner(content_already_streamed=True)
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content.startswith("\n\nDefaults rise. ")


async def test_a_stopped_runs_content_starts_with_the_note() -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]", research_stopped_by="time")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content.startswith(f"{_RESEARCH_STOPPED_NOTE}\n\nDefaults rise. ")
    assert choice.content.count(_RESEARCH_STOPPED_NOTE) == 1


async def test_the_note_follows_the_separator_when_preparation_streamed_text() -> None:
    runner, choice = _make_runner(content_already_streamed=True)
    _settle(runner, "Defaults rise. [doc 442, page 3]", research_stopped_by="context")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content.startswith(f"\n\n{_RESEARCH_STOPPED_NOTE}\n\nDefaults rise. ")


async def test_a_complete_run_carries_no_note() -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert _RESEARCH_STOPPED_NOTE not in choice.content
    assert choice.content.startswith("Defaults rise. ")


async def test_every_annotation_still_claims_its_tag_after_the_note() -> None:
    runner, choice = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].", research_stopped_by="time")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL, "12": _OTHER_URL}))

    annotations = _annotations(choice)
    assert len(annotations) == 2
    for annotation in annotations:
        tag = f'<cit data-id="{annotation["target"]["selector"]["id"]}"></cit>'
        assert choice.content.index(tag) > len(_RESEARCH_STOPPED_NOTE)


async def test_the_citation_step_does_not_process_the_note() -> None:
    """The note is outside the draft: a citation marker in it is neither shared nor converted."""
    note = "Research stopped early, so this report may not cover [doc 12, page 1]."
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]", research_stopped_by="time")
    calls: list[list[int]] = []

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL, "12": _OTHER_URL}, calls=calls),
        research_stopped_note=note,
    )

    assert calls == [[442]]
    assert choice.content.startswith(f"{note}\n\nDefaults rise. ")
    assert [a["body"]["title"] for a in _annotations(choice)] == ["doc 442, page 3"]


async def test_a_turn_with_no_report_delivers_nothing() -> None:
    runner, choice = _make_runner()
    _settle(runner, "")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content == ""
    assert choice.chunks == []
    assert runner._messages == [HumanMessage(content="q")]


# --- the annotations reach the choice after the content -----------------------------------------


async def test_the_annotations_follow_the_content() -> None:
    """The client reads them off a finished message, and content is append-only."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")
    sent: list[str] = []
    original_append = choice.append_content
    original_send = choice.send_chunk

    def append(text: str) -> None:
        sent.append("content")
        original_append(text)

    def send(chunk: object) -> None:
        sent.append("annotations")
        original_send(chunk)

    choice.append_content = append  # type: ignore[method-assign]
    choice.send_chunk = send  # type: ignore[method-assign]

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert sent == ["content", "annotations"]


# --- the activity stage -------------------------------------------------------------------------


async def test_the_step_announces_itself_while_it_resolves_documents() -> None:
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.stage_titles == ["Writing the report", CITATIONS_ACTIVITY]
    assert choice.open_stages == []


async def test_the_content_arrives_after_the_step_closed_its_stage() -> None:
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    citation_stage = choice.stages[-1]
    assert citation_stage.status is Status.COMPLETED
    assert choice.content.startswith("Defaults rise.")


async def test_a_step_with_nothing_to_do_opens_no_stage() -> None:
    """It would open and close in the same instant, which renders as a finished step."""
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "## Overview\n\nNothing was found.")

    await _deliver(runner, tool=_sharing_tool(urls={}))

    assert choice.stage_titles == ["Writing the report"]
    assert choice.open_stages == []


async def test_a_draft_carrying_only_a_link_still_announces_the_edit() -> None:
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "See the [latest outlook](https://example.org/o).")

    await _deliver(runner, tool=None, configured_tool_name=None)

    assert choice.stage_titles == ["Writing the report", CITATIONS_ACTIVITY]


# --- every failure costs the citations and never the report -------------------------------------


async def test_no_configured_tool_is_not_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Inline citations are switched off there, so every turn would otherwise warn."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.DEBUG, logger=runner_module.logger.name):
        await _deliver(runner, tool=None, configured_tool_name=None)

    assert choice.content == _with_empty_section("Defaults rise. [doc 442, page 3]")
    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == []
    assert any("no MCP server names a file-sharing tool" in r.message for r in caplog.records)


async def test_a_configured_tool_the_server_does_not_advertise_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=None, configured_tool_name=_TOOL_NAME)

    assert choice.content == _with_empty_section("Defaults rise. [doc 442, page 3]")
    warning = _one_warning(caplog)
    assert "kind=tool_not_advertised" in warning
    assert f"tool={_TOOL_NAME}" in warning


async def test_a_failing_tool_call_delivers_every_marker_as_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(raises=RuntimeError("no")))

    assert choice.content == _with_empty_section("Defaults rise. [doc 442, page 3]")
    assert choice.chunks == []
    assert "kind=call_failed" in _one_warning(caplog)


async def test_an_unreadable_response_delivers_every_marker_as_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(artifact={"structured_content": ["a list"]}))

    assert choice.content == _with_empty_section("Defaults rise. [doc 442, page 3]")
    assert "kind=unreadable_result" in _one_warning(caplog)


async def test_a_response_with_no_structured_result_delivers_every_marker_as_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(artifact=None))

    assert choice.content == _with_empty_section("Defaults rise. [doc 442, page 3]")
    assert "kind=no_structured_result" in _one_warning(caplog)


async def test_an_id_the_response_omitted_warns_with_its_count_and_nothing_else(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """That document's citations lost their pills, which the counts alone would not show."""
    runner, choice = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    warning = _one_warning(caplog)
    assert "kind=ids_unresolved" in warning
    assert "ids_unresolved=1" in warning
    assert "12" not in warning.replace(f"tool={_TOOL_NAME}", "")
    assert _URL not in warning


async def test_an_exception_in_the_link_pass_delivers_the_settled_draft(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "See https://example.org/o — [doc 442, page 3].")
    monkeypatch.setattr(runner_module, "remove_hyperlinks", _raise)

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content == "See https://example.org/o — [doc 442, page 3]."
    assert choice.chunks == []
    assert "kind=link_pass_failed" in _one_warning(caplog)


async def test_an_exception_in_the_conversion_keeps_the_link_removal(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "See the [latest outlook](https://example.org/o) — [doc 442, page 3].")
    monkeypatch.setattr(runner_module, "convert_citations", _raise)

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content == "See the latest outlook — [doc 442, page 3]."
    assert choice.chunks == []
    assert "kind=conversion_failed" in _one_warning(caplog)


async def test_a_failed_emission_leaves_its_tags_unclaimed(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The content is already appended and DIAL content is append-only: nothing is retried."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")
    monkeypatch.setattr(runner_module, "send_annotations", _raise)

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert '<cit data-id="' in choice.content
    assert choice.chunks == []
    assert "kind=emission_failed" in _one_warning(caplog)


# --- the step's own INFO event ------------------------------------------------------------------


async def test_the_step_reports_its_counts_and_no_url(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, _ = _make_runner()
    _settle(
        runner,
        "See the [latest outlook](https://example.org/o).\n\n"
        "One [doc 442, page 3]. Two [doc 12, page 1]. Again [doc 442, page 9].",
    )

    with caplog.at_level(logging.INFO, logger="dial_deep_research.app.research.runner"):
        await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    event = next(r.getMessage() for r in caplog.records if "Report citations resolved" in r.message)
    assert "documents_requested=2" in event
    assert "documents_resolved=1" in event
    assert "annotations=2" in event
    assert "markers_left=1" in event
    assert "hyperlinks_removed=1" in event
    assert _URL not in event


async def test_the_step_reports_even_when_it_converted_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, _ = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.INFO, logger="dial_deep_research.app.research.runner"):
        await _deliver(runner, tool=_sharing_tool(raises=RuntimeError("no")))

    event = next(r.getMessage() for r in caplog.records if "Report citations resolved" in r.message)
    assert "documents_requested=1" in event
    assert "documents_resolved=0" in event
    assert "annotations=0" in event
    assert "markers_left=1" in event


def _raise(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("this pass blew up")


def _one_warning(caplog: pytest.LogCaptureFixture) -> str:
    warnings = [
        record.getMessage() for record in caplog.records if record.levelno == logging.WARNING
    ]
    assert len(warnings) == 1, warnings
    return warnings[0]


# --- document titles ----------------------------------------------------------------------------


_TITLE = "Market Outlook 2025"


async def test_a_resolved_title_labels_the_pill_and_its_popup_entry() -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        mcp_client=_MetadataClient({442: _TITLE}),
        metadata_source=_METADATA_SOURCE,
    )

    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == [f"{_TITLE}, page 3"]
    assert annotations[0]["body"]["source"]["attachment"]["title"] == f"{_TITLE}, page 3"


async def test_one_read_asks_about_every_cited_document() -> None:
    """The ids come from the report text alone, which is what frees the read from waiting."""
    runner, _ = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")
    client = _MetadataClient({442: _TITLE})

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        mcp_client=client,
        metadata_source=_METADATA_SOURCE,
    )

    assert client.requested_uris == ["documents://metadata/442,12"]


async def test_a_title_for_a_document_that_resolved_no_url_is_not_shown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It draws no pill, so the title reaches no label and is counted among none."""
    runner, choice = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")

    with caplog.at_level(logging.INFO):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            mcp_client=_MetadataClient({442: _TITLE, 12: "A Title Never Shown"}),
            metadata_source=_METADATA_SOURCE,
        )

    assert "[doc 12, page 1]" in choice.content
    assert "A Title Never Shown" not in choice.content
    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == [f"{_TITLE}, page 3"]
    event = next(r.message for r in caplog.records if "Report citations resolved" in r.message)
    assert "documents_requested=2 documents_resolved=1 documents_titled=1" in event


async def test_a_channel_serving_no_documents_labels_every_pill_from_its_marker(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A document server must name a metadata resource, so no source means no document server —
    a routine configuration that must not warn on every report it delivers."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")
    client = _MetadataClient({442: _TITLE})

    with caplog.at_level(logging.DEBUG, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            mcp_client=client,
            metadata_source=None,
        )

    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == ["doc 442, page 3"]
    assert client.requested_uris == []
    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == []
    assert any("no MCP server serves documents" in r.message for r in caplog.records)


async def test_a_failing_metadata_read_still_delivers_every_pill(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            mcp_client=_MetadataClient(raises=RuntimeError("connection reset")),
            metadata_source=_METADATA_SOURCE,
        )

    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == ["doc 442, page 3"]
    assert "kind=metadata_read_failed" in _one_warning(caplog)


async def test_an_unreadable_metadata_answer_still_delivers_every_pill(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            mcp_client=_UnreadableMetadataClient(),
            metadata_source=_METADATA_SOURCE,
        )

    assert '<cit data-id="' in choice.content
    assert "kind=metadata_unreadable_result" in _one_warning(caplog)


async def test_a_document_carrying_no_title_does_not_warn(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A channel's metadata is its own; a missing key there costs a label, not a pill."""
    runner, choice = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")

    with caplog.at_level(logging.DEBUG, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL, "12": _OTHER_URL}),
            mcp_client=_MetadataClient({442: _TITLE}),
            metadata_source=_METADATA_SOURCE,
        )

    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == [f"{_TITLE}, page 3", "doc 12, page 1"]
    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == []


async def test_the_step_event_counts_resolved_and_titled_documents(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, _ = _make_runner()
    _settle(runner, "One [doc 442, page 3]. Two [doc 12, page 1].")

    with caplog.at_level(logging.INFO):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL, "12": _OTHER_URL}),
            mcp_client=_MetadataClient({442: _TITLE}),
            metadata_source=_METADATA_SOURCE,
        )

    event = next(r.message for r in caplog.records if "Report citations resolved" in r.message)
    assert "documents_requested=2 documents_resolved=2 documents_titled=1" in event
    assert _TITLE not in event


# --- dataset citations ---------------------------------------------------------------------------


_URN = "IMF:WEO(1.0.0)"
_DATASET_NAME = "World Economic Outlook"
_PORTAL_URL = "https://portal.example.org/datasets/imf-weo"
_RECORD = {"id": _URN, "name": _DATASET_NAME, "url": _PORTAL_URL, "lastUpdated": "2025-04-30"}


def _dataset_annotations(choice: ChoiceSpy) -> list[dict[str, Any]]:
    return choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]


async def test_a_cited_dataset_is_delivered_as_a_pill_opening_its_page() -> None:
    runner, choice = _make_runner()
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    await _deliver(
        runner,
        configured_tool_name=None,
        dataset_tool=_catalogue_tool(datasets=[_RECORD]),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert f"[dataset {_URN}]" not in choice.content
    assert '<cit data-id="' in choice.content
    annotation = _dataset_annotations(choice)[0]
    assert annotation["body"]["title"] == f"{_DATASET_NAME} dataset - last update 2025-04-30"
    assert annotation["body"]["source"]["attachment"]["url"] == _PORTAL_URL
    assert annotation["body"]["source"]["attachment"]["type"] == "text/html"
    assert "quote" not in annotation["body"]
    assert "selector" not in annotation["body"]


_EXPLORER_URL = "https://portal.example.org/explorer?urn=IMF:WEO(1.0.0)"


async def test_a_cited_dataset_with_an_explorer_link_opens_it_inline_and_in_its_row() -> None:
    """The catalogue fetched at the citation step keeps the result's `_meta`, so the inline pill
    and the References row both open the data explorer rather than the dataset's page."""
    runner, choice = _make_runner()
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    await _deliver(
        runner,
        configured_tool_name=None,
        dataset_tool=_catalogue_tool(datasets=[_RECORD], explorer_links={_URN: _EXPLORER_URL}),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
        references_tables=(_DATASETS_TABLE,),
    )

    inline, row = _annotations(choice)
    assert inline["body"]["source"]["attachment"]["url"] == _EXPLORER_URL
    assert row["body"]["title"] == _DATASET_NAME
    assert row["body"]["source"]["attachment"]["url"] == _EXPLORER_URL


async def test_a_document_and_a_dataset_citation_are_both_delivered() -> None:
    runner, choice = _make_runner()
    _settle(runner, f"One [doc 442, page 3]. Two [dataset {_URN}].")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        dataset_tool=_catalogue_tool(datasets=[_RECORD]),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert [a["body"]["title"] for a in _dataset_annotations(choice)] == [
        "doc 442, page 3",
        f"{_DATASET_NAME} dataset - last update 2025-04-30",
    ]


async def test_the_three_resolutions_are_issued_together() -> None:
    """None of them waits on another: the ids each needs come from the report text alone."""
    order: list[str] = []

    async def _slow_sharing(document_ids: list[int]) -> tuple[str, Any]:
        order.append("file-sharing started")
        await asyncio.sleep(0)
        order.append("file-sharing finished")
        return "mapping", {"structured_content": {"442": _URL}}

    sharing_tool = StructuredTool.from_function(
        coroutine=_slow_sharing,
        name=_TOOL_NAME,
        description="Copy each document into the caller's storage and return its URL.",
        response_format="content_and_artifact",
    )

    class _RecordingMetadataClient(_MetadataClient):
        async def get_resources(self, server_name: str, *, uris: list[str]) -> list[Blob]:
            order.append("metadata read started")
            return await super().get_resources(server_name, uris=uris)

    calls: list[dict[str, Any]] = []
    runner, _ = _make_runner()
    _settle(runner, f"One [doc 442, page 3]. Two [dataset {_URN}].")

    await _deliver(
        runner,
        tool=sharing_tool,
        mcp_client=_RecordingMetadataClient({442: _TITLE}),
        metadata_source=_METADATA_SOURCE,
        dataset_tool=_catalogue_tool(datasets=[_RECORD], calls=calls),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert order.index("metadata read started") < order.index("file-sharing finished")
    assert len(calls) == 1


async def test_a_report_citing_no_dataset_makes_no_catalogue_call() -> None:
    calls: list[dict[str, Any]] = []
    runner, _ = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        dataset_tool=_catalogue_tool(datasets=[_RECORD], calls=calls),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert calls == []


async def test_no_configured_dataset_tool_is_not_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Naming the tool is optional, so an instance without one would otherwise warn per turn."""
    runner, choice = _make_runner()
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=None,
            configured_dataset_tool_name=None,
        )

    assert choice.content == _with_empty_section(f"Growth slowed. [dataset {_URN}]")
    assert choice.chunks == []
    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == []


async def test_a_configured_dataset_tool_the_server_does_not_advertise_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=None,
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
        )

    assert choice.content == _with_empty_section(f"Growth slowed. [dataset {_URN}]")
    warning = _one_warning(caplog)
    assert "kind=dataset_tool_not_advertised" in warning
    assert f"tool={_DATASET_TOOL_NAME}" in warning


@pytest.mark.parametrize(
    ("tool_kwargs", "kind"),
    [
        pytest.param({"raises": RuntimeError("no")}, "dataset_call_failed", id="the-call-raises"),
        pytest.param(
            {"structured_content": None}, "dataset_no_structured_result", id="no-structured-result"
        ),
        pytest.param(
            {"structured_content": {"items": []}},
            "dataset_unreadable_result",
            id="unreadable-answer",
        ),
    ],
)
async def test_a_failed_catalogue_read_delivers_every_dataset_marker_as_text(
    caplog: pytest.LogCaptureFixture, tool_kwargs: dict[str, Any], kind: str
) -> None:
    runner, choice = _make_runner()
    _settle(runner, f"One [doc 442, page 3]. Two [dataset {_URN}].")

    with caplog.at_level(logging.WARNING, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            dataset_tool=_catalogue_tool(**tool_kwargs),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
        )

    # The document's pill is drawn all the same: the two resolutions fail independently.
    assert f"[dataset {_URN}]" in choice.content
    assert [a["body"]["title"] for a in _dataset_annotations(choice)] == ["doc 442, page 3"]
    assert f"kind={kind}" in _one_warning(caplog)


async def test_a_dataset_the_catalogue_reports_without_a_page_does_not_warn(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Whether a dataset has a portal page is the channel's own data, not a fault."""
    runner, choice = _make_runner()
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    with caplog.at_level(logging.INFO):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=_catalogue_tool(datasets=[{"id": _URN, "name": _DATASET_NAME}]),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
        )

    assert choice.content == _with_empty_section(f"Growth slowed. [dataset {_URN}]")
    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == []
    event = next(r.message for r in caplog.records if "Report citations resolved" in r.message)
    assert "datasets_requested=1 datasets_resolved=0" in event


async def test_the_step_event_counts_requested_and_resolved_datasets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    other = "IMF:PRIMARY_COMMODITY_PRICES(1.0.0)"
    runner, _ = _make_runner()
    _settle(runner, f"One [dataset {_URN}]. Two [dataset {other}].")

    with caplog.at_level(logging.INFO):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=_catalogue_tool(datasets=[_RECORD]),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
        )

    event = next(r.message for r in caplog.records if "Report citations resolved" in r.message)
    assert "datasets_requested=2 datasets_resolved=1" in event
    assert _DATASET_NAME not in event
    assert _PORTAL_URL not in event
    assert _URN not in event


async def test_the_step_announces_itself_while_it_resolves_datasets() -> None:
    """A catalogue read is work worth announcing, as a file-sharing call is."""
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, f"Growth slowed. [dataset {_URN}]")

    await _deliver(
        runner,
        configured_tool_name=None,
        dataset_tool=_catalogue_tool(datasets=[_RECORD]),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert choice.stage_titles == ["Writing the report", CITATIONS_ACTIVITY]
    assert choice.open_stages == []


# --- the References section ---------------------------------------------------------------------


_DATE_KEY = "publication_date"


def _annotations(choice: ChoiceSpy) -> list[dict[str, Any]]:
    return choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]


def _section_of(choice: ChoiceSpy) -> str:
    return choice.content[choice.content.rindex("## References") :]


async def test_the_section_is_appended_after_the_conversion() -> None:
    """The pills are in the text, and the section the app built follows them."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        metadata_source=_METADATA_SOURCE,
        mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE, _DATE_KEY: "2025-03-01"}}),
        references_tables=(_DOCUMENTS_TABLE,),
    )

    assert '<cit data-id="' in choice.content
    assert choice.content.index("<cit") < choice.content.index("## References")
    assert "### Documents" in choice.content
    # The document resolved a PDF URL, so its row is a pill labelled with the title.
    [inline, row] = _annotations(choice)
    assert f'| <cit data-id="{row["target"]["selector"]["id"]}"></cit> | 2025-03-01 |' in (
        _section_of(choice)
    )
    assert row["body"]["title"] == _TITLE
    assert inline["body"]["title"] == f"{_TITLE}, page 3"


async def test_every_cited_source_is_listed_even_without_a_pill() -> None:
    """A document that resolved no URL keeps its marker text and still earns its row."""
    runner, choice = _make_runner()
    _settle(runner, "One. [doc 442, page 3] Two. [doc 9, page 1]")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        metadata_source=_METADATA_SOURCE,
        mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE}}),
        references_tables=(_DOCUMENTS_TABLE,),
    )

    assert "[doc 9, page 1]" in choice.content
    assert [a["body"]["title"] for a in _annotations(choice)] == [f"{_TITLE}, page 3", _TITLE]
    # The document with no URL is listed from its identifier, as text, rather than dropped.
    assert "| doc 9 |" in _section_of(choice)


async def test_a_dataset_with_no_portal_page_is_still_listed() -> None:
    runner, choice = _make_runner()
    _settle(runner, f"A claim. [dataset {_URN}]")

    await _deliver(
        runner,
        configured_tool_name=None,
        dataset_tool=_catalogue_tool(datasets=[{"id": _URN, "name": _DATASET_NAME}]),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
        references_tables=(_DATASETS_TABLE,),
    )

    assert f"[dataset {_URN}]" in choice.content
    assert f"| {_DATASET_NAME} |  |" in choice.content


async def test_a_report_citing_nothing_says_so_in_the_section() -> None:
    runner, choice = _make_runner()
    _settle(runner, "## Overview\n\nNothing was found.")

    await _deliver(
        runner,
        configured_tool_name=None,
        references_tables=(_DOCUMENTS_TABLE, _DATASETS_TABLE),
    )

    assert choice.content.endswith("## References\n\nThis report cites no source.")
    assert "### Documents" not in choice.content


async def test_a_section_the_writer_wrote_keeps_every_section_after_it() -> None:
    """Delivery removes nothing: a draft that spent its last version on its own references
    section is delivered with that section, with the Conclusion below it, and with the app's."""
    runner, choice = _make_runner()
    _settle(
        runner,
        "Defaults rise. [doc 442, page 3]\n\n"
        "## References\n\n| id | title |\n| 442 | Recalled |\n\n"
        "## Conclusion\n\nThe bottom line.\n",
    )

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        metadata_source=_METADATA_SOURCE,
        mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE}}),
        references_tables=(_DOCUMENTS_TABLE,),
    )

    assert "## Conclusion" in choice.content
    assert "The bottom line." in choice.content
    assert "Recalled" in choice.content
    # The app's section is the last thing in the text, and it is the one built from the metadata.
    assert choice.content.count("## References") == 2
    assert choice.content.rindex("## References") > choice.content.index("## Conclusion")
    assert _annotations(choice)[-1]["body"]["title"] == _TITLE


async def test_a_source_cited_only_in_the_drafts_own_section_still_gets_a_row() -> None:
    """Nothing is removed, so a citation inside the draft's own section is a citation delivered."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]\n\n## References\n\n[doc 9, page 1]\n")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        metadata_source=_METADATA_SOURCE,
        mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE}, 9: {_TITLE_KEY: "Other"}}),
        references_tables=(_DOCUMENTS_TABLE,),
    )

    # Document 9 resolved no URL, so its row is text; document 442's row is a pill.
    assert "| Other |" in _section_of(choice)
    assert _annotations(choice)[-1]["body"]["title"] == _TITLE


async def test_row_pills_follow_the_inline_pills_and_open_the_first_page(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Row annotations continue the array's indices, and the (8c) count stays the inline one."""
    runner, choice = _make_runner()
    _settle(
        runner,
        f"One. [doc 442, page 7]\n\nTwo. [doc 442, page 2]\n\nThree. [dataset {_URN}]",
    )

    with caplog.at_level(logging.INFO):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            metadata_source=_METADATA_SOURCE,
            mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE}}),
            dataset_tool=_catalogue_tool(datasets=[_RECORD]),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
            references_tables=(_DOCUMENTS_TABLE, _DATASETS_TABLE),
        )

    annotations = _annotations(choice)
    assert [a["index"] for a in annotations] == [0, 1, 2, 3, 4]
    document_row, dataset_row = annotations[3], annotations[4]
    assert document_row["body"]["title"] == _TITLE
    # Cited at pages 7 and 2, the row still opens the document where it begins.
    assert document_row["body"]["selector"]["page"] == 1
    assert dataset_row["body"]["title"] == _DATASET_NAME
    assert dataset_row["body"]["source"]["attachment"]["url"] == _PORTAL_URL
    tag_ids = [a["target"]["selector"]["id"] for a in annotations]
    assert len(set(tag_ids)) == len(tag_ids)
    event = next(r.message for r in caplog.records if "Report citations resolved" in r.message)
    assert "annotations=3 " in event


async def test_a_build_failing_after_some_rows_became_pills_adds_no_row_annotation(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Row annotations reach the delivery only with the section they belong to."""
    real_build_row_annotation = references_module.build_row_annotation
    built: list[Any] = []

    def second_row_explodes(**kwargs: Any) -> Any:
        if built:
            raise RuntimeError("the second row cannot be built")
        built.append(real_build_row_annotation(**kwargs))
        return built[-1]

    monkeypatch.setattr(references_module, "build_row_annotation", second_row_explodes)
    runner, choice = _make_runner()
    _settle(runner, "One. [doc 442, page 3]\n\nTwo. [doc 9, page 1]")

    with caplog.at_level(logging.WARNING):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL, "9": _URL}),
            references_tables=(_DOCUMENTS_TABLE,),
        )

    assert len(built) == 1
    assert "## References" not in choice.content
    assert [a["body"]["title"] for a in _annotations(choice)] == [
        "doc 442, page 3",
        "doc 9, page 1",
    ]
    assert "kind=references_build_failed" in caplog.text


async def test_a_pill_under_the_default_budget_carries_the_whole_title() -> None:
    """A channel naming no budget gets every pill whole, inline and in a References row."""
    long_title = "Market Outlook 2025: Trade, Growth and the Road Ahead"
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        metadata_source=_METADATA_SOURCE,
        mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: long_title}}),
        pill_title_max_chars=ApplicationProperties.model_fields["max_pill_title_chars"].default,
        references_tables=(_DOCUMENTS_TABLE,),
    )

    inline, row = _annotations(choice)
    assert inline["body"]["source"]["attachment"]["title"] == f"{long_title}, page 3"
    assert row["body"]["source"]["attachment"]["title"] == long_title


async def test_a_failed_section_build_keeps_the_pills(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The build is the last pass, so its failure costs the section and nothing else."""

    def explode(*args: Any, **kwargs: Any) -> str:
        raise RuntimeError("no section today")

    monkeypatch.setattr(runner_module, "build_references_section", explode)
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.WARNING):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            references_tables=(_DOCUMENTS_TABLE,),
        )

    assert '<cit data-id="' in choice.content
    assert "## References" not in choice.content
    assert "kind=references_build_failed" in caplog.text
    # The inline pill survives; no row annotation is emitted for a section that was not built.
    assert [a["body"]["title"] for a in _annotations(choice)] == ["doc 442, page 3"]


async def test_a_built_section_is_recorded_nowhere_of_its_own(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The section is built for every report, so the ordinary case earns no record at all."""
    runner, choice = _make_runner()
    _settle(runner, "Defaults rise. [doc 442, page 3]")

    with caplog.at_level(logging.DEBUG, logger=runner_module.logger.name):
        await _deliver(
            runner,
            tool=_sharing_tool(urls={"442": _URL}),
            metadata_source=_METADATA_SOURCE,
            mcp_client=_MetadataClient(metadata={442: {_TITLE_KEY: _TITLE}}),
            references_tables=(_DOCUMENTS_TABLE,),
        )

    assert "## References" in choice.content
    assert "references" not in caplog.text.lower()


# --- data-query citations -----------------------------------------------------------------------

_QUERY_URL = "https://portal.example.org/explorer?urn=IMF:WEO(1.0.0)&filter=A.DE.GDP"


def _captured(
    query_id: str, *, url: str | None = _QUERY_URL, urn: str | None = _URN
) -> DataQueryRecord:
    meta = {"queryId": query_id, **({"dataExplorerUrl": url} if url else {})}
    content: dict[str, Any] = {
        "queryId": query_id,
        "seriesCount": 2,
        "filters": [
            {
                "dimensionId": "COUNTRY",
                "dimensionName": "Country",
                "operator": "in",
                "values": [{"id": "DE", "name": "Germany"}],
            }
        ],
        **({"datasetUrn": urn} if urn else {}),
    }
    return DataQueryRecord.model_validate({"_meta": meta, "structured_content": content})


def _store(*records: DataQueryRecord, unreadable_payloads: int = 0) -> DataQueryStore:
    return DataQueryStore(
        records={record.meta["queryId"]: record for record in records if record.meta},
        unreadable_payloads=unreadable_payloads,
    )


def _resolved_event(caplog: pytest.LogCaptureFixture) -> str:
    return next(r.getMessage() for r in caplog.records if "Report citations resolved" in r.message)


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


async def test_a_report_citing_only_data_queries_lists_their_dataset_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "One [data_query dq_0000000001]. Two [data_query dq_0000000002].")
    calls: list[dict[str, Any]] = []

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=_catalogue_tool(datasets=[_RECORD], calls=calls),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
            data_queries=_store(_captured("dq_0000000001"), _captured("dq_0000000002")),
            references_tables=(_DATASETS_TABLE,),
        )

    assert len(calls) == 1
    inline = _dataset_annotations(choice)[:2]
    assert [a["body"]["source"]["attachment"]["url"] for a in inline] == [_QUERY_URL, _QUERY_URL]
    assert inline[0]["body"]["title"] == f"{_DATASET_NAME} dataset - last update 2025-04-30"
    assert inline[0]["body"]["quote"] == "* Country: Germany"
    # One References row, for the dataset both queries ran against, opening its page.
    [row] = _dataset_annotations(choice)[2:]
    assert row["body"]["source"]["attachment"]["url"] == _PORTAL_URL
    assert choice.content.count("| 2025-04-30 |") == 1
    event = _resolved_event(caplog)
    assert "datasets_requested=0 datasets_resolved=0" in event
    assert "data_queries_requested=2 data_queries_resolved=2" in event
    assert _warnings(caplog) == []


async def test_a_cited_querys_dataset_row_opens_the_explorer_and_its_pill_the_query() -> None:
    runner, choice = _make_runner()
    _settle(runner, "One [data_query dq_0000000001].")

    await _deliver(
        runner,
        configured_tool_name=None,
        dataset_tool=_catalogue_tool(datasets=[_RECORD], explorer_links={_URN: _EXPLORER_URL}),
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
        data_queries=_store(_captured("dq_0000000001")),
        references_tables=(_DATASETS_TABLE,),
    )

    pill, row = _dataset_annotations(choice)
    assert pill["body"]["source"]["attachment"]["url"] == _QUERY_URL
    assert row["body"]["source"]["attachment"]["url"] == _EXPLORER_URL


async def test_a_turn_that_captured_nothing_warns_once(caplog: pytest.LogCaptureFixture) -> None:
    runner, _ = _make_runner()
    _settle(runner, "One [data_query dq_0000000001]. Two [data_query dq_0000000002].")

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(runner, configured_tool_name=None, data_queries=DataQueryStore())

    assert _warnings(caplog) == [
        "Report cites data queries, but the turn captured no data-query records: cited_ids=2"
    ]
    assert "data_queries_requested=2 data_queries_resolved=0" in _resolved_event(caplog)


async def test_ids_the_writer_invented_warn_once_with_their_count(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, _ = _make_runner()
    _settle(runner, "A [data_query dq_1]. B [data_query dq_x]. C [data_query dq_y].")

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(runner, configured_tool_name=None, data_queries=_store(_captured("dq_1")))

    assert _warnings(caplog) == [
        "Report cites data query ids that match no captured query: unmatched_ids=2"
    ]
    assert "data_queries_requested=3 data_queries_resolved=1" in _resolved_event(caplog)


async def test_a_captured_query_without_a_link_is_a_count_not_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "A [data_query dq_1]. B [data_query dq_2].")

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(
            runner,
            configured_tool_name=None,
            data_queries=_store(_captured("dq_1"), _captured("dq_2", url=None)),
        )

    assert _warnings(caplog) == []
    assert "[data_query dq_2]" in choice.content
    assert "data_queries_requested=2 data_queries_resolved=1" in _resolved_event(caplog)


async def test_unreadable_payloads_warn_with_their_count(caplog: pytest.LogCaptureFixture) -> None:
    runner, _ = _make_runner()
    _settle(runner, "A [data_query dq_1].")

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(
            runner,
            configured_tool_name=None,
            data_queries=_store(_captured("dq_1"), unreadable_payloads=3),
        )

    assert _warnings(caplog) == [
        "Tool results carried an unreadable data-query payload in _meta: tool_results=3"
    ]


async def test_no_record_of_the_step_carries_a_query_id_a_url_or_a_filter_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, _ = _make_runner()
    _settle(runner, "A [data_query dq_0000000001]. B [data_query dq_ffffffffff].")

    with caplog.at_level(logging.DEBUG):
        await _deliver(
            runner,
            configured_tool_name=None,
            dataset_tool=_catalogue_tool(datasets=[_RECORD]),
            configured_dataset_tool_name=_DATASET_TOOL_NAME,
            data_queries=_store(_captured("dq_0000000001"), unreadable_payloads=1),
            references_tables=(_DATASETS_TABLE,),
        )

    for record in caplog.records:
        message = record.getMessage()
        for secret in ("dq_0000000001", "dq_ffffffffff", "portal.example.org", "Germany"):
            assert secret not in message, message


async def test_a_query_without_a_dataset_urn_gets_a_text_row(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "A [data_query dq_0123abcd45].")

    await _deliver(
        runner,
        configured_tool_name=None,
        data_queries=_store(_captured("dq_0123abcd45", urn=None)),
        references_tables=(_DATASETS_TABLE,),
    )

    [pill] = _dataset_annotations(choice)
    assert pill["body"]["source"]["attachment"]["title"] == "data_query dq_0123abcd45"
    assert "| data_query dq_0123abcd45 |  |" in choice.content


async def test_a_catalogue_the_review_fetched_is_not_fetched_again_at_delivery() -> None:
    runner, _ = _make_runner()
    _settle(runner, f"A [dataset {_URN}].")
    calls: list[dict[str, Any]] = []
    lookups = CitationLookups(
        dataset_tool=_CATALOGUE_TOOL,
        client=CombinedClient(
            resources=_MetadataClient(), tools=_catalogue_tool(datasets=[_RECORD], calls=calls)
        ).client(),
        document_source=None,
        data_queries=DataQueryStore(),
    )
    await lookups.prefetch(f"A [dataset {_URN}].")

    await _deliver(
        runner,
        configured_tool_name=None,
        lookups=lookups,
        configured_dataset_tool_name=_DATASET_TOOL_NAME,
    )

    assert len(calls) == 1


# --- Nothing after the settled draft fails the turn (research-resume) ------------------------------


def _errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_a_citation_step_failure_outside_its_passes_delivers_the_settled_draft(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "## Summary\n\nDefaults rise. [doc 442, page 3]")

    async def failing_step(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(runner, "_run_citation_step", failing_step)

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(runner, configured_tool_name=None)

    assert choice.content == "## Summary\n\nDefaults rise. [doc 442, page 3]"
    assert _warnings(caplog) == [
        "Report citations failed: kind=citation_step_failed error=RuntimeError"
    ]
    assert _errors(caplog) == []
    assert all(stage.status is Status.COMPLETED for stage in choice.stages)


async def test_a_report_that_cannot_be_appended_is_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class _ClosedChoice(ChoiceSpy):
        def append_content(self, text: str) -> None:
            raise RuntimeError("choice closed")

    choice = _ClosedChoice()
    runner = ResearchRunner(choice)  # type: ignore[arg-type]
    _settle(runner, "## Summary\n\nDefaults rise.")

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(runner, configured_tool_name=None)

    assert _warnings(caplog) == [
        "Report delivery step failed after the report was written: "
        "step=append_report error=RuntimeError"
    ]
    assert _errors(caplog) == []


async def test_a_citation_log_record_that_fails_is_one_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runner, choice = _make_runner()
    _settle(runner, "## Summary\n\nDefaults rise.")

    def failing_record(*args: Any, **kwargs: Any) -> None:
        raise ValueError("bad field")

    monkeypatch.setattr(runner_module, "log_citations_resolved", failing_record)

    with caplog.at_level(logging.INFO, logger=runner_module.logger.name):
        await _deliver(runner, configured_tool_name=None)

    assert "Defaults rise." in choice.content
    assert _warnings(caplog) == [
        "Report delivery step failed after the report was written: "
        "step=citation_log_record error=ValueError"
    ]
    assert _errors(caplog) == []


async def test_a_cancelled_citation_step_still_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    runner, choice = _make_runner()
    runner._set_activity("Writing the report")
    _settle(runner, "## Summary\n\nDefaults rise.")

    async def cancelled_step(*args: Any, **kwargs: Any) -> Any:
        raise asyncio.CancelledError()

    monkeypatch.setattr(runner, "_run_citation_step", cancelled_step)

    with pytest.raises(asyncio.CancelledError):
        await _deliver(runner, configured_tool_name=None)

    [activity] = choice.stages
    assert activity.status is Status.FAILED
    assert choice.content == ""
