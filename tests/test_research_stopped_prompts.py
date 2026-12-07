"""What the report calls are told after research stopped at a limit (the research-wind-down spec).

After a stop, the writer's system prompt, the blind review's system prompt and the grounded
review's instructions take their stop variants. A run whose research did not stop sends the base
texts, and the report request and the review request are the same in both cases.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import Runnable, RunnableLambda

from dial_deep_research.app.research import nodes
from dial_deep_research.app.research.prompts import (
    GROUNDED_REVIEW_SYSTEM_MESSAGE,
    ReportReview,
    render_blind_review_system_prompt,
    render_grounded_review_prompt,
    render_report_system_prompt,
)
from dial_deep_research.app.research.state import ReportReviewRound
from dial_deep_research.app_properties import DEFAULT_REPORT_STRUCTURE, QualityRule
from tests.citation_fakes import no_lookups
from tests.mcp_fakes import BOTH_SOURCE_KINDS

_COMPLETE = "The research is complete."
_STOPPED = "The research stopped before it finished."
_COVERAGE = "evidence coverage was judged elsewhere"
_CLIENT_RULES = (
    QualityRule(name="Units", report_writer="Give units.", report_review_blind="Check units."),
    QualityRule(name="Dates", report_writer="Give dates.", report_review_grounded="Check dates."),
)


def _writer(*, research_stopped: bool) -> str:
    return render_report_system_prompt(
        today_date="2026-12-01",
        # The writer instructions open with a heading, as the report rules render them.
        rules="## Report structure\n\nThe structure rules.",
        protected_sections="Key Findings",
        data_sources="The topics map.",
        glossary=False,
        source_kinds=BOTH_SOURCE_KINDS,
        client_rules=_CLIENT_RULES,
        research_stopped=research_stopped,
    )


def _blind(*, research_stopped: bool) -> str:
    return render_blind_review_system_prompt(
        today_date="2026-12-01",
        data_sources="The topics map.",
        glossary=False,
        glossary_check=False,
        glossary_tool_results=[],
        source_kinds=BOTH_SOURCE_KINDS,
        client_rules=_CLIENT_RULES,
        research_stopped=research_stopped,
    )


def _grounded(*, research_stopped: bool) -> str:
    return render_grounded_review_prompt(
        today_date="2026-12-01",
        data_sources="The topics map.",
        source_kinds=BOTH_SOURCE_KINDS,
        glossary=False,
        client_rules=_CLIENT_RULES,
        research_stopped=research_stopped,
    )


def _section(prompt: str, heading: str) -> str:
    """The text of the `## heading` section of `prompt`, up to the next `## ` heading."""
    start = prompt.index(f"## {heading}\n")
    end = prompt.find("\n## ", start + 1)
    return prompt[start : end if end != -1 else None]


def _named_rules(section: str) -> list[str]:
    """The rule names a stop instruction lists, each as `- "<name>"`."""
    return re.findall(r'^\s+- "([^"]+)"', section, flags=re.MULTILINE)


def _rule_names_in(prompt: str) -> set[str]:
    """The rules and sections a prompt carries, by the heading it gives each."""
    return set(re.findall(r"^#{2,3} (.+)$", prompt, flags=re.MULTILINE))


# --- The writer's system prompt ------------------------------------------------------------------

_WRITER_STOP_HEADING = "When research stopped before it finished"


def test_the_writers_stop_variant_does_not_say_that_the_research_is_complete() -> None:
    prompt = _writer(research_stopped=True)

    assert _COMPLETE not in prompt
    assert prompt.count(_STOPPED) == 1


def test_the_writers_base_prompt_changes_only_where_the_stop_variant_differs() -> None:
    """The stop variant is the base prompt with its opening sentence replaced and the stop
    instruction added, so a run with no stop sends today's prompt."""
    base = _writer(research_stopped=False)
    stopped = _writer(research_stopped=True)
    stop_section = "\n" + _section(stopped, _WRITER_STOP_HEADING)

    assert _COMPLETE in base and _WRITER_STOP_HEADING not in base
    assert stopped.replace(_STOPPED, _COMPLETE).replace(stop_section, "", 1) == base


