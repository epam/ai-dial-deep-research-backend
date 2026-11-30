"""The phrase guard: where it finds a forbidden phrase, what it sends the model, and which answers
it accepts. The model is a fake, so each test pins what code decides."""

from __future__ import annotations

import logging

import pytest
from pydantic import ValidationError

from dial_deep_research.app import phrase_guard as guard_module
from dial_deep_research.app.phrase_guard import (
    GuardSources,
    GuardTarget,
    PhraseGuard,
    SourceText,
)
from dial_deep_research.app_properties import Prompts, QualityRule
from tests.phrase_guard_fakes import FakeGuardModel, reword

pytestmark = pytest.mark.asyncio

_RULE = QualityRule(
    name="Unemployment wording",
    report_writer='Write "unemployment rate" wherever you would write "jobless rate".',
    preparation_agent='In the query and the plan, write "unemployment rate" for "jobless rate".',
    forbidden_phrases=["jobless rate"],
    allowed_names=["Jobless rate index"],
)

_FIX = reword({"jobless rate": "unemployment rate", "Jobless rate": "Unemployment rate"})


def _guard(
    monkeypatch: pytest.MonkeyPatch,
    responder: object = _FIX,
    *,
    rules: tuple[QualityRule, ...] = (_RULE,),
    target: GuardTarget = GuardTarget.REPORT,
    fail: Exception | None = None,
) -> tuple[PhraseGuard, FakeGuardModel]:
    model = FakeGuardModel(responder, fail=fail)  # type: ignore[arg-type]
    monkeypatch.setattr(guard_module, "get_chat_model", lambda model_config: model)
    return PhraseGuard(rules=rules, target=target), model


async def _check(guard: PhraseGuard, text: str, sources: GuardSources | None = None) -> str:
    outcome = await guard.check([text], sources=sources or GuardSources())
    return outcome.texts[0]


# --- finding the phrase ---------------------------------------------------------------------------


async def test_a_text_without_the_phrase_costs_no_call(monkeypatch: pytest.MonkeyPatch) -> None:
    guard, model = _guard(monkeypatch)

    assert await _check(guard, "The unemployment rate rose to 4.2%.") == (
        "The unemployment rate rose to 4.2%."
    )
    assert model.calls == 0


@pytest.mark.parametrize(
    "use",
    [
        "Jobless Rate",
        "jobless-rate",
        "jobless–rate",
        "jobless rate",
        "jobless&nbsp;rate",
        "**jobless** rate",
        "jobless _rate_",
        "jobless\nrate",
    ],
)
async def test_the_phrase_is_found_in_any_case_and_across_separators_and_emphasis(
    monkeypatch: pytest.MonkeyPatch, use: str
) -> None:
    guard, model = _guard(monkeypatch, lambda part, message: ("keep", [], [], None))

    await _check(guard, f"The {use} figures rose.")

    assert model.parts_first_sent() == [f"The {use} figures rose."]


async def test_a_longer_word_is_not_the_phrase(monkeypatch: pytest.MonkeyPatch) -> None:
    guard, model = _guard(monkeypatch)

    await _check(guard, "Jobless rates rose.")

    assert model.calls == 0


async def test_a_heading_word_and_the_next_line_are_not_one_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)

    await _check(guard, "## The jobless\n\nRate cuts followed.")

    assert model.calls == 0


# --- names that keep the phrase without a call ----------------------------------------------------


async def test_an_allowed_name_in_its_own_case_costs_no_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)

    text = "The Jobless rate index rose to 104.2."
    assert await _check(guard, text) == text
    assert model.calls == 0


async def test_an_allowed_name_in_another_case_is_asked_about(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch, lambda part, message: ("keep", [], [], None))

    await _check(guard, "The jobless rate index rose to 104.2.")

    assert model.parts_first_sent() == ["The jobless rate index rose to 104.2."]


async def test_a_dataset_name_the_sources_report_keeps_the_phrase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = QualityRule(name="Wording", report_writer="Write it so.", forbidden_phrases=["jobless"])
    guard, model = _guard(monkeypatch, rules=(rule,))

    text = "The Jobless Claims Survey covers 2024."
    assert await _check(guard, text, GuardSources(names=["Jobless Claims Survey"])) == text
    assert model.calls == 0


