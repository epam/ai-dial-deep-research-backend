"""ResearchRunner streaming-dispatch unit tests.

Exercise the routing logic without a live graph: only the settled report becomes
content, research-agent tool calls become stages (finish_iteration excluded),
research-review-injected plans are not shown, and a message arriving twice is
processed once.

Persistence is a separate path — research-agent's messages come from the root `values`
parts, not from the updates that drive the live output.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, cast

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.types import ValuesStreamPart
from pytest import MonkeyPatch

from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.history import CrossTurnPrepState, Plan
from dial_deep_research.app.mcp_tools import LoadedMcpTools
from dial_deep_research.app.research import runner as runner_module
from dial_deep_research.app.research.citation_lookups import CitationLookups
from dial_deep_research.app.research.data_queries import DataQueryStore
from dial_deep_research.app.research.nodes import ReportBudgetExhausted
from dial_deep_research.app.research.runner import ResearchRunner
from dial_deep_research.app_properties import ApplicationProperties
from tests.dial_spies import ChoiceSpy
from tests.limits_fakes import dial_reporting, dial_with_window

pytestmark = pytest.mark.usefixtures("debug_stages_shown")


def _make_runner(*, content_already_streamed: bool = False) -> tuple[ResearchRunner, ChoiceSpy]:
    choice = ChoiceSpy()
    runner = ResearchRunner(  # type: ignore[arg-type]
        choice, content_already_streamed=content_already_streamed
    )
    return runner, choice


_EMPTY_SECTION = "## References\n\nThis report cites no source."


async def _deliver(runner: ResearchRunner) -> None:
    """Deliver the settled report the way `run` does, with inline citations switched off.

    No server's table is configured here, so the appended References section is its
    cited-nothing text — this suite is about where the report lands, not what it lists.
    """
    await runner._deliver_report(
        file_sharing_tool=None,
        configured_tool_name=None,
        lookups=CitationLookups(
            dataset_tool=None,
            client=cast(MultiServerMCPClient, None),
            document_source=None,
            data_queries=DataQueryStore(),
        ),
        configured_dataset_tool_name=None,
        pill_title_max_chars=20,
        filter_line_max_chars=80,
        references_heading="References",
        references_empty_text="This report cites no source.",
        references_tables=(),
        glossary=None,
        data_sources=DataSources(text="The topics map."),
        research_stopped_note="Research stopped early.",
    )


async def test_settled_report_is_appended_once_with_no_separator() -> None:
    """Nothing streams: the report reaches the choice in one append, once the loop settles."""
    runner, choice = _make_runner()
    runner._handle_part(_values([HumanMessage(content="q")], reports=["draft one"]))
    runner._handle_part(_values([HumanMessage(content="q")], reports=["draft one", "draft two"]))
    await _deliver(runner)

    # Only the draft the loop settled on, and no leading blank line: preparation streamed nothing.
    assert choice.content == f"draft two\n\n{_EMPTY_SECTION}"


async def test_report_is_separated_when_preparation_streamed_text() -> None:
    runner, choice = _make_runner(content_already_streamed=True)
    runner._handle_part(_values([HumanMessage(content="q")], reports=["the report"]))
    await _deliver(runner)

    assert choice.content == f"\n\nthe report\n\n{_EMPTY_SECTION}"


async def test_delivered_report_stays_out_of_the_persisted_messages() -> None:
    """The delivered report goes to the assistant content alone; research-agent's messages are
    persisted as the graph left them."""
    runner, choice = _make_runner()
    transcript = [HumanMessage(content="q"), AIMessage(content="tool round")]
    runner._handle_part(_values(transcript, reports=["the report"]))
    await _deliver(runner)

    assert runner._messages == transcript
    assert choice.content == f"the report\n\n{_EMPTY_SECTION}"


def test_research_tool_call_emits_stage_finish_iteration_does_not() -> None:
    runner, choice = _make_runner()
    ai = AIMessage(
        content="",
        tool_calls=[
            {"name": "rag_search", "args": {"q": "x"}, "id": "call_1"},
            {"name": "finish_iteration", "args": {}, "id": "call_2"},
        ],
    )
    runner._handle_updates({"model": {"messages": [ai]}})
    runner._handle_updates(
        {"tools": {"messages": [ToolMessage(content="hits", tool_call_id="call_1")]}}
    )
    runner._handle_updates(
        {"tools": {"messages": [ToolMessage(content="done", tool_call_id="call_2")]}}
    )
    assert len(choice.stage_titles) == 1
    assert 'rag_search' in choice.stage_titles[0]
    assert all("finish_iteration" not in t for t in choice.stage_titles)


def test_injected_plan_is_not_shown() -> None:
    runner, choice = _make_runner()
    runner._handle_updates(
        {"research-review": {"research_agent_messages": [HumanMessage(content="next plan")]}}
    )
    assert choice.content == ""


def test_duplicate_messages_processed_once() -> None:
    runner, choice = _make_runner()
    tool_msg = ToolMessage(content="hits", tool_call_id="call_1", id="tm1")
    ai = AIMessage(
        content="", tool_calls=[{"name": "rag_search", "args": {}, "id": "call_1"}], id="am1"
    )
    runner._handle_updates({"model": {"messages": [ai]}})
    runner._handle_updates({"tools": {"messages": [tool_msg]}})
    # The same messages arrive again, and in the parent's aggregate.
    runner._handle_updates({"model": {"messages": [ai]}})
    runner._handle_updates({"tools": {"messages": [tool_msg]}})
    runner._handle_updates({"research-agent": {"research_agent_messages": [ai, tool_msg]}})
    assert len(choice.stage_titles) == 1


def test_substituted_result_adds_no_stage() -> None:
    """The drop is a model-context concern; the stage keeps what the tool returned."""
    runner, choice = _make_runner()
    ai = AIMessage(
        content="", tool_calls=[{"name": "get_page", "args": {}, "id": "call_1"}], id="am1"
    )
    original = ToolMessage(content="page text", tool_call_id="call_1", id="tm1")
    substituted = ToolMessage(content="dropped", tool_call_id="call_1", id="tm1", status="error")
    runner._handle_updates({"model": {"messages": [ai]}})
    runner._handle_updates({"tools": {"messages": [original]}})
    runner._handle_updates({"ImageBudget.before_model": {"messages": [substituted]}})
    assert len(choice.stages) == 1
    assert "page text" in choice.stages[0].body
    assert "dropped" not in choice.stages[0].body


def _values(
    messages: list[Any],
    ns: tuple[str, ...] = (),
    reports: list[str] | None = None,
) -> ValuesStreamPart[Any]:
    """A `stream_mode="values"` part as the graph emits it under `version="v2"`.

    The root state holds research-agent's messages and the drafts; research-agent's own state
    holds its conversation under `messages`.
    """
    data: dict[str, Any] = (
        {"research_agent_messages": messages, "reports": reports or []}
        if not ns
        else {"messages": messages}
    )
    return ValuesStreamPart(type="values", ns=ns, data=data, interrupts=())


def test_persisted_slice_comes_from_the_last_root_values() -> None:
    """Each root `values` part replaces the slice, so the final state is what persists."""
    runner, _ = _make_runner()
    first = [HumanMessage(content="q"), AIMessage(content="a")]
    final = [*first, HumanMessage(content="plan 2"), AIMessage(content="b")]
    runner._handle_part(_values(first))
    runner._handle_part(_values(final))
    assert runner._messages == final


def test_subgraph_values_do_not_overwrite_the_persisted_slice() -> None:
    """A subgraph's state has no research-review instructions — only the root's counts."""
    runner, _ = _make_runner()
    root = [HumanMessage(content="q"), AIMessage(content="a")]
    runner._handle_part(_values(root))
    runner._handle_part(_values([HumanMessage(content="q")], ns=("research-agent:abc",)))
    assert runner._messages == root


def _properties(**overrides: Any) -> ApplicationProperties:
    return ApplicationProperties.model_validate(
        {
            "prompts": {
                "client_name": "Test Corp",
                "agent_name": "Test Deep Research",
            },
            "mcp_servers": [
                {
                    "server_name": "rag",
                    "server_type": "generic_rag",
                    "description": "## report\n\nA report.",
                    "deployment_id": "generic-rag-mcp",
                    "file_sharing_tool": "get_citation_url",
                    "document_metadata_resource": "documents://metadata/{document_ids}",
                    "document_title_key": "publication_title",
                    "references_table": {
                        "title": "Documents",
                        "columns": [{"heading": "Title", "key": "publication_title"}],
                    },
                }
            ],
            **overrides,
        }
    )


def _approved_prep_state() -> CrossTurnPrepState:
    return CrossTurnPrepState(
        current_query="q", plan=Plan(steps=["step"]), plan_approved=True, research_started=True
    )


class _GraphStub:
    """Stands in for the compiled graph, recording the config it was invoked with."""

    def __init__(self, captured: dict[str, Any]) -> None:
        self._captured = captured

    async def astream(self, _state: Any, **kwargs: Any) -> AsyncIterator[Any]:
        self._captured["config"] = kwargs["config"]
        for _ in ():  # empty stream: the dispatch paths are covered above
            yield


def _stub_graph_build(monkeypatch: MonkeyPatch, captured: dict[str, Any]) -> None:
    async def _no_tools(**_kwargs: Any) -> LoadedMcpTools:
        return LoadedMcpTools(
            agent_tools=[],
            file_sharing_tool=None,
            list_datasets_tool=None,
            client=None,
            data_queries=DataQueryStore(),
        )

    def _build_graph(**kwargs: Any) -> _GraphStub:
        captured["graph_arguments"] = kwargs
        return _GraphStub(captured)

    monkeypatch.setattr(runner_module, "load_mcp_tools", _no_tools)
    monkeypatch.setattr(runner_module, "build_research_graph", _build_graph)


async def test_step_budget_comes_from_the_channel_properties(monkeypatch: MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _stub_graph_build(monkeypatch, captured)
    runner, _ = _make_runner()

    await runner.run(
        _approved_prep_state(),
        properties=_properties(max_research_graph_steps=42),
        data_sources=DataSources(text="The topics map."),
        dial=dial_with_window(),
    )

    assert captured["config"]["recursion_limit"] == 42


async def test_step_budget_defaults_to_500(monkeypatch: MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _stub_graph_build(monkeypatch, captured)
    runner, _ = _make_runner()

    await runner.run(
        _approved_prep_state(),
        properties=_properties(),
        data_sources=DataSources(text="The topics map."),
        dial=dial_with_window(),
    )

    assert captured["config"]["recursion_limit"] == 500


async def test_the_channels_rules_and_kinds_of_source_reach_the_graph(
    monkeypatch: MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    _stub_graph_build(monkeypatch, captured)
    runner, _ = _make_runner()
    properties = _properties(
        prompts={
            "client_name": "Test Corp",
            "agent_name": "Test Deep Research",
            "client_rules": [
                {"name": "Dataset methodology", "research_agent": "Read the methodology pages."}
            ],
        }
    )

    await runner.run(
        _approved_prep_state(),
        properties=properties,
        data_sources=DataSources(text="The topics map."),
        dial=dial_with_window(),
    )

    arguments = captured["graph_arguments"]
    assert arguments["client_rules"] == properties.prompts.client_rules
    assert len(arguments["client_rules"]) == 1
    assert arguments["source_kinds"] == frozenset({"document"})


def test_the_runner_renders_an_exhausted_report_budget() -> None:
    """The router decides and measures; this renders. Whether it fires is tested with the router."""
    runner, choice = _make_runner()

    runner._emit_report_budget_exhausted_stage(
        ReportBudgetExhausted(
            draft_number=3,
            word_count=2,
            max_words=2750,
            max_versions=3,
            length_exemptions="the inline citations and the References section",
        )
    )

    [title] = choice.stage_titles
    assert "draft 3" in title
    assert "delivered without review" in title
    assert "budget (3)" in choice.stages[0].body
    assert "2 words" in choice.stages[0].body


def test_substituted_message_reaches_the_persisted_slice() -> None:
    """An in-place edit is invisible in `updates` but present in the final state.

    The image-budget middleware replaces a tool result under its original id; the
    original arrives first from the subgraph, so replaying updates would keep it.
    """
    runner, _ = _make_runner()
    original = ToolMessage(content=[{"type": "image"}], tool_call_id="call_1", id="tm1")
    substituted = ToolMessage(content="dropped", tool_call_id="call_1", id="tm1", status="error")
    runner._handle_updates({"tools": {"messages": [original]}})
    runner._handle_updates({"ImageBudget.before_model": {"messages": [substituted]}})
    runner._handle_part(_values([substituted]))
    assert runner._messages == [substituted]


async def test_the_research_limits_come_from_the_channel_and_the_models_window(
    monkeypatch: MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    _stub_graph_build(monkeypatch, captured)
    runner, _ = _make_runner()

    await runner.run(
        _approved_prep_state(),
        properties=_properties(max_research_minutes=30, max_research_context_fraction=0.5),
        data_sources=DataSources(text="The topics map."),
        dial=dial_with_window(1_000_000),
    )

    limits = captured["graph_arguments"]["limits"]
    assert limits.context_window == 1_000_000
    assert limits.token_limit == 500_000
    assert limits.check(next_call_tokens=lambda: 499_999) is None
    assert captured["graph_arguments"]["emit_research_stopped"] is not None


async def test_a_failed_window_read_runs_the_graph_with_the_time_check_only(
    monkeypatch: MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    captured: dict[str, Any] = {}
    _stub_graph_build(monkeypatch, captured)
    runner, _ = _make_runner()

    await runner.run(
        _approved_prep_state(),
        properties=_properties(),
        data_sources=DataSources(text="The topics map."),
        dial=dial_reporting(error=ConnectionError("refused")),
    )

    # The graph ran, and its limits have no window but a running clock.
    assert "config" in captured
    limits = captured["graph_arguments"]["limits"]
    assert limits.context_window is None
    assert limits.token_limit is None
    assert limits.check(next_call_tokens=lambda: 10**9) is None
    assert [r.levelname for r in caplog.records if "Context window" in r.getMessage()] == [
        "WARNING"
    ]
