"""The phrase guard where the report and the preparation tools run it.

The report's guard runs at delivery, on whichever draft the loop settled on, so the last permitted
version and the draft kept after a failed revision are checked like an approved one. The drafts
in the research record stay as the writer wrote them. The preparation tools record the query and
the plan as the guard returns them.
"""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.documents.base import Blob
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import Runnable, RunnableLambda
from langgraph.types import ValuesStreamPart

from dial_deep_research.app import phrase_guard as guard_module
from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.history import Clarification, CrossTurnPrepState
from dial_deep_research.app.phrase_guard import GuardSources, GuardTarget, PhraseGuard
from dial_deep_research.app.preparation import tools as tools_module
from dial_deep_research.app.preparation.prompts import QueryReviewResponse
from dial_deep_research.app.preparation.tools import PrepTools
from dial_deep_research.app.research.citation_lookups import CitationLookups
from dial_deep_research.app.research.data_queries import DataQueryStore
from dial_deep_research.app.research.runner import ResearchRunner
from dial_deep_research.app_properties import DocumentMetadataSource, QualityRule
from tests.dial_spies import ChoiceSpy
from tests.phrase_guard_fakes import FakeGuardModel, reword

pytestmark = pytest.mark.asyncio

_RULE = QualityRule(
    name="Unemployment wording",
    report_writer='Write "unemployment rate" wherever you would write "jobless rate".',
    forbidden_phrases=["jobless rate"],
)
_FIX = reword({"jobless rate": "unemployment rate"})
_TITLE_KEY = "publication_title"


class _MetadataClient:
    """Answers the document-metadata read with one title per document."""

    def __init__(self, titles: dict[int, str]) -> None:
        self._titles = titles

    async def get_resources(self, server_name: str, *, uris: list[str]) -> list[Blob]:
        body = {str(i): {_TITLE_KEY: title} for i, title in self._titles.items()}
        return [Blob.from_data(data=json.dumps(body), mime_type="application/json")]


def _runner_with(state: dict[str, Any]) -> tuple[ResearchRunner, ChoiceSpy]:
    """A runner in the state the graph leaves it in after `state`, the graph's last state."""
    choice = ChoiceSpy()
    runner = ResearchRunner(choice)  # type: ignore[arg-type]
    runner._handle_part(ValuesStreamPart(type="values", ns=(), data=state, interrupts=()))
    return runner, choice


