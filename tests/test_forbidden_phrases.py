"""The channel's forbidden phrases: the app finds each one in a draft itself, and tells the writer
the list it checks against."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dial_deep_research.app.research.report_rules import (
    ReportForbiddenPhraseRule,
    build_report_rules,
    render_writer_instructions,
)
from dial_deep_research.app_properties import (
    ApplicationProperties,
    ForbiddenPhrase,
    ReportSection,
)
from tests.citation_fakes import no_lookups
from tests.test_app_properties import VALID_PROPERTIES

_PHRASE = ForbiddenPhrase(phrase="jobless rate", allowed_names=["Jobless rate index"])
_SECTIONS = [ReportSection(name="Overview", description="The short answer.", protected=True)]


def _violations(draft: str, *phrases: ForbiddenPhrase) -> list[str]:
    return ReportForbiddenPhraseRule(phrases=phrases or (_PHRASE,)).violations(draft)


def _rules(phrases: list[ForbiddenPhrase]) -> tuple:
    return build_report_rules(
        sections=_SECTIONS,
        max_words=2750,
        references_name="References",
        lookups=no_lookups(),
        forbidden_phrases=phrases,
    )


# --- the check ----------------------------------------------------------------------------------


def test_a_draft_without_the_phrase_passes() -> None:
    assert _violations("## Overview\n\nThe unemployment rate rose to 4.2%.\n") == []


@pytest.mark.parametrize(
    "line",
    [
        "The jobless rate rose to 4.2%.",
        "## Jobless Rate trends",
        "The JOBLESS RATE rose.",
        "The jobless-rate figures rose.",
        "| Region | Jobless rate | 4.2% |",
    ],
)
def test_the_phrase_is_found_in_any_case_and_with_a_hyphen(line: str) -> None:
    [violation] = _violations(f"## Overview\n\n{line}\n")
    assert 'the forbidden phrase "jobless rate" 1 time(s)' in violation
    assert f"- {line}" in violation


def test_the_phrase_is_found_across_a_line_break() -> None:
    [violation] = _violations("The jobless\nrate rose.")
    assert "1 time(s)" in violation


def test_a_longer_word_is_not_the_phrase() -> None:
    assert _violations("The jobless rates rose, and the joblessness rate too.") == []


def test_an_allowed_name_keeps_the_phrase() -> None:
    assert _violations("The Jobless rate index stands at 3.") == []


def test_the_phrase_beside_an_allowed_name_is_still_reported() -> None:
    [violation] = _violations("The jobless rate follows the Jobless rate index.")
    assert "1 time(s)" in violation


@pytest.mark.parametrize(
    "line",
    [
        'The bulletin says: "the jobless rate is likely to fall".',
        "The bulletin says: “the jobless rate is likely to fall”.",
    ],
)
def test_a_quotation_keeps_the_phrase(line: str) -> None:
    assert _violations(line) == []


def test_the_phrase_alone_in_quotation_marks_is_reported() -> None:
    [violation] = _violations('The so-called "jobless rate" rose.')
    assert "1 time(s)" in violation


def test_each_phrase_gives_one_violation_that_lists_each_line_once() -> None:
    draft = "The jobless rate rose; the jobless rate fell.\nWages rose.\nThe jobless rate held."
    [violation] = _violations(draft)
    assert "3 time(s)" in violation
    assert violation.count("- The jobless rate rose; the jobless rate fell.") == 1
    assert "- The jobless rate held." in violation
    assert "Wages rose." not in violation


def test_the_violation_says_what_keeps_the_phrase() -> None:
    [violation] = _violations("The jobless rate rose.")
    assert "change nothing else in them" in violation
    assert 'inside these names: "Jobless rate index".' in violation
    [plain] = _violations("The jobless rate rose.", ForbiddenPhrase(phrase="jobless rate"))
    assert "inside these names" not in plain
    assert "a quotation from a source in double quotation marks." in plain


def test_two_phrases_give_two_violations() -> None:
    violations = _violations(
        "The jobless rate rose and red tape grew.",
        _PHRASE,
        ForbiddenPhrase(phrase="red tape"),
    )
    assert len(violations) == 2


# --- what the writer is told, and when the rule exists -------------------------------------------


def test_the_writer_is_told_the_phrases_and_their_allowed_names() -> None:
    instructions = render_writer_instructions(_rules([_PHRASE]))
    assert "## Forbidden phrases" in instructions
    assert '- "jobless rate". It stays inside these names: "Jobless rate index"' in instructions
    assert "A quotation from a source, in double quotation marks, keeps the phrase" in instructions


def test_a_channel_without_forbidden_phrases_gets_no_rule() -> None:
    rules = _rules([])
    assert not any(isinstance(rule, ReportForbiddenPhraseRule) for rule in rules)
    assert "Forbidden phrases" not in render_writer_instructions(rules)


# --- the configuration ---------------------------------------------------------------------------


def _with_phrases(phrases: list[dict]) -> dict:
    return {**VALID_PROPERTIES, "forbidden_phrases": phrases}


def test_forbidden_phrases_default_to_empty() -> None:
    assert ApplicationProperties.model_validate(VALID_PROPERTIES).forbidden_phrases == []


def test_a_phrase_with_an_allowed_name_validates() -> None:
    properties = ApplicationProperties.model_validate(
        _with_phrases([{"phrase": "jobless rate", "allowed_names": ["Jobless-Rate index"]}])
    )
    [entry] = properties.forbidden_phrases
    assert entry.allowed_names == ["Jobless-Rate index"]


@pytest.mark.parametrize("phrase", ["", "   ", " - "])
def test_a_phrase_without_a_word_is_rejected(phrase: str) -> None:
    with pytest.raises(ValidationError, match="phrase"):
        ApplicationProperties.model_validate(_with_phrases([{"phrase": phrase}]))


def test_an_allowed_name_without_the_phrase_is_rejected() -> None:
    with pytest.raises(ValidationError, match="'Wage index' does not contain the phrase"):
        ApplicationProperties.model_validate(
            _with_phrases([{"phrase": "jobless rate", "allowed_names": ["Wage index"]}])
        )


def test_a_duplicate_phrase_is_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate forbidden phrase"):
        ApplicationProperties.model_validate(
            _with_phrases([{"phrase": "jobless rate"}, {"phrase": "Jobless-rate"}])
        )


def test_an_unknown_field_of_a_phrase_is_rejected() -> None:
    with pytest.raises(ValidationError, match="replacement"):
        ApplicationProperties.model_validate(
            _with_phrases([{"phrase": "jobless rate", "replacement": "unemployment rate"}])
        )
