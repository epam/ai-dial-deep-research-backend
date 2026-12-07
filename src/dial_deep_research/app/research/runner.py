"""Runs the research graph and emits it to a DIAL `Choice`.

Drives the compiled graph with one `astream(subgraphs=True)` and routes its output:
research-agent tool calls become timed DIAL stages, each research review and each report review
becomes a stage of its own — as does a delivery the version budget left unreviewed — and the report
the review loop settles on is appended once as the assistant content.

Nothing is streamed token-by-token here. A report draft may still be revised and DIAL content is
append-only, so no draft may reach the choice while the loop runs — the report is appended after
the graph finishes, from its final state. Research-agent reasoning and both reviews' structured
output never become content.

Between the graph finishing and the report being appended, the runner runs the citation step:
the hyperlinks a report may not carry are removed, each convertible citation marker becomes a
marker tag, the References section is built from the metadata the step resolved, and the
annotations claiming those tags are emitted once the text is appended (see `citations.py`,
`references.py` and the report-citations capability). Nothing about it can fail the turn.

Persistence is the caller's job. The delivered report lives only in the assistant content; the
coordinator saves the research record, built from the graph's last state: after a delivered
report from `completed_progress`, and when `run` raises from `captured_progress`, as the snapshot
a later turn resumes from.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any

from aidial_client import AsyncDial
from aidial_sdk.chat_completion import Choice, Stage, Status
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    ToolCall,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langgraph.types import StreamPart
from pydantic import BaseModel, Field

from dial_deep_research.app.data_source_calls import InvalidResultError
from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.glossary import read_definitions, read_term_list
from dial_deep_research.app.history import CrossTurnPrepState
from dial_deep_research.app.mcp_tools import load_mcp_tools
from dial_deep_research.app_properties import (
    ApplicationProperties,
    ServerGlossary,
    ServerReferencesTable,
)
from dial_deep_research.utils.dial_annotations import send_annotations
from dial_deep_research.utils.dial_stages import (
    DialStageReportFormatter,
    DialStageReportReviewFormatter,
    DialStageResearchReviewFormatter,
    DialStageResearchStoppedFormatter,
    DialStageToolCallFormatter,
    PendingToolCall,
    emit_debug_stage,
    log_tool_call_completed,
)
from dial_deep_research.utils.llm import LLMModelConfig

from .citation_lookups import CitationLookups
from .citations import (
    Annotation,
    DatasetSource,
    DatasetTableEntry,
    cited_data_query_ids,
    cited_dataset_entries,
    cited_dataset_ids,
    cited_document_ids,
    cited_glossary_terms,
    convert_citations,
    find_citation_markers,
    log_citations_resolved,
    remove_hyperlinks,
)
from .data_queries import DataQueryRecord, DataQueryStore
from .dataset_metadata import KIND_DATASET_CALL_FAILED, DatasetMetadataError
from .document_metadata import (
    KIND_METADATA_READ_FAILED,
    DocumentMetadataError,
    read_titles,
)
from .file_sharing import FileSharingError, share_documents
from .graph import build_research_graph
from .limits import ResearchLimits, TimeStop, read_context_window
from .nodes import (
    ReportBudgetExhausted,
    ReportReviewOutcome,
    ReportRevisionFailure,
    ResearchBudgetExhausted,
    ResearchReviewOutcome,
    ResearchStopped,
    glossary_tool_messages,
    latest_draft,
)
from .prompts import render_data_sources_instructions
from .references import (
    ReferencesSection,
    ReferencesTableContent,
    build_references_section,
    dataset_rows,
    document_rows,
    glossary_rows,
)
from .report_length import LENGTH_EXEMPTIONS
from .snapshot import RESUME_POINT_NODES, CapturedProgress, ResumableSnapshot, ResumePoint
from .state import build_initial_state, build_resumed_state
from .tools import (
    FINISH_TOOL_NAME,
    UPDATE_STATUS_TOOL_NAME,
    build_finish_iteration_tool,
    build_update_status_tool,
)

if TYPE_CHECKING:
    # opik is an optional extra; only needed for the type annotation here.
    from opik.integrations.langchain import OpikTracer

logger = logging.getLogger(__name__)

_FINISH_TOOL = FINISH_TOOL_NAME

# The activity stage the runner opens before the graph runs. Every later title comes from
# research-agent's `update_status` calls or from a node announcing itself on entry.
_INITIAL_ACTIVITY = "Starting research"

# `tasks` is there only to learn which root node is running when the graph fails (see
# `_handle_part`).
_STREAM_MODES = ["updates", "values", "tasks"]

_RESEARCH_AGENT_NODE = RESUME_POINT_NODES[ResumePoint.RESEARCH]
_RESUME_POINT_OF_NODE = {node: point for point, node in RESUME_POINT_NODES.items()}

# The activity stage of the citation step, opened only once that step has work: the file-sharing
# call copies a document per cited id, and the catalogue read carries a channel's whole dataset
# list, which together take long enough that the turn would otherwise look finished while they
# run.
CITATIONS_ACTIVITY = "Preparing the report's citations"

# The citation step's failure kinds, as its warnings report them. Two more are decided by the
# file-sharing call itself and named in `file_sharing.py`.
_KIND_TOOL_NOT_ADVERTISED = "tool_not_advertised"
_KIND_CALL_FAILED = "call_failed"
_KIND_IDS_UNRESOLVED = "ids_unresolved"
_KIND_LINK_PASS_FAILED = "link_pass_failed"
_KIND_CONVERSION_FAILED = "conversion_failed"
_KIND_REFERENCES_BUILD_FAILED = "references_build_failed"
_KIND_GLOSSARY_TABLE_FAILED = "glossary_table_failed"
_KIND_EMISSION_FAILED = "emission_failed"
# A failure of the citation step outside its own passes, which delivers the draft as settled.
_KIND_CITATION_STEP_FAILED = "citation_step_failed"
# The dataset tool gets a kind of its own rather than sharing the one above, so a warning says
# which resolution was misconfigured; the rest of its kinds are named in `dataset_metadata.py`.
_KIND_DATASET_TOOL_NOT_ADVERTISED = "dataset_tool_not_advertised"
# Kinds the title read decides are named in `document_metadata.py`, beside the read itself.

# Joins the statuses of one assistant message into a single title. The model is told to send
# one status per turn; this keeps the extras visible without opening a stage that would close
# an instant later and so read as a finished step.
_STATUS_JOIN = "; "


class _ReportDelivery(BaseModel):
    """The report as it will be delivered, and what the citation step counted on the way.

    Filled in as the step gets through its passes, so a failure keeps the text the last
    finished pass produced and every count already learned.
    """

    text: str
    # Every annotation the delivery carries: the inline citations' first, then the References
    # rows'. `citations_annotated` counts the first part alone, which is what the (8c) event
    # reports.
    annotations: list[Annotation] = Field(default_factory=list)
    citations_annotated: int = 0
    documents_requested: int = 0
    documents_resolved: int = 0
    documents_titled: int = 0
    datasets_requested: int = 0
    datasets_resolved: int = 0
    data_queries_requested: int = 0
    data_queries_resolved: int = 0
    markers_left: int = 0
    hyperlinks_removed: int = 0


def _with_references_section(
    text: str,
    *,
    heading: str,
    empty_text: str,
    tables: Sequence[ServerReferencesTable],
    document_ids: Sequence[int],
    document_metadata: Mapping[int, Mapping[str, Any]],
    document_urls: Mapping[int, str],
    dataset_entries: Sequence[DatasetTableEntry],
    dataset_sources: Mapping[str, DatasetSource],
    glossary_table: ReferencesTableContent | None,
    first_index: int,
    pill_title_max_chars: int | None,
) -> ReferencesSection:
    """The converted text with the built References section appended to it, and the annotations
    of the section's openable rows.

    The rows are the sources the delivered report cites, in the order it first cites them, each
    carrying what its server reported about it — so a source whose metadata did not resolve is
    listed from its identifier rather than left out. A row whose source the reader can open is a
    pill, numbered from `first_index` so it follows the inline citations' annotations.

    `tables` come in the order the property fixes, datasets then documents, and the glossary
    table, when the report cites a glossary term, follows them.

    Nothing is taken out of the text: a draft that wrote a references section of its own keeps it,
    having already been reported for the extra heading while the loop had a version left.
    """
    rows_by_kind = {
        "document": document_rows(
            document_ids,
            metadata=document_metadata,
            document_urls=document_urls,
        ),
        "dataset": dataset_rows(dataset_entries, sources=dataset_sources),
    }
    contents = [
        ReferencesTableContent(
            title=entry.table.title,
            columns=entry.table.columns,
            rows=rows_by_kind[entry.source_kind],
        )
        for entry in tables
    ]
    if glossary_table is not None:
        contents.append(glossary_table)
    built = build_references_section(
        heading=heading,
        empty_text=empty_text,
        tables=contents,
        first_index=first_index,
        pill_title_max_chars=pill_title_max_chars,
    )
    return ReferencesSection(text=f"{text}\n\n{built.text}", annotations=built.annotations)


def _warn_data_query_outcomes(*, query_ids: Sequence[str], data_queries: DataQueryStore) -> None:
    """The data-query outcomes of the turn worth a WARNING, each with a message of its own.

    Only on a turn whose report cites a query id, and never naming one. "Nothing captured" has
    three causes the message cannot tell apart: a `client_meta_key` that matches nothing the
    server sends, a dataset server whose channel does not enable the payload, and a research turn
    that ran no data query while the report still cites query ids. The first two cost every
    data-query pill; the third is a writer that invented ids past the review's check. "Ids not
    captured" is suppressed then, since every cited id is uncaptured and one cause yields one
    warning. A cited query that was captured never warns, with a link or without one: the gap
    between the requested and resolved query counts is the whole record of it.
    """
    if not query_ids:
        return
    if not data_queries.records:
        logger.warning(
            "Report cites data queries, but the turn captured no data-query records: cited_ids=%d",
            len(query_ids),
        )
    else:
        unmatched = sum(1 for query_id in query_ids if query_id not in data_queries.records)
        if unmatched:
            logger.warning(
                "Report cites data query ids that match no captured query: unmatched_ids=%d",
                unmatched,
            )
    if data_queries.unreadable_payloads:
        logger.warning(
            "Tool results carried an unreadable data-query payload in _meta: tool_results=%d",
            data_queries.unreadable_payloads,
        )


def _read_structured(
    message: ToolMessage, *, read: Callable[[Any], list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """The records of one glossary tool result, read off its structured result.

    Empty for a result without a structured result or without the shape the fetch accepts: the
    table then falls back to the next source, or to the term alone.
    """
    artifact = message.artifact
    if not isinstance(artifact, dict) or "structured_content" not in artifact:
        return []
    try:
        return read(artifact["structured_content"])
    except InvalidResultError:
        return []


def _warn_delivery_failure(*, step: str, error: Exception) -> None:
    """One WARNING for a delivery step that failed after the report was written; no ERROR,
    because the turn still completes."""
    logger.warning(
        "Report delivery step failed after the report was written: step=%s error=%s",
        step,
        type(error).__name__,
    )


def _without_unanswered_tool_calls(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """`messages` without the last model message that requested tool calls if any of them has no
    result yet, and without whatever followed that message."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    for position in range(len(messages) - 1, -1, -1):
        message = messages[position]
        if isinstance(message, AIMessage) and message.tool_calls:
            if all(call["id"] in answered for call in message.tool_calls):
                break
            return list(messages[:position])
    return list(messages)