async def _deliver(
    runner: ResearchRunner,
    *,
    guard: PhraseGuard | None,
    titles: dict[int, str] | None = None,
) -> None:
    await runner._deliver_report(
        file_sharing_tool=None,
        configured_tool_name=None,
        lookups=CitationLookups(
            dataset_tool=None,
            client=_MetadataClient(titles or {}),  # type: ignore[arg-type]
            document_source=DocumentMetadataSource(
                server_name="publications",
                resource_template="documents://metadata/{document_ids}",
                title_key=_TITLE_KEY,
            ),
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
        phrase_guard=guard,
    )


def _guard(monkeypatch: pytest.MonkeyPatch, model: FakeGuardModel) -> PhraseGuard:
    monkeypatch.setattr(guard_module, "get_chat_model", lambda model_config: model)
    return PhraseGuard(rules=[_RULE], target=GuardTarget.REPORT)


def _state(reports: list[str], **channels: Any) -> dict[str, Any]:
    return {
        "research_agent_messages": [HumanMessage(content="q")],
        "reports": reports,
        "report_reviews": [],
        "report_revision_failed": False,
        **channels,
    }


async def test_the_settled_draft_is_delivered_with_the_phrase_reworded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = "## Summary\n\nThe jobless rate rose to 4.2%."
    runner, choice = _runner_with(_state([draft]))

    await _deliver(runner, guard=_guard(monkeypatch, FakeGuardModel(_FIX)))

    assert choice.content.startswith("## Summary\n\nThe unemployment rate rose to 4.2%.")
    # The research record keeps the draft as the writer wrote it.
    assert runner.completed_progress().channels["reports"] == [draft]


async def test_the_last_permitted_version_that_went_unreviewed_is_checked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Two drafts and one review round: the second draft was the last version, delivered unreviewed.
    first = "## Summary\n\nWages rose."
    last = "## Summary\n\nThe jobless rate rose."
    runner, choice = _runner_with(_state([first, last], report_reviews=["one round"]))

    await _deliver(runner, guard=_guard(monkeypatch, FakeGuardModel(_FIX)))

    assert choice.content.startswith("## Summary\n\nThe unemployment rate rose.")


async def test_the_draft_kept_after_a_failed_revision_is_checked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = "## Summary\n\nThe jobless rate rose."
    runner, choice = _runner_with(_state([draft], report_revision_failed=True))

    await _deliver(runner, guard=_guard(monkeypatch, FakeGuardModel(_FIX)))

    assert choice.content.startswith("## Summary\n\nThe unemployment rate rose.")


async def test_a_failing_guard_delivers_the_draft_as_settled(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    draft = "## Summary\n\nThe jobless rate rose."
    runner, choice = _runner_with(_state([draft]))
    guard = _guard(monkeypatch, FakeGuardModel(_FIX))

    async def raise_on_check(texts: Any, *, sources: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(guard, "check", raise_on_check)
    caplog.set_level(logging.WARNING)

    await _deliver(runner, guard=guard)

    assert choice.content.startswith(draft)
    assert any("step=phrase_guard" in record.getMessage() for record in caplog.records)


async def test_the_guard_reads_the_cited_titles_and_the_tool_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = "## Summary\n\nThe jobless rate fell [doc 3, page 2]."
    transcript = [
        HumanMessage(content="q"),
        AIMessage(content="", tool_calls=[{"id": "c1", "name": "search_documents", "args": {}}]),
        ToolMessage(
            content="Economists expect the jobless rate to fall.",
            tool_call_id="c1",
            name="search_documents",
        ),
    ]
    runner, _ = _runner_with(_state([draft], research_agent_messages=transcript))
    model = FakeGuardModel(_FIX)

    await _deliver(
        runner,
        guard=_guard(monkeypatch, model),
        titles={3: "Jobless rate outlook 2025"},
    )

    [(_, human)] = model.messages
    assert "- Jobless rate outlook 2025" in human[1]
    assert '[doc 3, page 2]: the publication "Jobless rate outlook 2025"' in human[1]
    assert "From a result of the tool search_documents" in human[1]


async def test_a_cited_title_keeps_the_phrase_without_a_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = "## Summary\n\nThe Jobless rate outlook 2025 expects a fall [doc 3, page 2]."
    runner, choice = _runner_with(_state([draft]))
    model = FakeGuardModel(_FIX)

    await _deliver(
        runner, guard=_guard(monkeypatch, model), titles={3: "Jobless rate outlook 2025"}
    )

    assert model.calls == 0
    assert "The Jobless rate outlook 2025 expects a fall" in choice.content


async def test_a_channel_without_a_forbidden_phrase_makes_no_guard_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft = "## Summary\n\nThe jobless rate rose."
    runner, choice = _runner_with(_state([draft]))
    model = FakeGuardModel(_FIX)
    monkeypatch.setattr(guard_module, "get_chat_model", lambda model_config: model)
    rule = QualityRule(name="Wording", report_writer="Write it so.")

    await _deliver(runner, guard=PhraseGuard(rules=[rule], target=GuardTarget.REPORT))

    assert model.calls == 0
    assert choice.content.startswith(draft)


# --- the preparation tools ------------------------------------------------------------------------


class _FakeCheckLLM:
    """Stands in for the clarity check, and records the query it was asked about."""

    def __init__(self) -> None:
        self.messages: list[Any] = []

    def with_structured_output(
        self, schema: type[Any], *, include_raw: bool = False
    ) -> Runnable[Any, Any]:
        async def call(messages: list[Any]) -> dict[str, Any]:
            self.messages.append(messages)
            parsed = QueryReviewResponse(assessment="Settled.", questions=[])
            return {"parsed": parsed, "parsing_error": None, "raw": AIMessage(content="")}

        return RunnableLambda(call)


_PREP_RULE = QualityRule(
    name="Unemployment wording",
    preparation_agent='Write "unemployment rate" for "jobless rate".',
    forbidden_phrases=["jobless rate"],
    allowed_names=["Jobless rate index"],
)


def _prep_tools(
    monkeypatch: pytest.MonkeyPatch, state: CrossTurnPrepState
) -> tuple[PrepTools, FakeGuardModel]:
    model = FakeGuardModel(_FIX)
    monkeypatch.setattr(guard_module, "get_chat_model", lambda model_config: model)
    tools = PrepTools(
        state,
        today_date="2026-08-21",
        data_sources="publications",
        phrase_guard=PhraseGuard(rules=[_PREP_RULE], target=GuardTarget.QUERY_AND_PLAN),
        guard_sources=GuardSources(),
    )
    return tools, model


async def test_update_query_records_the_reworded_query_and_checks_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check = _FakeCheckLLM()
    monkeypatch.setattr(tools_module, "get_chat_model", lambda model_config: check)
    state = CrossTurnPrepState()
    tools, _ = _prep_tools(monkeypatch, state)

    await tools.build()[0].coroutine(
        query="What was the jobless rate in 2024?",
        runtime=SimpleNamespace(state={"messages": []}),
    )

    assert state.current_query == "What was the unemployment rate in 2024?"
    [[_, (_, human)]] = check.messages
    assert "What was the unemployment rate in 2024?" in human


async def test_update_plan_records_and_returns_the_reworded_steps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = CrossTurnPrepState(
        current_query="What was the unemployment rate in 2024?",
        clarification=Clarification(questions=[]),
    )
    tools, _ = _prep_tools(monkeypatch, state)

    result = await tools.build()[1].coroutine(
        steps=["Retrieve the jobless rate for 2024.", "List the datasets."]
    )

    assert state.plan is not None
    assert state.plan.steps == ["Retrieve the unemployment rate for 2024.", "List the datasets."]
    assert "1. Retrieve the unemployment rate for 2024." in result
    assert "jobless" not in result


async def test_a_plan_step_keeps_the_phrase_in_a_source_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = CrossTurnPrepState(
        current_query="How did the Jobless rate index move in 2024?",
        clarification=Clarification(questions=[]),
    )
    tools, model = _prep_tools(monkeypatch, state)

    await tools.build()[1].coroutine(steps=["Retrieve the Jobless rate index for 2024."])

    assert state.plan is not None
    assert state.plan.steps == ["Retrieve the Jobless rate index for 2024."]
    assert model.calls == 0


async def test_without_a_guard_the_plan_is_recorded_as_written() -> None:
    state = CrossTurnPrepState(
        current_query="What was the jobless rate in 2024?",
        clarification=Clarification(questions=[]),
    )
    update_plan = PrepTools(state, today_date="2026-08-21", data_sources="publications").build()[1]

    await update_plan.coroutine(steps=["Retrieve the jobless rate for 2024."])

    assert state.plan is not None
    assert state.plan.steps == ["Retrieve the jobless rate for 2024."]