def test_the_writers_stop_instruction_names_each_rule_that_asks_for_no_source_gives() -> None:
    prompt = _writer(research_stopped=True)
    named = _named_rules(_section(prompt, _WRITER_STOP_HEADING))

    assert named == [
        "Nearest matches when no exact match exists",
        "When to say that evidence is missing",
        "No conclusion that no source states",
        "Qualifying context next to its value",
        "No calculation by research or the report",
        "Removal",
    ]
    # Each name is a rule or a section of the same prompt, so a renamed rule fails here.
    assert set(named) <= _rule_names_in(prompt)


def test_the_writers_stop_instruction_keeps_the_two_cases_with_their_own_statement() -> None:
    section = _section(_writer(research_stopped=True), _WRITER_STOP_HEADING)

    assert "to each client-specific rule and to each section\n  description" in section
    assert '"The limitation stated where evidence is missing"' in section
    assert "answers the request for that item" in section
    assert "what a retrieved source states or does not state" in section
    assert "Never mention content that a rule excludes" in section
    assert "still say that the evidence\n  could not be retrieved" in section
    assert "Do not say why the research stopped." in section


def test_the_writers_stop_variant_carries_no_limit_or_measurement() -> None:
    section = _section(_writer(research_stopped=True), _WRITER_STOP_HEADING)

    assert "minute" not in section
    assert "context window" not in section
    assert "time limit" not in section
    # The one number is the year of the example statement about the publications.
    assert re.findall(r"\d+", section) == ["2025"]


# --- The reviews' instructions -------------------------------------------------------------------

_BLIND_STOP_HEADING = "Checks after research stopped before it finished"
_GROUNDED_STOP_HEADING = "Rules after research stopped before it finished"


def test_the_reviews_base_texts_change_only_where_the_stop_variants_differ() -> None:
    for render, heading in ((_blind, _BLIND_STOP_HEADING), (_grounded, _GROUNDED_STOP_HEADING)):
        base = render(research_stopped=False)
        stopped = render(research_stopped=True)
        stop_section = _section(stopped, heading) + "\n"

        assert _COVERAGE in base and heading not in base
        assert _COVERAGE not in stopped
        restored = stopped.replace(stop_section, "", 1).replace(
            "the research stopped before it finished", _COVERAGE
        )
        assert restored == base


def test_the_blind_stop_checks_name_only_rules_that_the_blind_review_carries() -> None:
    prompt = _blind(research_stopped=True)
    section = _section(prompt, _BLIND_STOP_HEADING)
    named = _named_rules(section)

    assert named == [
        "When to say that evidence is missing",
        "The limitation stated where evidence is missing",
        "Removal",
    ]
    assert set(named) <= _rule_names_in(prompt)
    assert "Qualifying context next to its value" not in section


def test_the_blind_stop_checks_come_before_what_is_not_its_job() -> None:
    prompt = _blind(research_stopped=True)

    assert prompt.index(f"## {_BLIND_STOP_HEADING}") < prompt.index("## Not your job")


def test_the_blind_stop_checks_reject_two_more_statements() -> None:
    section = _section(_blind(research_stopped=True), _BLIND_STOP_HEADING)

    assert "content that a rule excludes is a violation of\n  \"Removal\"" in section
    assert "A statement of why the research stopped is a violation." in section


def test_the_grounded_stop_rules_name_only_rules_that_the_grounded_review_carries() -> None:
    prompt = _grounded(research_stopped=True)
    section = _section(prompt, _GROUNDED_STOP_HEADING)
    named = _named_rules(section)

    assert named == [
        "Nearest matches when no exact match exists",
        "When to say that evidence is missing",
        "No conclusion that no source states",
        "The limitation stated where evidence is missing",
        "Qualifying context next to its value",
        "No calculation by research or the report",
    ]
    assert set(named) <= _rule_names_in(prompt)
    assert "Removal" not in section


