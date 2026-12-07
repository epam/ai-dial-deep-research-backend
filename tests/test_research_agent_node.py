"""The research-agent node runs one iteration of the agent graph over the research state.

`create_agent` fixes the agent's conversation key as `messages`, so the node maps
`research_agent_messages` in and out and counts the iteration once the agent returns.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph

from dial_deep_research.app.history import CrossTurnPrepState, Plan
from dial_deep_research.app.middleware import ImageBudgetMiddleware
from dial_deep_research.app.research import nodes
from dial_deep_research.app.research.limits import (
    TOKENS_PER_IMAGE,
    ContextStop,
    ResearchLimits,
    TimeStop,
    estimate_next_call_tokens,
    request_prefix_tokens,
)
from dial_deep_research.app.research.middleware import ResearchLimitsMiddleware
from dial_deep_research.app.research.state import ResearchState, build_initial_state
from dial_deep_research.app.research.tools import build_finish_iteration_tool
from tests.limits_fakes import unreached_limits
from tests.mcp_fakes import BOTH_SOURCE_KINDS


class _FakeToolCallingModel(GenericFakeChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self


class _AbortError(Exception):
    """Raised by the fake model, as a quota error would be."""


@tool
def rag_search(query: str) -> str:
    """Search the documents."""
    return f"results for {query}"


def _search_then_finish() -> Iterator[AIMessage | Exception]:
    yield AIMessage(
        content="", tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}]
    )
    yield AIMessage(content="", tool_calls=[{"name": "finish_iteration", "args": {}, "id": "c2"}])


def _search_then_fail() -> Iterator[AIMessage | Exception]:
    yield AIMessage(
        content="", tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}]
    )
    raise _AbortError("the second model call fails")


def _search_forever() -> Iterator[AIMessage]:
    turn = 0
    while True:
        turn += 1
        yield AIMessage(
            content="",
            tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": f"c{turn}"}],
        )


def _graph(
    monkeypatch: pytest.MonkeyPatch,
    script: Iterator[Any],
    *,
    limits: ResearchLimits | None = None,
    stopped: list[nodes.ResearchStopped] | None = None,
    tools: list[BaseTool] | None = None,
) -> Any:
    """The real research-agent node as the only node of a graph over the research state.

    `stopped` collects what the node emits when research stops at a limit. `tools` replaces the
    search tool."""
    fake = _FakeToolCallingModel(messages=script)
    monkeypatch.setattr(nodes, "get_chat_model", lambda model_config: fake)
    tools = [*(tools or [rag_search]), build_finish_iteration_tool()]
    system_prompt = nodes.render_research_agent_system_prompt(
        source_kinds=BOTH_SOURCE_KINDS,
        client_rules=(),
        today_date="2026-07-16",
        client_name="ACME",
        data_sources="The topics map.",
        data_sources_instructions="",
        glossary=None,
    )
    limits = limits or unreached_limits()
    agent = nodes.build_research_agent(
        tools=tools,
        system_prompt=system_prompt,
        limits=limits,
        prefix_tokens=request_prefix_tokens(system_prompt=system_prompt, tools=tools),
    )
    builder = StateGraph(ResearchState)
    builder.add_node(  # type: ignore[call-overload]
        node="research-agent",
        action=nodes.make_research_agent_node(
            agent,
            limits=limits,
            emit_research_stopped=stopped.append if stopped is not None else lambda _outcome: None,
        ),
    )
    builder.add_edge(start_key=START, end_key="research-agent")
    builder.add_edge(start_key="research-agent", end_key=END)
    return builder.compile()


def _initial_state(**overrides: Any) -> dict[str, Any]:
    prep = CrossTurnPrepState(
        current_query="How did inflation change?", plan=Plan(steps=["step one"])
    )
    return {**build_initial_state(prep), **overrides}


async def test_an_iteration_is_counted_when_it_finishes(monkeypatch: pytest.MonkeyPatch) -> None:
    graph = _graph(monkeypatch, _search_then_finish())

    final = await graph.ainvoke(_initial_state(research_iteration=4))

    assert final["research_iteration"] == 5


async def test_the_agents_conversation_comes_back_as_research_agent_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    graph = _graph(monkeypatch, _search_then_finish())

    final = await graph.ainvoke(_initial_state())

    messages = final["research_agent_messages"]
    assert isinstance(messages[0], HumanMessage)
    assert [type(m) for m in messages[1:]] == [AIMessage, ToolMessage, AIMessage, ToolMessage]
    assert messages[2].content == "results for q"


async def test_the_agents_stream_parts_keep_their_namespace_and_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The runner reads research-agent's own parts under `research-agent:<task id>` and the key
    `messages`; running the agent inside a node function keeps both."""
    graph = _graph(monkeypatch, _search_then_finish())

    parts = [
        part
        async for part in graph.astream(
            _initial_state(),
            stream_mode=["updates", "values", "tasks"],
            subgraphs=True,
            version="v2",
        )
    ]

    agent_parts = [part for part in parts if part["ns"]]
    assert agent_parts
    assert all(
        len(part["ns"]) == 1 and part["ns"][0].startswith("research-agent:") for part in agent_parts
    )
    agent_values = [part["data"] for part in agent_parts if part["type"] == "values"]
    assert agent_values and all("messages" in data for data in agent_values)
    # The first one arrives as the iteration starts, holding its input.
    assert len(agent_values[0]["messages"]) == 1
    agent_updates = [part["data"] for part in agent_parts if part["type"] == "updates"]
    assert any("messages" in update for data in agent_updates for update in data.values() if update)
    root_values = [part["data"] for part in parts if not part["ns"] and part["type"] == "values"]
    assert all("messages" not in data for data in root_values)