async def test_one_rules_allowed_name_keeps_another_rules_phrase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = QualityRule(
        name="Index wording", report_writer="Write it so.", forbidden_phrases=["rate index"]
    )
    guard, model = _guard(monkeypatch, rules=(_RULE, other))

    await _check(guard, "The Jobless rate index rose to 104.2.")

    assert model.calls == 0


# --- parts ----------------------------------------------------------------------------------------


async def test_only_the_parts_with_the_phrase_reach_the_model_and_the_rest_is_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)
    draft = (
        "## Summary\n\n"
        "Wages grew by 3.1%. The jobless rate rose to 4.2% [doc 3, page 2]. Prices held.\n\n"
        "- First, the jobless rate rose.\n"
        "- Second, wages grew.\n"
    )

    delivered = await _check(guard, draft)

    assert model.parts_sent() == [
        "The jobless rate rose to 4.2% [doc 3, page 2].",
        "First, the jobless rate rose.",
    ]
    assert delivered == draft.replace("jobless rate", "unemployment rate")


async def test_a_heading_and_a_table_cell_are_parts_of_their_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)
    draft = (
        "## Jobless rate outlook\n\n"
        "| Measure | 2024 |\n"
        "|---|---|\n"
        "| Jobless rate | 4.2% |\n"
    )

    delivered = await _check(guard, draft)

    assert model.parts_sent() == ["Jobless rate outlook", "Jobless rate"]
    assert delivered == draft.replace("Jobless rate", "Unemployment rate")


async def test_a_code_block_holds_no_part(monkeypatch: pytest.MonkeyPatch) -> None:
    guard, model = _guard(monkeypatch)

    await _check(guard, "```\njobless rate\n```\n")

    assert model.calls == 0


async def test_a_sentence_continued_on_the_next_line_is_one_part(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch, lambda part, message: ("keep", [], [], None))

    await _check(guard, "The jobless\nrate rose. Wages grew.")

    assert model.parts_first_sent() == ["The jobless\nrate rose."]


# --- what the model gets --------------------------------------------------------------------------


async def test_the_model_gets_the_rule_and_each_parts_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)
    sources = GuardSources(
        names=["Jobless Rate Survey"],
        texts=[
            SourceText(
                origin="a result of the tool search_documents",
                text="Economists expect the jobless rate to fall next year.",
            )
        ],
        describe_citations=lambda part: ['[doc 3, page 2]: the publication "Market Outlook 2025"'],
    )

    await _check(
        guard, "## Labour market\n\nWages grew. The jobless rate fell [doc 3, page 2].", sources
    )

    [(system, human)] = model.messages
    assert _RULE.report_writer is not None
    assert _RULE.report_writer in system[1]
    assert '"jobless rate"' in system[1]
    message = human[1]
    assert "<known_source_names>\n- Jobless rate index\n- Jobless Rate Survey" in message
    assert 'in the section "Labour market"' in message
    assert 'The sentence before it: "Wages grew."' in message
    assert '[doc 3, page 2]: the publication "Market Outlook 2025"' in message
    assert "From a result of the tool search_documents" in message
    assert "expect the jobless rate to fall" in message


async def test_the_query_and_plan_guard_follows_the_preparation_part(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch, target=GuardTarget.QUERY_AND_PLAN)

    await _check(guard, "Find the jobless rate.")

    [(system, _)] = model.messages
    assert _RULE.preparation_agent is not None
    assert _RULE.preparation_agent in system[1]
    assert "a research query and a research plan" in system[1]


async def test_a_rule_with_a_writer_part_only_instructs_the_query_and_plan_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = QualityRule(
        name="Wording", report_writer="Write the unemployment rate.", forbidden_phrases=["jobless"]
    )
    guard, model = _guard(monkeypatch, rules=(rule,), target=GuardTarget.QUERY_AND_PLAN)

    await _check(guard, "Find the jobless figures.")

    system, _ = model.messages[0]
    assert "Write the unemployment rate." in system[1]