def _count_markers(text: str, *, glossary: bool) -> int:
    """How many citation markers the text still carries, for the step's own log event.

    `glossary` also counts the `[glossary <term>]` form, which only a glossary channel cites with.

    Guarded, because the only path that reaches it is one where the marker parsing already
    failed once, and a count in a log record is not worth failing a delivered report over.
    """
    try:
        return len(find_citation_markers(text, glossary=glossary))
    except Exception:
        return 0


class ResearchRunner:
    """Runs the research graph for one turn and emits it to DIAL."""

    def __init__(self, choice: Choice, *, content_already_streamed: bool = False) -> None:
        self._choice = choice
        self._pending_tool_calls: dict[str, PendingToolCall] = {}
        self._messages: list[BaseMessage] = []
        self._seen_ids: set[str] = set()
        self._report: str | None = None
        # The one open activity stage. A DIAL stage name can only be appended to, so changing
        # what it says means replacing the stage; `None` means none is open right now.
        self._activity_stage: Stage | None = None
        # Only separate the report from preparation text that actually reached the choice. With
        # the silent hand-off there usually is none, and then the report starts the message.
        self._content_already_streamed = content_already_streamed
        # What `captured_progress` builds a failed run's snapshot from. The root state is the
        # latest root `values` part, `None` until the graph streams one; the agent messages are
        # research-agent's own latest `values` part within its current iteration.
        self._root_state: dict[str, Any] | None = None
        self._agent_messages: list[BaseMessage] | None = None
        self._running_node = _RESEARCH_AGENT_NODE
        self._data_queries: DataQueryStore | None = None

    async def run(
        self,
        prep_state: CrossTurnPrepState,
        properties: ApplicationProperties,
        data_sources: DataSources,
        dial: AsyncDial,
        opik_tracer: OpikTracer | None = None,
        bearer_token: str | None = None,
        resumed: ResumableSnapshot | None = None,
    ) -> None:
        """Run the research graph and deliver its report.

        `data_sources` is the turn's data-sources fetch, made before preparation: its string
        reaches every node, and its catalogue is the one the citations resolve against.

        `dial` is the turn's DIAL Core client, which the research model's context window is read
        from while the MCP tools load. The research clock starts when the graph starts, so a
        resumed run starts its own.

        With `resumed`, the run continues a failed one instead of starting from `prep_state`. Its
        images are already downloaded; before the graph starts, its data-query records are
        restored, and the graph enters at the snapshot's resume point with every channel filled
        from it. Its messages count as already seen, so a tool call the failed run made never
        gets a stage again.
        """
        loaded, context_window = await asyncio.gather(
            load_mcp_tools(mcp_servers=properties.mcp_servers, bearer_token=bearer_token),
            # Every research call uses this deployment, so its window bounds each of them.
            read_context_window(dial=dial, deployment=LLMModelConfig().deployment.deployment_id),
        )
        limits = ResearchLimits(
            max_minutes=properties.max_research_minutes,
            context_fraction=properties.max_research_context_fraction,
            context_window=context_window,
        )
        self._data_queries = loaded.data_queries
        if resumed is not None:
            # Restored before the graph runs, so the capture adds and replaces records by id
            # as for any repeated query.
            loaded.data_queries.records.update(resumed.data_queries)
            self._seen_ids.update(message.id for message in resumed.messages if message.id)
        entry = resumed.resume_at if resumed is not None else ResumePoint.RESEARCH
        # One set of lookups per request, shared by the report review's identifier checks and the
        # citation step, so neither asks a server again about what the other already learned.
        lookups = CitationLookups(
            dataset_tool=loaded.list_datasets_tool,
            client=loaded.client,
            document_source=properties.document_metadata,
            data_queries=loaded.data_queries,
            catalogue=data_sources.catalogue,
        )
        structure_tool = properties.dataset_structure_tool
        glossary = properties.glossary
        glossary_tools = glossary.tools if glossary is not None else None
        data_sources_instructions = render_data_sources_instructions(
            data_sources=data_sources,
            bound_tools={tool.name for tool in loaded.agent_tools},
            list_datasets_tool=properties.list_datasets_tool,
            dataset_structure_tool=structure_tool.tool_name if structure_tool else None,
            glossary=glossary_tools,
        )
        # Both are research-specific and app-owned: the sentinel ends an iteration, the status
        # tool tells the user what the agent is doing. Neither reaches an MCP server.
        tools = [
            *loaded.agent_tools,
            build_finish_iteration_tool(),
            build_update_status_tool(),
        ]
        graph = build_research_graph(
            tools=tools,
            today_date=datetime.now().date().isoformat(),
            max_research_iterations=properties.max_research_iterations,
            client_name=properties.prompts.client_name,
            report_structure=properties.default_report_structure,
            max_report_words=properties.max_report_words,
            max_report_versions=properties.max_report_versions,
            references_section_name=properties.references_section_name,
            citation_lookups=lookups,
            data_sources=data_sources.text,
            data_sources_instructions=data_sources_instructions,
            glossary=glossary_tools,
            glossary_fetch_listed_terms=bool(data_sources.glossary_listed),
            client_rules=properties.prompts.client_rules,
            source_kinds=properties.source_kinds,
            emit_research_review_result_stage=self._emit_research_review_result_stage,
            emit_research_budget_exhausted=self._emit_research_budget_exhausted_stage,
            emit_report_review_result_stage=self._emit_report_review_result_stage,
            emit_report_revision_failed=self._emit_report_revision_failed_stage,
            emit_report_budget_exhausted=self._emit_report_budget_exhausted_stage,
            emit_activity=self._set_activity,
            limits=limits,
            emit_research_stopped=self._emit_research_stopped_stage,
            entry=entry,
        )
        # LangGraph applies this to each graph run separately, so the same value bounds the
        # research graph and every research-agent-subgraph run (see the property's description).
        config: dict[str, Any] = {"recursion_limit": properties.max_research_graph_steps}
        if opik_tracer is not None:
            config["callbacks"] = [opik_tracer]

        # Opened before the graph so the first model call is not silent. From here on some
        # activity stage is always open until the report is delivered, and every exit from here
        # — the graph raising, the delivery raising, the delivery finishing — closes the open
        # one: an unclosed stage reaches the client with no status and spins there for good.
        self._set_activity(_INITIAL_ACTIVITY)
        state = (
            build_resumed_state(resumed) if resumed is not None else build_initial_state(prep_state)
        )
        limits.start()
        try:
            await self._stream_graph(graph, state, config=config, entry=entry)
        except BaseException:
            self._close_activity(Status.FAILED)
            raise

        # The graph's last activity stage stays open into the citation step, which replaces it
        # when it has work to announce and closes it before the report reaches the content.
        await self._deliver_report(
            file_sharing_tool=loaded.file_sharing_tool,
            configured_tool_name=properties.file_sharing_tool,
            lookups=lookups,
            configured_dataset_tool_name=properties.list_datasets_tool,
            pill_title_max_chars=properties.max_pill_title_chars,
            filter_line_max_chars=properties.data_query_card_filter_max_line_chars,
            references_heading=properties.references_section_name,
            references_empty_text=properties.references_section_empty_text,
            references_tables=properties.references_tables,
            glossary=glossary,
            data_sources=data_sources,
            research_stopped_note=properties.research_stopped_note,
        )

    async def _stream_graph(
        self, graph: Any, state: Mapping[str, Any], *, config: dict[str, Any], entry: ResumePoint
    ) -> None:
        """Run the compiled graph from `state`, routing every stream part; it enters at `entry`."""
        self._running_node = RESUME_POINT_NODES[entry]
        async for part in graph.astream(
            state, stream_mode=_STREAM_MODES, subgraphs=True, version="v2", config=config
        ):
            self._handle_part(part)

    def captured_progress(self) -> CapturedProgress | None:
        """What a run that raised had done, for its snapshot; `None` when the graph streamed no
        state, because the run failed before its graph started.

        The resume point is the root node that was running. The channels are the latest root
        state, which is the state that node received. The transcript is research-agent's own
        latest message list when research-agent was running and has sent one in this iteration,
        so the progress inside an iteration is kept; otherwise the root transcript. A trailing
        model message whose tool calls have no results yet is left out, so the resumed run makes
        that call again.
        """
        if self._root_state is None:
            return None
        resume_at = _RESUME_POINT_OF_NODE.get(self._running_node)
        if resume_at is None:
            raise ValueError(f"No resume point for the research graph node {self._running_node!r}")
        agent_messages = self._agent_messages if resume_at is ResumePoint.RESEARCH else None
        messages = (
            agent_messages
            if agent_messages is not None
            else self._root_state["research_agent_messages"]
        )
        return CapturedProgress(
            resume_at=resume_at,
            messages=_without_unanswered_tool_calls(messages),
            channels=dict(self._root_state),
            data_queries=self._data_query_records(),
        )

    def completed_progress(self) -> CapturedProgress:
        """What a run that delivered its report did, for its research record: the graph's last
        state, with no resume point."""
        if self._root_state is None:
            raise ValueError("The research graph streamed no state")
        return CapturedProgress(
            resume_at=None,
            messages=list(self._root_state["research_agent_messages"]),
            channels=dict(self._root_state),
            data_queries=self._data_query_records(),
        )

    @property
    def _research_stopped(self) -> bool:
        """Whether the graph's last state records that research stopped at a limit."""
        return (
            self._root_state is not None and self._root_state.get("research_stopped_by") is not None
        )

    def _data_query_records(self) -> dict[str, DataQueryRecord]:
        return dict(self._data_queries.records) if self._data_queries is not None else {}

    async def _deliver_report(
        self,
        *,
        file_sharing_tool: BaseTool | None,
        configured_tool_name: str | None,
        lookups: CitationLookups,
        configured_dataset_tool_name: str | None,
        pill_title_max_chars: int | None,
        filter_line_max_chars: int,
        references_heading: str,
        references_empty_text: str,
        references_tables: Sequence[ServerReferencesTable],
        glossary: ServerGlossary | None,
        data_sources: DataSources,
        research_stopped_note: str,
    ) -> None:
        """Post-process the settled report, append it to the choice, and emit its annotations.

        Drafts stay out of the transcript, so a rejected one is never re-sent to a model; each
        draft is persisted in the research record's `reports`, as the writer wrote it. What is
        appended is the draft the loop settled on, after the citation step, and that delivered
        text goes to the assistant content alone: no message of it is persisted. The
        annotations follow the content: the client reads them off a finished message, and a
        marker tag no annotation claims is shown to the reader as text.

        Once the draft is settled nothing here fails the turn, because a report costs a whole
        research run: every step absorbs its own failure, keeps what it already did and logs one
        WARNING. Only a cancellation propagates.

        After research stopped at a limit, `research_stopped_note` goes before the text the
        citation step produced, as a paragraph of its own. It is outside every draft, so neither
        the citation step nor a review touches it, and the annotations claim marker tags, not text
        offsets, so text before the report moves none of them.
        """
        if not self._report:
            self._close_activity(Status.COMPLETED)
            return

        started_at = time.monotonic()
        try:
            delivery = await self._run_citation_step(
                self._report,
                file_sharing_tool=file_sharing_tool,
                configured_tool_name=configured_tool_name,
                lookups=lookups,
                configured_dataset_tool_name=configured_dataset_tool_name,
                pill_title_max_chars=pill_title_max_chars,
                filter_line_max_chars=filter_line_max_chars,
                references_heading=references_heading,
                references_empty_text=references_empty_text,
                references_tables=references_tables,
                glossary=glossary,
                data_sources=data_sources,
            )
        except Exception as error:
            # The step catches the failures of its own passes, so this is a failure outside
            # them; the draft goes out as the review settled it.
            self._warn_citation_failure(kind=_KIND_CITATION_STEP_FAILED, error=error)
            delivery = _ReportDelivery(
                text=self._report,
                markers_left=_count_markers(self._report, glossary=glossary is not None),
            )
        except BaseException:
            # A cancelled turn. The stage closes as failed, as the graph's does.
            self._close_activity(Status.FAILED)
            raise
        # Closed before the content, so the report never arrives under an open stage.
        self._close_activity(Status.COMPLETED)

        text = delivery.text
        if self._research_stopped:
            text = f"{research_stopped_note}\n\n{text}"
        try:
            self._choice.append_content(f"\n\n{text}" if self._content_already_streamed else text)
        except Exception as error:
            # Only a closed choice or a bug makes this raise. The state saved next still closes
            # the conversation, which the research run has finished.
            _warn_delivery_failure(step="append_report", error=error)
        self._send_annotations(delivery.annotations)
        try:
            log_citations_resolved(
                logger,
                documents_requested=delivery.documents_requested,
                documents_resolved=delivery.documents_resolved,
                documents_titled=delivery.documents_titled,
                datasets_requested=delivery.datasets_requested,
                datasets_resolved=delivery.datasets_resolved,
                data_queries_requested=delivery.data_queries_requested,
                data_queries_resolved=delivery.data_queries_resolved,
                annotations=delivery.citations_annotated,
                markers_left=delivery.markers_left,
                hyperlinks_removed=delivery.hyperlinks_removed,
                duration_seconds=time.monotonic() - started_at,
            )
        except Exception as error:
            _warn_delivery_failure(step="citation_log_record", error=error)

    async def _run_citation_step(
        self,
        draft: str,
        *,
        file_sharing_tool: BaseTool | None,
        configured_tool_name: str | None,
        lookups: CitationLookups,
        configured_dataset_tool_name: str | None,
        pill_title_max_chars: int | None,
        filter_line_max_chars: int,
        references_heading: str,
        references_empty_text: str,
        references_tables: Sequence[ServerReferencesTable],
        glossary: ServerGlossary | None,
        data_sources: DataSources,
    ) -> _ReportDelivery:
        """The three deterministic alterations of the settled draft, in their fixed order.

        Link removal first, then the citation conversion over the text that pass produced, then
        the References section built from the metadata the conversion resolved. The three fail
        independently, and each failure keeps what the passes before it finished: a failed link
        pass delivers the draft exactly as the review settled it, a failed conversion delivers the
        link-free text with every citation marker in place, and a failed section build delivers
        the converted text with every pill it earned, and no section and no row pill.
        """
        try:
            removal = remove_hyperlinks(draft)
        except Exception as error:
            self._warn_citation_failure(kind=_KIND_LINK_PASS_FAILED, error=error)
            return _ReportDelivery(
                text=draft, markers_left=_count_markers(draft, glossary=glossary is not None)
            )

        delivery = _ReportDelivery(text=removal.text, hyperlinks_removed=removal.removed)
        metadata_source = lookups.document_source
        data_queries = lookups.data_queries
        try:
            document_ids = cited_document_ids(removal.text)
            # The dataset counts describe the `[dataset <urn>]` markers alone; the datasets the
            # catalogue is read for and the References table lists also include those reached
            # through a cited query with an explorer link.
            dataset_ids = cited_dataset_ids(removal.text)
            dataset_entries = cited_dataset_entries(removal.text, data_queries=data_queries.records)
            catalogue_urns = [entry.urn for entry in dataset_entries if entry.urn is not None]
            query_ids = cited_data_query_ids(removal.text)
            delivery.documents_requested = len(document_ids)
            delivery.datasets_requested = len(dataset_ids)
            delivery.data_queries_requested = len(query_ids)
            delivery.data_queries_resolved = sum(
                1
                for query_id in query_ids
                if (record := data_queries.records.get(query_id)) is not None
                and record.has_explorer_link
            )
            _warn_data_query_outcomes(query_ids=query_ids, data_queries=data_queries)
            # A resolution to make, or edits already applied: either is work worth announcing. A
            # draft that cites nothing and carried no link leaves the step with nothing to say,
            # and a stage there would open and close in the same instant.
            has_resolution = (file_sharing_tool is not None and document_ids) or (
                lookups.has_dataset_catalogue and catalogue_urns
            )
            if removal.removed or has_resolution:
                self._set_activity(CITATIONS_ACTIVITY)
            # The three resolutions are independent, so the step costs one round trip rather
            # than three. Each swallows its own failure into an empty mapping, which is why
            # `gather` needs no `return_exceptions`. The metadata read asks about every cited
            # document, which is what frees it from the file-sharing call's answer.
            document_urls, document_metadata, dataset_sources = await asyncio.gather(
                self._share_cited_documents(
                    tool=file_sharing_tool,
                    configured_tool_name=configured_tool_name,
                    document_ids=document_ids,
                ),
                self._read_document_metadata(lookups=lookups, document_ids=document_ids),
                self._read_dataset_sources(
                    lookups=lookups,
                    configured_tool_name=configured_dataset_tool_name,
                    dataset_ids=catalogue_urns,
                ),
            )
            delivery.documents_resolved = len(document_urls)
            # What the (8c) event calls a resolved dataset is one the catalogue reported a page
            # URL for, which is what makes its citations convertible. The read keeps the others
            # too, for their References rows, so the count is taken here rather than from its
            # size, and over the dataset markers' URNs alone.
            delivery.datasets_resolved = sum(
                1
                for dataset_id in dataset_ids
                if (source := dataset_sources.get(dataset_id)) is not None
                and source.url is not None
            )
            # A title for a document that resolved no URL labels nothing: that document's
            # citations keep their marker text, so there is no pill for the title to reach.
            # Filtering here is what keeps the titled count bounded by the resolved one. The
            # References row is not filtered with it — a source the report cites is listed
            # whether or not the reader can open it.
            titles = (
                read_titles(document_metadata, title_key=metadata_source.title_key)
                if metadata_source is not None
                else {}
            )
            titles_of_resolved = {
                document_id: title
                for document_id, title in titles.items()
                if document_id in document_urls
            }
            delivery.documents_titled = len(titles_of_resolved)
            converted = convert_citations(
                removal.text,
                document_urls=document_urls,
                document_titles=titles_of_resolved,
                dataset_sources=dataset_sources,
                data_queries=data_queries.records,
                pill_title_max_chars=pill_title_max_chars,
                filter_line_max_chars=filter_line_max_chars,
                glossary=glossary is not None,
            )
            glossary_terms = cited_glossary_terms(removal.text) if glossary is not None else []
        except Exception as error:
            self._warn_citation_failure(kind=_KIND_CONVERSION_FAILED, error=error)
            delivery.markers_left = _count_markers(delivery.text, glossary=glossary is not None)
            return delivery

        delivery.text = converted.text
        delivery.annotations = converted.annotations
        delivery.citations_annotated = len(converted.annotations)
        delivery.markers_left = converted.markers_left

        glossary_table = self._glossary_table(
            terms=glossary_terms, glossary=glossary, data_sources=data_sources
        )
        try:
            section = _with_references_section(
                delivery.text,
                heading=references_heading,
                empty_text=references_empty_text,
                tables=references_tables,
                document_ids=document_ids,
                document_metadata=document_metadata,
                document_urls=document_urls,
                dataset_entries=dataset_entries,
                dataset_sources=dataset_sources,
                glossary_table=glossary_table,
                first_index=len(delivery.annotations),
                pill_title_max_chars=pill_title_max_chars,
            )
            delivery.text = section.text
            delivery.annotations = [*delivery.annotations, *section.annotations]
        except Exception as error:
            # Last of the three passes, so its failure costs the section and its row pills alone:
            # every pill the conversion earned is already in the text above.
            self._warn_citation_failure(kind=_KIND_REFERENCES_BUILD_FAILED, error=error)
        return delivery

    def _glossary_table(
        self,
        *,
        terms: Sequence[str],
        glossary: ServerGlossary | None,
        data_sources: DataSources,
    ) -> ReferencesTableContent | None:
        """The glossary table's content, or `None` when the report cites no glossary term.

        A cited term's record comes from the app's fetch, then from the research agent's
        term-definitions results, then from its list-terms results. The agent's results are
        selected from the transcript by the configured tool names and read with the fetch's own
        shape rules. A failure here costs this table and nothing else.
        """
        if glossary is None or not terms:
            return None
        tools = glossary.tools
        try:
            fetched = data_sources.glossary.records if data_sources.glossary is not None else None
            definitions: list[dict[str, Any]] = []
            listed: list[dict[str, Any]] = []
            for message in glossary_tool_messages(self._messages, glossary=tools):
                if message.name == tools.definitions_tool:
                    definitions.extend(_read_structured(message, read=read_definitions))
                else:
                    listed.extend(_read_structured(message, read=read_term_list))
            rows = glossary_rows(terms, sources=[fetched or [], definitions, listed])
        except Exception as error:
            self._warn_citation_failure(kind=_KIND_GLOSSARY_TABLE_FAILED, error=error)
            return None
        return ReferencesTableContent(
            title=tools.references_table.title,
            columns=tools.references_table.columns,
            rows=rows,
        )

    async def _share_cited_documents(
        self,
        *,
        tool: BaseTool | None,
        configured_tool_name: str | None,
        document_ids: Sequence[int],
    ) -> dict[int, str]:
        """The URL of every cited document the file-sharing tool managed to share.

        Empty whenever no URL can be obtained — no server names a tool, the named tool is not
        advertised, the call failed, the answer could not be read — and every citation then
        keeps its marker text. Only the first of those is routine rather than a fault: an
        instance naming no tool has inline citations switched off, so it would otherwise warn
        on every report it delivers.
        """
        if configured_tool_name is None:
            logger.debug(
                "Report citations: no MCP server names a file-sharing tool, so every citation"
                " marker is delivered as the report writer wrote it"
            )
            return {}
        if tool is None:
            self._warn_citation_failure(
                kind=_KIND_TOOL_NOT_ADVERTISED, tool_name=configured_tool_name
            )
            return {}
        if not document_ids:
            return {}
        try:
            document_urls = await share_documents(tool=tool, document_ids=document_ids)
        except FileSharingError as failure:
            self._warn_citation_failure(kind=failure.kind, tool_name=configured_tool_name)
            return {}
        except Exception as error:
            self._warn_citation_failure(
                kind=_KIND_CALL_FAILED, tool_name=configured_tool_name, error=error
            )
            return {}
        unresolved = sum(1 for document_id in document_ids if document_id not in document_urls)
        if unresolved:
            # Warned even though the other documents got their pills: the report was written to
            # offer this one's, and the counts alone would read as a report that cited less.
            self._warn_citation_failure(
                kind=_KIND_IDS_UNRESOLVED,
                tool_name=configured_tool_name,
                unresolved=unresolved,
            )
        return document_urls

    async def _read_document_metadata(
        self,
        *,
        lookups: CitationLookups,
        document_ids: Sequence[int],
    ) -> dict[int, dict[str, Any]]:
        """What the resource reports about every cited document, by document id.

        Asked about **every** cited document rather than only the resolved ones, which is what
        lets this read run beside the file-sharing call instead of after it: the cited ids are
        known from the report text alone. The caller then labels from the titles of documents
        that resolved a URL and from no others, since only those citations become pills, and
        builds a References row for every cited document from the same answer.

        Empty whenever nothing can be obtained — no server names a metadata resource, the read
        failed, the answer could not be read — and every citation is then labelled from its
        marker and every row built from its identifier.

        Graded one step below the file-sharing failures throughout, because a title costs a label
        rather than a link: a channel with no document server at all is routine and recorded at
        DEBUG, and a document the answer simply carries no title for is not a failure either —
        the gap between the resolved and titled counts on the step's own event is the record of
        it. A document server must name a metadata resource, so the DEBUG case is a channel that
        serves no documents rather than one that declined to configure them.

        Read through the turn's lookups, so a document the report review already looked up is not
        read again.
        """
        if lookups.document_source is None:
            logger.debug(
                "Report citations: no MCP server serves documents, so every citation is labelled"
                " from the marker the report writer wrote"
            )
            return {}
        if not document_ids:
            return {}
        try:
            return await lookups.document_metadata(document_ids)
        except DocumentMetadataError as failure:
            self._warn_citation_failure(kind=failure.kind)
            return {}
        except Exception as error:
            self._warn_citation_failure(kind=KIND_METADATA_READ_FAILED, error=error)
            return {}

    async def _read_dataset_sources(
        self,
        *,
        lookups: CitationLookups,
        configured_tool_name: str | None,
        dataset_ids: Sequence[str],
    ) -> dict[str, DatasetSource]:
        """What the catalogue reports about every cited dataset a pill can be drawn for.

        Empty whenever nothing can be resolved — no dataset server is configured, the named tool
        is not advertised, the call failed, the answer could not be read — and every dataset
        citation then keeps its marker text. Only the first of those is routine rather than a
        fault: a dataset server must name the tool, so an unnamed one means a channel that serves
        no datasets, and warning on every report it delivers would report its configuration as a
        failure.

        A dataset the catalogue reports with neither an explorer link nor a page URL is no failure
        at all — whether a dataset can be opened is the channel's own data — and the gap between
        the requested and resolved counts on the step's own event is the whole record of it.

        Read through the turn's lookups, so a catalogue the data-sources fetch obtained at the
        start of the turn, or the report review fetched, is not fetched again.
        """
        if configured_tool_name is None:
            logger.debug(
                "Report citations: no MCP server serves datasets, so every dataset citation is"
                " delivered as the marker text the report writer wrote"
            )
            return {}
        if not lookups.has_dataset_catalogue:
            self._warn_citation_failure(
                kind=_KIND_DATASET_TOOL_NOT_ADVERTISED, tool_name=configured_tool_name
            )
            return {}
        if not dataset_ids:
            return {}
        try:
            return await lookups.dataset_sources(dataset_ids)
        except DatasetMetadataError as failure:
            self._warn_citation_failure(kind=failure.kind, tool_name=configured_tool_name)
            return {}
        except Exception as error:
            self._warn_citation_failure(
                kind=KIND_DATASET_CALL_FAILED, tool_name=configured_tool_name, error=error
            )
            return {}

    def _send_annotations(self, annotations: Sequence[Annotation]) -> None:
        """Emit the annotations claiming the marker tags of the text just appended.

        A failure leaves those tags unclaimed, and the client shows an unclaimed tag to the
        reader as text. The array is not re-sent and the appended content is not edited —
        DIAL content is append-only, so neither is possible.
        """
        if not annotations:
            return
        try:
            send_annotations(choice=self._choice, annotations=annotations)
        except Exception as error:
            self._warn_citation_failure(kind=_KIND_EMISSION_FAILED, error=error)

    def _warn_citation_failure(
        self,
        *,
        kind: str,
        tool_name: str | None = None,
        unresolved: int | None = None,
        error: BaseException | None = None,
    ) -> None:
        """One WARNING per citation failure, naming the kind and nothing about what was cited.

        What a record of this step may carry is the failure kind, counts, the configured tool's
        name and the exception's class. A returned URL, any part of one, a file name taken from
        one, a document title, a dataset's name and a cited document's or dataset's id never
        appear at any level: each answer is a tool or resource response body, which the content
        allowlist keeps out of every record.
        """
        fields = [f"kind={kind}"]
        if tool_name is not None:
            fields.append(f"tool={tool_name}")
        if unresolved is not None:
            fields.append(f"ids_unresolved={unresolved}")
        if error is not None:
            fields.append(f"error={type(error).__name__}")
        logger.warning("Report citations failed: %s", " ".join(fields))

    def _set_activity(self, title: str) -> None:
        """Replace the open activity stage with a new one titled `title`.

        Replacement rather than renaming, because the SDK merges stage-name deltas by
        concatenation — a name can only grow. Closing appends no elapsed time: the stage ends
        because a new step started, not because the announced work finished, and a duration
        would claim the opposite.
        """
        self._close_activity(Status.COMPLETED)
        stage = self._choice.create_stage(title)
        stage.open()
        self._activity_stage = stage

    def _close_activity(self, status: Status) -> None:
        """Close the open activity stage if there is one. Doing this twice is harmless.

        Deliberately not a `with` block: `Stage.__exit__` closes unconditionally on the
        exception path, and closing an already-closed stage raises — which would replace the
        exception being handled with a misleading one.
        """
        stage = self._activity_stage
        if stage is None:
            return
        self._activity_stage = None
        stage.close(status)

    def _handle_part(self, part: StreamPart) -> None:
        """Route one stream part by mode.

        `version="v2"` gives every part the same `{type, ns, data}` shape, whatever the
        mode or namespace.

        `updates` drives the live output. Parts arrive per node, including from inside the
        research-agent subgraph — well before the parent re-emits them — which is what keeps the
        stages live. There is no `messages` mode: nothing is streamed token-by-token.

        `values` carries the whole root state after each super-step, so the last one is the
        turn's final state, whose `research_agent_messages` is the transcript. Taking it
        wholesale is what lets an in-place edit reach the persisted record: the image-budget
        middleware substitutes a tool result under its original id, and collecting `updates`
        instead would only ever see the superseded original. For the transcript `ns` must be
        empty — research-agent's own state has no research-review instructions. research-agent's
        own `values` parts (namespace `research-agent:<task id>`, its conversation under the key
        `messages`) are kept apart, for a failed run's snapshot only: the first arrives as soon as
        an iteration starts, holding its input, and each later one follows a model call or a
        tools round.

        `tasks` reports each node starting and finishing; a root-namespace event without `result`
        or `error` is a node starting. The runner keeps the running root node for a failed run's
        resume point, and clears research-agent's messages when an iteration starts, so a failure
        in one iteration never resumes from the previous one's messages.
        """
        if part["type"] == "updates":
            self._handle_updates(part["data"])
        elif part["type"] == "values" and not part["ns"]:
            self._root_state = part["data"]
            self._messages = part["data"]["research_agent_messages"]
            self._report = latest_draft(part["data"])
        elif part["type"] == "values":
            ns = part["ns"]
            if len(ns) == 1 and ns[0].startswith(f"{_RESEARCH_AGENT_NODE}:"):
                self._agent_messages = part["data"]["messages"]
        elif part["type"] == "tasks" and not part["ns"]:
            task = part["data"]
            if "result" not in task and "error" not in task:
                self._running_node = task["name"]
                if task["name"] == _RESEARCH_AGENT_NODE:
                    self._agent_messages = None

    def _handle_updates(self, data: dict[str, Any]) -> None:
        """Turn each new tool call and tool result into its stage, from the key `messages`.

        Only research-agent's own `updates` parts carry that key, one model call's or one tools
        round's new messages each. The research graph's parts carry the whole conversation under
        `research_agent_messages`, which is not read here.
        """
        for node_update in data.values():
            if not node_update:
                continue
            for msg in node_update.get("messages") or []:
                if self._already_seen(msg):
                    continue
                if isinstance(msg, AIMessage):
                    self._handle_ai_message(msg)
                elif isinstance(msg, ToolMessage):
                    self._handle_tool_message(msg)

    def _already_seen(self, msg: BaseMessage) -> bool:
        """Dedupe the live output by message id. The ids of a resumed snapshot's messages are
        added before the graph runs, so no part that ever re-sent them under `messages` could
        turn a tool call of the failed run into a stage again. Persistence does not go through
        here — it reads the final state."""
        key = msg.id or f"{id(msg)}"
        if key in self._seen_ids:
            return True
        self._seen_ids.add(key)
        return False

    def _handle_ai_message(self, msg: AIMessage) -> None:
        if not msg.tool_calls:
            return
        self._handle_status_calls(msg.tool_calls)
        start = datetime.now()
        for tc in msg.tool_calls:
            tc_id = tc["id"]
            # A status call gets no pending entry, so it produces neither a `[TOOL]` result
            # stage nor an INFO tool-call event: it is an announcement, not a research action.
            if not tc_id or tc["name"] == UPDATE_STATUS_TOOL_NAME:
                continue
            args_json = json.dumps(tc["args"], default=str, indent=2)
            self._pending_tool_calls[tc_id] = PendingToolCall(
                start=start, tool_name=tc["name"], args_json=args_json
            )

    def _handle_status_calls(self, tool_calls: list[ToolCall]) -> None:
        """Turn one assistant message's status calls into at most one activity stage.

        Several statuses are joined into one title rather than applied in turn: applying them
        would close each stage an instant after opening it, and a stage that opens and closes
        together renders as a step that finished — the impression this stage exists to avoid.
        A status sent alongside the finish sentinel is dropped, since the iteration is ending
        and there is no new step to announce.
        """
        statuses = [
            str(tc["args"].get("status", ""))
            for tc in tool_calls
            if tc["name"] == UPDATE_STATUS_TOOL_NAME
        ]
        if not statuses:
            return
        self._log_status_misuse(status_count=len(statuses), tool_call_count=len(tool_calls))
        if any(tc["name"] == _FINISH_TOOL for tc in tool_calls):
            return
        title = _STATUS_JOIN.join(text for text in (s.strip() for s in statuses) if text)
        if title:
            self._set_activity(title)

    def _log_status_misuse(self, *, status_count: int, tool_call_count: int) -> None:
        """Report the two ways of misusing the status tool, once per assistant message.

        Once per message rather than once per call, so three bad calls do not read as three
        separate incidents. The status text stays out: it is a tool-call argument value, which
        the logging policy keeps out of every record at every level.
        """
        if status_count > 1:
            logger.warning(
                "Status tool called more than once in one message: statuses=%d tool_calls=%d",
                status_count,
                tool_call_count,
            )
        if status_count == tool_call_count:
            logger.warning(
                "Status tool was a message's only tool call: tool_calls=%d",
                tool_call_count,
            )

    def _handle_tool_message(self, msg: ToolMessage) -> None:
        if msg.name == UPDATE_STATUS_TOOL_NAME:
            # The stage was set when the call appeared. What comes back is the acknowledgement
            # the model reads, including any correction — none of it is the user's to see.
            return
        tool_call = self._pending_tool_calls.pop(msg.tool_call_id, None)
        if tool_call is None:
            # No matching pending call (e.g. a duplicated emission already staged); skip.
            return
        end = datetime.now()
        is_error = msg.status == "error"
        # The finish sentinel is an internal completion signal — not a research action
        # worth a stage or an INFO skeleton event; iteration boundaries are the
        # research-review event's job.
        is_finish = tool_call.tool_name == _FINISH_TOOL
        log_tool_call_completed(
            logger,
            tool_call=tool_call,
            tool_call_id=msg.tool_call_id,
            end=end,
            is_error=is_error,
            level=logging.DEBUG if is_finish else logging.INFO,
        )
        if is_finish:
            return
        title = DialStageToolCallFormatter.format_title(
            tool_call.tool_name, tool_call.start, end, is_error=is_error
        )
        body = DialStageToolCallFormatter.format_body(
            args_json=tool_call.args_json, content=msg.content, is_error=is_error
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_research_review_result_stage(self, outcome: ResearchReviewOutcome) -> None:
        """Render one research review as a DIAL stage.

        Emitted while the activity stage the same node opened is still open: this stage records a
        decision already taken, the activity stage names what is happening now. The assessment and
        the next steps belong here and nowhere else — the logging-policy content allowlist keeps LLM
        response text out of log records, so the logs carry only the step count.
        """
        title = DialStageResearchReviewFormatter.format_title(
            research_iteration=outcome.research_iteration,
            will_continue=outcome.will_continue,
            duration_seconds=outcome.duration_seconds,
        )
        body = DialStageResearchReviewFormatter.format_body(
            research_iteration=outcome.research_iteration,
            max_research_iterations=outcome.max_research_iterations,
            assessment=outcome.assessment,
            next_steps=outcome.next_steps,
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_research_budget_exhausted_stage(self, outcome: ResearchBudgetExhausted) -> None:
        """Announce a coverage review the iteration cap skipped.

        Emitted while the graph still runs, so it sits among the stages of the research it belongs
        to rather than after the report's. Rendered from the router's numbers alone, with no model
        call — which is why it carries no elapsed time.
        """
        title = DialStageResearchReviewFormatter.format_budget_exhausted_title()
        body = DialStageResearchReviewFormatter.format_budget_exhausted_body(
            research_iteration=outcome.research_iteration,
            max_research_iterations=outcome.max_research_iterations,
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_research_stopped_stage(self, outcome: ResearchStopped) -> None:
        """Announce that research stopped at a limit, with the measured value beside the limit.

        Emitted by the node that ends research on the stop, so it appears before the report's
        stages. No model call is made for it, so it carries no elapsed time of its own.
        """
        stop = outcome.stop
        title = DialStageResearchStoppedFormatter.format_title(limit=stop.limit)
        if isinstance(stop, TimeStop):
            body = DialStageResearchStoppedFormatter.format_time_body(
                research_iteration=outcome.research_iteration,
                elapsed_minutes=stop.elapsed_minutes,
                max_minutes=stop.max_minutes,
            )
        else:
            body = DialStageResearchStoppedFormatter.format_context_body(
                research_iteration=outcome.research_iteration,
                next_call_tokens=stop.next_call_tokens,
                token_limit=stop.token_limit,
                context_window=stop.context_window,
            )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_report_review_result_stage(self, outcome: ReportReviewOutcome) -> None:
        """Render one report review as a DIAL stage.

        The node decided what to report; this decides how it looks. The violation text belongs
        here and nowhere else — the logging-policy content allowlist keeps LLM response text out
        of log records, so the logs carry only the count.
        """
        title = DialStageReportReviewFormatter.format_title(
            draft_number=outcome.draft_number,
            revising=outcome.revision_instruction is not None,
            review_failed=outcome.blind_review_error is not None
            or outcome.grounded_review_error is not None,
            duration_seconds=outcome.duration_seconds,
        )
        body = DialStageReportReviewFormatter.format_body(
            draft_number=outcome.draft_number,
            word_count=outcome.word_count,
            max_words=outcome.max_words,
            length_exemptions=LENGTH_EXEMPTIONS,
            violations=outcome.violations,
            blind_review_error=outcome.blind_review_error,
            grounded_review_error=outcome.grounded_review_error,
            reviews=outcome.reviews,
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_report_budget_exhausted_stage(self, outcome: ReportBudgetExhausted) -> None:
        """Announce a delivery whose draft the version budget left unreviewed.

        Distinguishes "review approved the draft" from "the budget ran out, so the previous
        review's findings may remain". The router decided it and measured the draft; this decides
        how it looks. No model call was made, so the stage carries no elapsed time.
        """
        title = DialStageReportReviewFormatter.format_budget_exhausted_title(
            draft_number=outcome.draft_number
        )
        body = DialStageReportReviewFormatter.format_budget_exhausted_body(
            draft_number=outcome.draft_number,
            word_count=outcome.word_count,
            max_words=outcome.max_words,
            length_exemptions=LENGTH_EXEMPTIONS,
            max_versions=outcome.max_versions,
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)

    def _emit_report_revision_failed_stage(self, outcome: ReportRevisionFailure) -> None:
        """Announce a revision the report call could not write, and the draft delivered instead.

        Without it the run ends on a review stage asking for a revision that never arrives. The
        body names draft numbers and the failure kind only: the draft being delivered is the
        answer, and the one that was never written has no text to show.
        """
        title = DialStageReportFormatter.format_revision_failed_title(
            failed_draft_number=outcome.failed_draft_number,
            delivered_draft_number=outcome.delivered_draft_number,
        )
        body = DialStageReportFormatter.format_revision_failed_body(
            failed_draft_number=outcome.failed_draft_number,
            delivered_draft_number=outcome.delivered_draft_number,
            error=outcome.error,
        )
        emit_debug_stage(choice=self._choice, title=title, body=body)