async def test_a_failure_inside_the_iteration_leaves_the_count_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    graph = _graph(monkeypatch, _search_then_fail())
    root_states: list[dict[str, Any]] = []

    with pytest.raises(_AbortError):
        async for part in graph.astream(
            _initial_state(research_iteration=2), stream_mode="values", version="v2"
        ):
            root_states.append(part["data"])

    assert [state["research_iteration"] for state in root_states] == [2]


async def test_the_step_budget_bounds_the_agents_own_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """`recursion_limit` applies to each graph run: the agent's run inside the node exhausts it,
    though the research graph itself takes only one step."""
    graph = _graph(monkeypatch, _search_forever())

    with pytest.raises(GraphRecursionError):
        await graph.ainvoke(_initial_state(), config={"recursion_limit": 6})


# --- The research limits -------------------------------------------------------------------------


def _counted_search(calls: list[int], *, input_tokens: int) -> Iterator[AIMessage]:
    """One search whose call reported `input_tokens`, then `finish_iteration`. `calls` records each
    model call the agent makes."""
    calls.append(1)
    yield AIMessage(
        content="",
        tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}],
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": 10,
            "total_tokens": input_tokens + 10,
        },
    )
    calls.append(2)
    yield AIMessage(content="", tool_calls=[{"name": "finish_iteration", "args": {}, "id": "c2"}])


async def test_a_stop_after_a_tool_batch_ends_the_iteration_before_the_next_call(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    calls: list[int] = []
    stopped: list[nodes.ResearchStopped] = []
    # The first call reported just under the limit of 750,000 tokens, and its tool result then
    # takes the next call over it.
    graph = _graph(
        monkeypatch,
        _counted_search(calls, input_tokens=749_990),
        limits=unreached_limits(context_window=1_000_000),
        stopped=stopped,
    )

    with caplog.at_level(logging.INFO, logger=nodes.__name__):
        final = await graph.ainvoke(_initial_state())

    assert calls == [1]
    messages = final["research_agent_messages"]
    assert [type(m) for m in messages] == [HumanMessage, AIMessage, ToolMessage]
    assert messages[2].content == "results for q"
    assert final["research_stopped_by"] == "context"
    assert final["research_iteration"] == 1
    [outcome] = stopped
    assert isinstance(outcome.stop, ContextStop)
    assert outcome.stop.token_limit == 750_000 and outcome.stop.context_window == 1_000_000
    assert outcome.stop.next_call_tokens >= 750_000
    assert outcome.research_iteration == 1
    records = [r.getMessage() for r in caplog.records if "Research stopped" in r.getMessage()]
    assert len(records) == 1
    assert "limit=context research_iteration=1" in records[0]
    assert "token_limit=750000 context_window=1000000" in records[0]


async def test_a_run_below_both_limits_makes_the_same_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []
    stopped: list[nodes.ResearchStopped] = []
    graph = _graph(
        monkeypatch,
        _counted_search(calls, input_tokens=1_000),
        limits=unreached_limits(context_window=1_000_000),
        stopped=stopped,
    )

    final = await graph.ainvoke(_initial_state())

    assert calls == [1, 2]
    messages = final["research_agent_messages"]
    assert [type(m) for m in messages[1:]] == [AIMessage, ToolMessage, AIMessage, ToolMessage]
    assert final["research_stopped_by"] is None
    assert stopped == []


async def _model_calls_until_the_step_budget(monkeypatch: pytest.MonkeyPatch) -> int:
    calls = 0

    def search_forever() -> Iterator[AIMessage]:
        nonlocal calls
        for message in _search_forever():
            calls += 1
            yield message

    graph = _graph(monkeypatch, search_forever(), limits=unreached_limits(context_window=1_000_000))
    with pytest.raises(GraphRecursionError):
        await graph.ainvoke(_initial_state(), config={"recursion_limit": 30})
    return calls


async def test_the_limits_check_costs_no_step_of_the_step_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The check shares the image budget's hook, so research-agent makes as many model calls
    under one step budget as with the image budget's middleware alone."""
    with_limits = await _model_calls_until_the_step_budget(monkeypatch)
    monkeypatch.setattr(
        nodes,
        "ResearchLimitsMiddleware",
        lambda *, image_limit, limits, prefix_tokens: ImageBudgetMiddleware(limit=image_limit),
    )
    image_budget_alone = await _model_calls_until_the_step_budget(monkeypatch)

    assert with_limits == image_budget_alone > 1


def _image_result(*, images: int) -> ToolMessage:
    image = {"type": "image", "base64": "aGk=", "mime_type": "image/png"}
    return ToolMessage(
        content=[{"type": "text", "text": "page"}, *[image] * images],
        tool_call_id="c1",
        id="t1",
        name="rag_search",
    )


def _hook(limits: ResearchLimits, *, image_limit: int) -> Any:
    return ResearchLimitsMiddleware(image_limit=image_limit, limits=limits, prefix_tokens=0)


def test_the_image_budget_still_substitutes_on_research_agent() -> None:
    update = _hook(unreached_limits(), image_limit=1).before_model(
        {"messages": [_image_result(images=2)]}, None  # type: ignore[arg-type, typeddict-item]
    )

    assert update is not None and "jump_to" not in update
    [substitute] = update["messages"]
    assert substitute.id == "t1" and substitute.status == "error"
    assert "Tool result dropped: it contained 2 image(s)" in substitute.content


def test_the_limits_are_checked_over_the_substituted_messages() -> None:
    counted = AIMessage(
        content="",
        tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}],
        usage_metadata={"input_tokens": 1_000, "output_tokens": 0, "total_tokens": 1_000},
    )
    messages = [counted, _image_result(images=2)]
    # With both images the next call would pass the limit; without them it stays below it.
    window = 2 * (1_000 + TOKENS_PER_IMAGE)
    assert estimate_next_call_tokens(messages, prefix_tokens=0) >= window // 2

    within_budget = _hook(unreached_limits(context_window=window), image_limit=1)
    update = within_budget.before_model(
        {"messages": messages}, None  # type: ignore[arg-type, typeddict-item]
    )

    assert update is not None and "jump_to" not in update