async def test_a_long_source_value_is_not_a_name_the_sources_give(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)
    long_value = (
        "Economists at the bank expect the jobless rate to fall slowly over the next two years"
        " as hiring recovers"
    )
    sources = GuardSources(
        texts=[
            SourceText(
                origin="a tool result",
                text=f'{{"name": "Jobless rate, youth", "text": "{long_value}"}}',
            )
        ]
    )

    await _check(guard, "The jobless rate and the jobless rate, youth series fell.", sources)

    message = model.messages[0][1][1]
    assert '<names_in_sources>\n- "Jobless rate, youth"\n</names_in_sources>' in message


# --- which answers count --------------------------------------------------------------------------


async def test_a_rewording_that_changes_a_number_is_asked_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = iter(
        [
            ("reword", [], [], "The unemployment rate rose to 4.3%."),
            ("reword", [], [], "The unemployment rate rose to 4.2%."),
        ]
    )
    guard, model = _guard(monkeypatch, lambda part, message: next(answers))

    assert await _check(guard, "The jobless rate rose to 4.2%.") == (
        "The unemployment rate rose to 4.2%."
    )
    assert model.calls == 2
    assert "changes, adds, drops or moves a number" in model.messages[1][1][1]


async def test_a_rewording_that_drops_a_marker_twice_leaves_the_part_as_written(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    guard, model = _guard(
        monkeypatch, lambda part, message: ("reword", [], [], "The unemployment rate rose.")
    )
    caplog.set_level(logging.INFO, logger=guard_module.__name__)
    text = "The jobless rate rose [doc 3, page 2]."

    outcome = await guard.check([text], sources=GuardSources())

    assert outcome.texts == [text]
    assert outcome.unresolved == 1
    assert model.calls == 2
    warning = next(record for record in caplog.records if record.levelno == logging.WARNING)
    assert "unresolved=1" in warning.getMessage()
    assert all("jobless" not in record.getMessage() for record in caplog.records)


async def test_a_quotation_the_sources_hold_keeps_the_phrase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quotation = "the jobless rate is likely to fall"
    guard, _ = _guard(monkeypatch, lambda part, message: ("keep", [], [quotation], None))
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text=f"It says {quotation} in 2025.")]
    )
    text = f'The bulletin says: "{quotation}" [doc 3, page 2].'

    outcome = await guard.check([text], sources=sources)

    assert outcome.texts == [text]
    assert outcome.kept == 1


async def test_a_quotation_the_sources_do_not_hold_is_reworded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = iter(
        [
            ("keep", [], ["the jobless rate trends"], None),
            ("reword", [], [], "Analysts discuss the unemployment rate trends."),
        ]
    )
    guard, model = _guard(monkeypatch, lambda part, message: next(answers))

    delivered = await _check(guard, 'Analysts discuss "the jobless rate trends".')

    assert delivered == "Analysts discuss the unemployment rate trends."
    assert "outside a quotation" in model.messages[1][1][1]


async def test_source_words_without_quotation_marks_are_not_a_quotation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentence = "The jobless rate rose sharply in 2024"
    guard, _ = _guard(monkeypatch, lambda part, message: ("keep", [], [sentence], None))
    sources = GuardSources(texts=[SourceText(origin="a tool result", text=f"{sentence}.")])

    outcome = await guard.check([f"{sentence} [doc 3, page 2]."], sources=sources)

    assert outcome.unresolved == 1


async def test_the_phrase_alone_in_quotation_marks_is_not_a_quotation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(monkeypatch, lambda part, message: ("keep", [], ["jobless rate"], None))
    sources = GuardSources(texts=[SourceText(origin="a tool result", text="The jobless rate.")])

    outcome = await guard.check(['The so-called "jobless rate" rose.'], sources=sources)

    assert outcome.unresolved == 1


async def test_a_series_name_a_tool_result_writes_keeps_the_phrase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch, lambda part, message: ("keep", ["Youth jobless rate, total"], [], None)
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text='{"series": "Youth jobless rate, total"}')]
    )
    text = "The Youth jobless rate, total series rose to 11.0%."

    outcome = await guard.check([text], sources=sources)

    assert outcome.texts == [text]
    assert outcome.kept == 1