def test_the_grounded_stop_rules_come_among_its_rules_before_what_is_not_its_job() -> None:
    prompt = _grounded(research_stopped=True)

    assert (
        prompt.index("## The findings")
        < prompt.index(f"## {_GROUNDED_STOP_HEADING}")
        < prompt.index("## Not your job")
    )


def test_the_grounded_stop_rules_still_ask_for_a_value_that_the_findings_hold() -> None:
    section = _section(_grounded(research_stopped=True), _GROUNDED_STOP_HEADING)

    assert "When the findings hold a value that the draft says the report does not cover" in section


def test_each_stop_instruction_keeps_statements_about_a_retrieved_source() -> None:
    for prompt, heading in (
        (_writer(research_stopped=True), _WRITER_STOP_HEADING),
        (_blind(research_stopped=True), _BLIND_STOP_HEADING),
        (_grounded(research_stopped=True), _GROUNDED_STOP_HEADING),
    ):
        section = _section(prompt, heading)
        assert "a retrieved source states or does not state is not a statement that no" in section
        assert "no source gives" in section
        assert "each client-specific" in section and "each section" in section


# --- The nodes select the variant by the stop in the state ---------------------------------------


def _state(*, research_stopped_by: str | None, reports: list[str] | None = None) -> Any:
    return {
        "research_agent_messages": [HumanMessage(content="Research question:\nq\n\n1. step one")],
        "research_query": "what happened to inflation?",
        "approved_plan": ["step one"],
        "research_iteration": 1,
        "research_reviews": [],
        "reports": reports or [],
        "report_reviews": (
            [
                ReportReviewRound(
                    draft_number=1,
                    rule_violations=["Shorten it."],
                    blind_review=None,
                    grounded_review=None,
                )
            ]
            if reports
            else []
        ),
        "report_revision_failed": False,
        "research_stopped_by": research_stopped_by,
    }


class _RecordingWriter:
    def __init__(self) -> None:
        self.calls: list[list[BaseMessage]] = []

    async def __call__(self, messages: list[BaseMessage]) -> AIMessage:
        self.calls.append(list(messages))
        return AIMessage(content="## Summary\n\nA draft.")