def test_a_stop_keeps_the_substitutes_and_ends_the_loop() -> None:
    counted = AIMessage(
        content="",
        tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}],
        usage_metadata={"input_tokens": 900, "output_tokens": 0, "total_tokens": 900},
    )
    limits = unreached_limits(context_window=1_000)

    update = _hook(limits, image_limit=1).before_model(
        {"messages": [counted, _image_result(images=2)]},
        None,  # type: ignore[arg-type, typeddict-item]
    )

    assert update is not None
    assert update["jump_to"] == "end"
    assert [m.id for m in update["messages"]] == ["t1"]
    assert isinstance(limits.stop, ContextStop)


def test_a_time_stop_ends_the_loop_before_the_model_call() -> None:
    now = [0.0]
    limits = ResearchLimits(
        max_minutes=1, context_fraction=0.75, context_window=None, clock=lambda: now[0]
    )
    limits.start()
    now[0] = 90.0

    update = _hook(limits, image_limit=50).before_model(
        {"messages": [HumanMessage(content="Research inflation.")]},
        None,  # type: ignore[arg-type, typeddict-item]
    )

    assert update == {"jump_to": "end"}
    assert isinstance(limits.stop, TimeStop)


@tool
def fetch_page(page: int) -> list[dict[str, Any]]:
    """Fetch a page as images."""
    image = {"type": "image", "base64": "aGk=", "mime_type": "image/png"}
    return [{"type": "text", "text": f"page {page}"}, image, image]


async def test_a_stop_keeps_the_image_budgets_substitute_in_the_transcript(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hook that stops the loop also substitutes the overflowing images, and the agent's state
    keeps the substitute, so the report reads what the stopped call would have read."""
    monkeypatch.setattr(nodes.settings, "max_context_images", 1)
    # The clock reads 0 when research starts and at the first check, then two hours later.
    clock = iter([0.0, 0.0, 7_200.0])
    limits = ResearchLimits(
        max_minutes=60, context_fraction=0.75, context_window=None, clock=lambda: next(clock)
    )
    limits.start()
    calls: list[int] = []

    def fetch_then_finish() -> Iterator[AIMessage]:
        calls.append(1)
        yield AIMessage(
            content="", tool_calls=[{"name": "fetch_page", "args": {"page": 1}, "id": "c1"}]
        )
        calls.append(2)
        yield AIMessage(
            content="", tool_calls=[{"name": "finish_iteration", "args": {}, "id": "c2"}]
        )

    graph = _graph(monkeypatch, fetch_then_finish(), limits=limits, tools=[fetch_page])

    final = await graph.ainvoke(_initial_state())

    assert calls == [1]
    assert final["research_stopped_by"] == "time"
    *_, result = final["research_agent_messages"]
    assert isinstance(result, ToolMessage) and result.tool_call_id == "c1"
    assert result.status == "error"
    assert "Tool result dropped: it contained 2 image(s)" in str(result.content)