async def test_a_name_in_another_case_than_the_sources_write_it_is_not_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch, lambda part, message: ("keep", ["Youth Jobless Rate, Total"], [], None)
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text='{"series": "Youth jobless rate, total"}')]
    )

    outcome = await guard.check(
        ["The Youth Jobless Rate, Total series rose to 11.0%."], sources=sources
    )

    assert outcome.unresolved == 1


async def test_a_source_name_the_part_writes_in_another_case_takes_the_sources_spelling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(
        monkeypatch, lambda part, message: ("keep", ["Youth jobless rate, total"], [], None)
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text='{"series": "Youth jobless rate, total"}')]
    )

    outcome = await guard.check(
        ["The youth jobless rate, total series rose to 11.0%."], sources=sources
    )

    assert outcome.texts == ["The Youth jobless rate, total series rose to 11.0%."]
    assert outcome.reworded == 1
    assert model.calls == 1
    assert '<names_in_sources>\n- "Youth jobless rate, total"' in model.messages[0][1][1]


async def test_a_rewording_may_keep_a_source_name_and_reword_the_rest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch,
        lambda part, message: (
            "reword",
            ["Youth jobless rate, total"],
            [],
            "The unemployment rate and the Youth jobless rate, total series rose.",
        ),
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text="Youth jobless rate, total")]
    )

    delivered = await _check(
        guard, "The jobless rate and the Youth jobless rate, total series rose.", sources
    )

    assert delivered == "The unemployment rate and the Youth jobless rate, total series rose."


async def test_a_rewording_that_moves_a_number_is_not_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch,
        lambda part, message: ("reword", [], [], "The unemployment rate rose 2024% in 5."),
    )
    text = "The jobless rate rose 5% in 2024."

    outcome = await guard.check([text], sources=GuardSources())

    assert outcome.texts == [text]
    assert outcome.unresolved == 1


async def test_a_claimed_name_longer_than_a_name_is_not_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentence = (
        "in March the jobless rate rose again across most of the regions that the survey covers"
    )
    guard, _ = _guard(monkeypatch, lambda part, message: ("keep", [sentence], [], None))
    sources = GuardSources(texts=[SourceText(origin="a tool result", text=f"Overall, {sentence}.")])

    outcome = await guard.check([f"Overall, {sentence}."], sources=sources)

    assert outcome.unresolved == 1


async def test_a_rewording_that_changes_a_known_source_name_is_not_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = iter(
        [
            (
                "reword",
                [],
                [],
                "The Unemployment rate index shows that the unemployment rate rose.",
            ),
            ("reword", [], [], "The Jobless rate index shows that the unemployment rate rose."),
        ]
    )
    guard, model = _guard(monkeypatch, lambda part, message: next(answers))

    delivered = await _check(guard, "The Jobless rate index shows that the jobless rate rose.")

    assert delivered == "The Jobless rate index shows that the unemployment rate rose."
    assert "changes a source name" in model.messages[1][1][1]


async def test_the_sources_spelling_keeps_the_emphasis_inside_the_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch, lambda part, message: ("keep", ["Youth jobless rate, total"], [], None)
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text='{"series": "Youth jobless rate, total"}')]
    )

    delivered = await _check(guard, "The **youth jobless rate**, total series rose.", sources)

    assert delivered == "The **Youth jobless rate**, total series rose."


async def test_a_source_name_that_opens_a_sentence_keeps_the_capital_letter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch, lambda part, message: ("keep", ["youth jobless rate, total"], [], None)
    )
    sources = GuardSources(
        texts=[SourceText(origin="a tool result", text='{"series": "youth jobless rate, total"}')]
    )
    text = "Youth Jobless rate, total rose, and so did the Youth jobless rate, total for men."

    outcome = await guard.check([text], sources=sources)

    assert outcome.texts == [
        "Youth jobless rate, total rose, and so did the youth jobless rate, total for men."
    ]
    assert outcome.unresolved == 0


