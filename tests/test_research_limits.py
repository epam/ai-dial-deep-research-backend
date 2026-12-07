"""The research limits (the research-wind-down spec): the estimate of research-agent's next call,
the two checks, and the read of the model's context window from DIAL Core."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from aidial_client.types.model import ModelLimits
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from dial_deep_research.app.research import limits as limits_module
from dial_deep_research.app.research.limits import (
    TOKENS_PER_IMAGE,
    ContextStop,
    ResearchLimits,
    TimeStop,
    approximate_tokens,
    estimate_next_call_tokens,
    read_context_window,
)
from tests.limits_fakes import dial_reporting


def _call(*, input_tokens: int, output_tokens: int, call_id: str = "c1") -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": call_id}],
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    )


def _result(text: str, *, call_id: str = "c1", images: int = 0) -> ToolMessage:
    image = {"type": "image", "base64": "aGk=", "mime_type": "image/png"}
    content: list[str | dict[str, Any]] = [{"type": "text", "text": text}, *[image] * images]
    return ToolMessage(content=content, tool_call_id=call_id, name="rag_search")


class _Clock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


def _limits(
    *, clock: _Clock, window: int | None = 1_000_000, minutes: int = 60, fraction: float = 0.75
) -> ResearchLimits:
    limits = ResearchLimits(
        max_minutes=minutes, context_fraction=fraction, context_window=window, clock=clock
    )
    limits.start()
    return limits


def test_the_latest_calls_count_plus_the_later_messages() -> None:
    later = [_result("x" * 40_000)]
    messages: list[BaseMessage] = [
        HumanMessage(content="Research inflation."),
        _call(input_tokens=100, output_tokens=10, call_id="c0"),
        _result("old", call_id="c0"),
        _call(input_tokens=500_000, output_tokens=2_000),
        *later,
    ]

    estimate = estimate_next_call_tokens(messages, prefix_tokens=9_999)

    assert estimate == 502_000 + approximate_tokens(later)
    # About four characters per token: the 40,000-character result is about 10,000 tokens.
    assert 10_000 <= estimate - 502_000 < 10_100


def test_a_transcript_with_no_count_is_approximated_whole_with_the_prefix() -> None:
    messages: list[BaseMessage] = [
        HumanMessage(content="Research inflation."),
        AIMessage(
            content="", tool_calls=[{"name": "rag_search", "args": {"query": "q"}, "id": "c1"}]
        ),
        _result("results"),
    ]

    assert estimate_next_call_tokens(messages, prefix_tokens=8_000) == 8_000 + approximate_tokens(
        messages
    )


def test_a_count_of_zero_input_tokens_is_no_count() -> None:
    messages: list[BaseMessage] = [
        HumanMessage(content="Research inflation."),
        _call(input_tokens=0, output_tokens=50),
        _result("results"),
    ]

    assert estimate_next_call_tokens(messages, prefix_tokens=8_000) == 8_000 + approximate_tokens(
        messages
    )


def test_a_zero_count_falls_back_to_the_latest_counted_call() -> None:
    after = [_result("old", call_id="c0"), _call(input_tokens=0, output_tokens=50), _result("new")]
    messages: list[BaseMessage] = [_call(input_tokens=300, output_tokens=20, call_id="c0"), *after]

    assert estimate_next_call_tokens(messages, prefix_tokens=8_000) == 320 + approximate_tokens(
        after
    )


def test_each_image_after_the_latest_call_costs_the_fixed_image_cost() -> None:
    counted = _call(input_tokens=1_000, output_tokens=0)
    without_images = estimate_next_call_tokens([counted, _result("page")], prefix_tokens=0)
    with_images = estimate_next_call_tokens([counted, _result("page", images=2)], prefix_tokens=0)

    assert with_images - without_images == 2 * TOKENS_PER_IMAGE


def test_the_time_limit_stops_research_once_the_minutes_have_passed() -> None:
    clock = _Clock()
    limits = _limits(clock=clock, minutes=60)

    clock.now += 59 * 60
    assert limits.check(next_call_tokens=lambda: 0) is None
    clock.now += 2 * 60
    stop = limits.check(next_call_tokens=lambda: 0)

    assert isinstance(stop, TimeStop)
    assert stop.elapsed_minutes == pytest.approx(61)
    assert stop.max_minutes == 60


def test_the_context_limit_stops_research_at_the_fraction_of_the_window() -> None:
    limits = _limits(clock=_Clock(), window=1_000_000, fraction=0.75)

    assert limits.token_limit == 750_000
    assert limits.check(next_call_tokens=lambda: 600_000) is None
    stop = limits.check(next_call_tokens=lambda: 760_000)

    assert stop == ContextStop(
        next_call_tokens=760_000, token_limit=750_000, context_window=1_000_000
    )


def test_no_context_check_runs_without_a_window() -> None:
    limits = _limits(clock=_Clock(), window=None)

    def never() -> int:
        raise AssertionError("the estimate is not needed without a window")

    assert limits.token_limit is None
    assert limits.check(next_call_tokens=never) is None


def test_the_first_stop_is_kept() -> None:
    clock = _Clock()
    limits = _limits(clock=clock, minutes=60)
    first = limits.check(next_call_tokens=lambda: 900_000)
    clock.now += 120 * 60

    assert isinstance(first, ContextStop)
    assert limits.check(next_call_tokens=lambda: 0) is first
    assert limits.stop is first


def test_a_check_before_research_started_raises() -> None:
    limits = ResearchLimits(max_minutes=60, context_fraction=0.75, context_window=None)

    with pytest.raises(RuntimeError):
        limits.check(next_call_tokens=lambda: 0)


def _warnings_and_errors(caplog: pytest.LogCaptureFixture) -> tuple[list[str], list[str]]:
    records = [r for r in caplog.records if r.name == limits_module.__name__]
    return (
        [r.getMessage() for r in records if r.levelno == logging.WARNING],
        [r.getMessage() for r in records if r.levelno >= logging.ERROR],
    )


async def test_the_window_is_the_prompt_limit_when_dial_core_reports_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    dial = dial_reporting(ModelLimits(max_prompt_tokens=900_000, max_completion_tokens=100_000))

    window = await read_context_window(dial=dial, deployment="gpt-test")

    assert window == 900_000
    assert _warnings_and_errors(caplog) == ([], [])


async def test_the_window_is_the_total_limit_when_dial_core_reports_only_that(
    caplog: pytest.LogCaptureFixture,
) -> None:
    dial = dial_reporting(ModelLimits(max_total_tokens=1_000_000))

    window = await read_context_window(dial=dial, deployment="gpt-test")

    assert window == 1_000_000
    assert _warnings_and_errors(caplog) == ([], [])


@pytest.mark.parametrize("limits", [None, ModelLimits()])
async def test_no_reported_limit_gives_no_window_and_one_warning(
    caplog: pytest.LogCaptureFixture, limits: ModelLimits | None
) -> None:
    window = await read_context_window(dial=dial_reporting(limits), deployment="gpt-test")

    warnings, errors = _warnings_and_errors(caplog)
    assert window is None
    assert len(warnings) == 1 and "kind=no_limit" in warnings[0]
    assert errors == []


async def test_a_failed_read_gives_no_window_and_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    window = await read_context_window(
        dial=dial_reporting(error=ConnectionError("refused")), deployment="gpt-test"
    )

    warnings, errors = _warnings_and_errors(caplog)
    assert window is None
    assert len(warnings) == 1
    assert "kind=request_failed" in warnings[0] and "error=ConnectionError" in warnings[0]
    assert "refused" not in warnings[0]
    assert errors == []
