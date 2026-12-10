"""The forbidden-phrase replacement as the research runner runs it: on the settled draft before the
citation step, and on each status title before its activity stage opens.

The string rules are `test_forbidden_phrases.py`'s; this suite is about where the runner applies
them.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest
from langchain_core.messages import ToolCall

from dial_deep_research.app import forbidden_phrases as phrases_module
from dial_deep_research.app.research.tools import UPDATE_STATUS_TOOL_NAME
from dial_deep_research.app_properties import ForbiddenPhrase
from tests.test_report_delivery import (
    _METADATA_SOURCE,
    _URL,
    _deliver,
    _make_runner,
    _MetadataClient,
    _settle,
    _sharing_tool,
    _with_empty_section,
)

_PHRASES = [ForbiddenPhrase(phrase="jobless rate", replacement="unemployment rate")]
_TITLE = "ACME Jobless Rate Review 2025"


async def test_the_delivered_report_uses_the_channels_term() -> None:
    runner, choice = _make_runner()
    runner._phrases = _PHRASES
    _settle(runner, "The jobless rate rose.")

    await _deliver(runner, configured_tool_name=None)

    assert choice.content == _with_empty_section("The unemployment rate rose.")


async def test_the_research_record_keeps_the_writers_draft() -> None:
    runner, _ = _make_runner()
    runner._phrases = _PHRASES
    _settle(runner, "The jobless rate rose.")

    await _deliver(runner, configured_tool_name=None)

    assert runner.completed_progress().channels["reports"] == ["The jobless rate rose."]


async def test_a_channel_without_phrases_delivers_the_draft_as_settled() -> None:
    runner, choice = _make_runner()
    _settle(runner, "The jobless rate rose.")

    await _deliver(runner, configured_tool_name=None)

    assert choice.content == _with_empty_section("The jobless rate rose.")


async def test_a_cited_title_is_replaced_and_its_pill_keeps_the_metadata_title() -> None:
    runner, choice = _make_runner()
    runner._phrases = _PHRASES
    _settle(runner, "*ACME Jobless Rate Review 2025* [doc 442, page 3] covers ten countries.")

    await _deliver(
        runner,
        tool=_sharing_tool(urls={"442": _URL}),
        mcp_client=_MetadataClient({442: _TITLE}),
        metadata_source=_METADATA_SOURCE,
        pill_title_max_chars=None,
    )

    assert choice.content.startswith("*ACME Unemployment Rate Review 2025* <cit")
    annotations = choice.chunks[0]["choices"][0]["delta"]["custom_content"]["annotations"]
    assert [a["body"]["title"] for a in annotations] == [f"{_TITLE}, page 3"]


async def test_a_citation_step_failure_delivers_the_replaced_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner, choice = _make_runner()
    runner._phrases = _PHRASES
    _settle(runner, "The jobless rate rose.")

    async def failing_step(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(runner, "_run_citation_step", failing_step)

    await _deliver(runner, configured_tool_name=None)

    assert choice.content == "The unemployment rate rose."


async def test_an_error_in_the_replacement_still_runs_the_citation_step(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runner, choice = _make_runner()
    runner._phrases = _PHRASES
    _settle(runner, "The jobless rate rose. [doc 442, page 3]")

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(phrases_module, "apply_replacements", broken)

    await _deliver(runner, tool=_sharing_tool(urls={"442": _URL}))

    assert choice.content.startswith("The jobless rate rose. <cit")
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == [
        "Forbidden-phrase replacement failed, the text goes on as given: target=report"
        " error=RuntimeError"
    ]


def _status_call(status: str) -> ToolCall:
    return ToolCall(name=UPDATE_STATUS_TOOL_NAME, args={"status": status}, id="call-1")


def test_a_status_opens_its_stage_with_the_channels_term(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=phrases_module.__name__)
    runner, choice = _make_runner()
    runner._phrases = _PHRASES

    runner._handle_status_calls([_status_call("Checking jobless rate data")])

    assert choice.stage_titles == ["Checking unemployment rate data"]
    [record] = [r for r in caplog.records if r.name == phrases_module.__name__]
    assert "target=status candidates=1 stayed=0 replaced=1" in record.getMessage()


def test_a_status_on_a_channel_without_phrases_is_shown_as_written() -> None:
    runner, choice = _make_runner()

    runner._handle_status_calls([_status_call("Checking jobless rate data")])

    assert choice.stage_titles == ["Checking jobless rate data"]