async def test_a_phrase_in_a_link_address_is_not_a_use(monkeypatch: pytest.MonkeyPatch) -> None:
    guard, model = _guard(monkeypatch)
    text = (
        "See [the page](https://example.org/jobless-rate/2024) and"
        " https://example.org/jobless-rate for more."
    )

    assert await _check(guard, text) == text
    assert model.calls == 0


async def test_a_rewording_that_changes_a_link_address_is_not_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, _ = _guard(
        monkeypatch,
        lambda part, message: (
            "reword",
            [],
            [],
            part.replace("jobless", "unemployment").replace("Jobless", "Unemployment"),
        ),
    )
    text = "The jobless rate is on [the page](https://example.org/jobless-rate/2024)."

    outcome = await guard.check([text], sources=GuardSources())

    assert outcome.texts == [text]
    assert outcome.unresolved == 1


async def test_a_failed_call_leaves_the_text_and_the_next_check_asks_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch, fail=TimeoutError())
    text = "The jobless rate rose."

    first = await guard.check([text], sources=GuardSources())
    await guard.check([text], sources=GuardSources())

    assert first.texts == [text]
    assert first.error == "TimeoutError"
    assert model.calls == 2


async def test_a_settled_part_is_remembered_within_the_turn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch)

    first = await _check(guard, "Find the jobless rate.")
    second = await _check(guard, "Find the jobless rate.")

    assert first == second == "Find the unemployment rate."
    assert model.calls == 1


async def test_a_guard_without_a_phrase_rule_returns_every_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = QualityRule(name="Wording", report_writer="Write it so.")
    guard, model = _guard(monkeypatch, rules=(rule,))

    assert not guard.active
    assert await _check(guard, "The jobless rate rose.") == "The jobless rate rose."
    assert model.calls == 0


async def test_one_call_carries_the_parts_of_several_texts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard, model = _guard(monkeypatch, target=GuardTarget.QUERY_AND_PLAN)

    outcome = await guard.check(
        ["Find the jobless rate.", "List the datasets.", "Compare the jobless rate by region."],
        sources=GuardSources(),
    )

    assert outcome.texts == [
        "Find the unemployment rate.",
        "List the datasets.",
        "Compare the unemployment rate by region.",
    ]
    assert model.calls == 1


# --- configuration --------------------------------------------------------------------------------


def _rule(**fields: object) -> QualityRule:
    return QualityRule.model_validate(
        {"name": "Wording", "report_writer": "Write it so.", **fields}
    )


def test_a_rule_sets_no_phrase_by_default() -> None:
    rule = _rule()

    assert rule.forbidden_phrases == []
    assert rule.allowed_names == []


@pytest.mark.parametrize("phrase", ["", "   ", " - "])
def test_a_phrase_without_a_word_is_rejected(phrase: str) -> None:
    with pytest.raises(ValidationError, match="at least one word"):
        _rule(forbidden_phrases=[phrase])


def test_a_phrase_given_twice_in_one_rule_is_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate forbidden phrase"):
        _rule(forbidden_phrases=["jobless rate", "Jobless-rate"])


def test_an_allowed_name_without_a_phrase_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Wage index"):
        _rule(forbidden_phrases=["jobless rate"], allowed_names=["Wage index"])


def test_allowed_names_without_phrases_are_rejected() -> None:
    with pytest.raises(ValidationError, match="allowed_names without forbidden_phrases"):
        _rule(allowed_names=["Jobless rate index"])


def test_phrases_without_a_part_that_says_what_to_write_are_rejected() -> None:
    with pytest.raises(ValidationError, match="without report_writer or preparation_agent"):
        QualityRule(
            name="Wording", report_review_blind="Check it.", forbidden_phrases=["jobless rate"]
        )


def test_two_client_rules_that_forbid_one_phrase_are_rejected() -> None:
    with pytest.raises(ValidationError, match="more than one client rule"):
        Prompts(
            client_name="ACME",
            agent_name="Agent",
            client_rules=[
                _rule(forbidden_phrases=["jobless rate"]),
                QualityRule(
                    name="Other", report_writer="Write it so.", forbidden_phrases=["Jobless Rate"]
                ),
            ],
        )