def _report_node(writer: _RecordingWriter, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(nodes, "get_chat_model", lambda model_config: RunnableLambda(writer))
    return nodes.make_report_node(
        source_kinds=BOTH_SOURCE_KINDS,
        client_rules=(),
        today_date="2026-12-01",
        sections=DEFAULT_REPORT_STRUCTURE,
        max_words=2750,
        references_name="References",
        lookups=no_lookups(),
        data_sources="The topics map.",
        glossary=None,
        emit_revision_failed_stage=lambda _outcome: None,
        emit_activity=lambda _title: None,
    )


async def test_every_draft_of_a_stopped_run_gets_the_same_stop_variant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    writer = _RecordingWriter()
    node = _report_node(writer, monkeypatch)

    await node(_state(research_stopped_by="time"))
    await node(_state(research_stopped_by="time", reports=["## Summary\n\nA draft."]))

    first, revision = writer.calls
    assert _STOPPED in str(first[0].content)
    assert revision[: len(first)] == first


async def test_the_writer_gets_the_same_prompt_whichever_limit_stopped_research(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    writer = _RecordingWriter()
    node = _report_node(writer, monkeypatch)

    await node(_state(research_stopped_by="time"))
    await node(_state(research_stopped_by="context"))

    after_time, after_context = writer.calls
    assert after_time == after_context


async def test_a_stop_changes_the_writers_system_prompt_and_not_its_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    writer = _RecordingWriter()
    node = _report_node(writer, monkeypatch)

    await node(_state(research_stopped_by=None))
    await node(_state(research_stopped_by="context"))

    complete, stopped = writer.calls
    assert _COMPLETE in str(complete[0].content) and _STOPPED not in str(complete[0].content)
    assert _STOPPED in str(stopped[0].content)
    assert complete[1:] == stopped[1:]


class _RecordingReviews:
    """Both review calls: the blind review's structured call and the grounded review's plain one."""

    def __init__(self) -> None:
        self.blind_calls: list[list[BaseMessage]] = []
        self.grounded_calls: list[list[BaseMessage]] = []

    def with_retry(self, **_kwargs: Any) -> _RecordingReviews:
        return self

    async def ainvoke(self, messages: list[BaseMessage]) -> AIMessage:
        assert messages[0].content == GROUNDED_REVIEW_SYSTEM_MESSAGE
        self.grounded_calls.append(list(messages))
        return AIMessage(content="No violations.")

    def with_structured_output(
        self, schema: type[Any], *, include_raw: bool = False
    ) -> Runnable[Any, Any]:
        async def call(messages: list[BaseMessage]) -> dict[str, Any]:
            self.blind_calls.append(list(messages))
            parsed = ReportReview(report_violations=[])
            return {"parsed": parsed, "parsing_error": None, "raw": AIMessage(content="")}

        return RunnableLambda(call)


def _review_node(reviews: _RecordingReviews, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(nodes, "get_chat_model", lambda model_config: reviews)
    return nodes.make_report_review_node(
        source_kinds=BOTH_SOURCE_KINDS,
        client_rules=(),
        today_date="2026-12-01",
        sections=DEFAULT_REPORT_STRUCTURE,
        max_words=2750,
        references_name="References",
        lookups=no_lookups(),
        data_sources="The topics map.",
        glossary=None,
        glossary_fetch_listed_terms=False,
        emit_result_stage=lambda _outcome: None,
        emit_activity=lambda _title: None,
    )


def _instructions(grounded_call: list[BaseMessage]) -> str:
    """The grounded review's instructions: the system message before the review request."""
    instructions = grounded_call[-2]
    assert isinstance(instructions, SystemMessage)
    return str(instructions.content)


async def test_every_review_round_of_a_stopped_run_gets_both_stop_variants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reviews = _RecordingReviews()
    node = _review_node(reviews, monkeypatch)
    draft = "## Overview\n\nA draft."

    await node(_state(research_stopped_by="context", reports=[draft]))
    await node(_state(research_stopped_by="context", reports=[draft, draft]))

    assert len(reviews.blind_calls) == len(reviews.grounded_calls) == 2
    for blind_call in reviews.blind_calls:
        assert f"## {_BLIND_STOP_HEADING}" in str(blind_call[0].content)
    for grounded_call in reviews.grounded_calls:
        assert f"## {_GROUNDED_STOP_HEADING}" in _instructions(grounded_call)
    assert reviews.blind_calls[0][0] == reviews.blind_calls[1][0]
    assert _instructions(reviews.grounded_calls[0]) == _instructions(reviews.grounded_calls[1])


async def test_a_stop_changes_the_reviews_instructions_and_not_their_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reviews = _RecordingReviews()
    node = _review_node(reviews, monkeypatch)
    draft = "## Overview\n\nA draft."

    await node(_state(research_stopped_by=None, reports=[draft]))
    await node(_state(research_stopped_by="time", reports=[draft]))

    blind_complete, blind_stopped = reviews.blind_calls
    grounded_complete, grounded_stopped = reviews.grounded_calls
    assert _COVERAGE in str(blind_complete[0].content)
    assert _BLIND_STOP_HEADING not in str(blind_complete[0].content)
    assert _GROUNDED_STOP_HEADING not in _instructions(grounded_complete)
    assert _BLIND_STOP_HEADING in str(blind_stopped[0].content)
    assert _GROUNDED_STOP_HEADING in _instructions(grounded_stopped)
    # The review request is the same with and without a stop, and so is the transcript.
    assert blind_complete[1] == blind_stopped[1]
    assert grounded_complete[-1] == grounded_stopped[-1]
    assert grounded_complete[:-2] == grounded_stopped[:-2]
