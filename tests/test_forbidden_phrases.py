"""The forbidden-phrase replacement: which text is a candidate, which candidates stay, how a
candidate is replaced, and its log records and failures.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

from dial_deep_research.app import forbidden_phrases as module
from dial_deep_research.app.forbidden_phrases import Target, find_candidates, replace_in_texts
from dial_deep_research.app_properties import ForbiddenPhrase

_JOBLESS_RATE = ForbiddenPhrase(phrase="jobless rate", replacement="unemployment rate")
_PHRASES = [_JOBLESS_RATE]


def _replaced(text: str, phrases: list[ForbiddenPhrase] | None = None) -> str:
    [result] = replace_in_texts([text], phrases=phrases or _PHRASES, target=Target.QUERY)
    return result


def _report_replaced(text: str, *, glossary: bool = False) -> str:
    [result] = replace_in_texts([text], phrases=_PHRASES, target=Target.REPORT, glossary=glossary)
    return result


# --- Which text is a candidate ------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Jobless rate",
        "JOBLESS RATE",
        "jobless-rate",
        "jobless&nbsp;rate",
        "jobless rate",
        "jobless\trate",
        "jobless\nrate",
        "jobless – rate",
        "jobless­rate",
        "**jobless** rate",
        "_jobless rate_",
        "`jobless rate`",
        "~~jobless~~ rate",
    ],
)
def test_a_candidate_in_each_form(text: str) -> None:
    assert len(find_candidates(text, phrases=_PHRASES)) == 1


@pytest.mark.parametrize(
    "text",
    [
        "- jobless\n- rate",
        "1. jobless\n2. rate",
        "jobless\n> rate",
        "jobless\n# rate",
        "## Jobless\nrate data rose.",
        "| jobless |\n| rate |",
        "jobless\n\nrate",
        "jobless\n  \nrate",
        "jobless rates",
        "the joblessrate",
        "2020_jobless rate",
        "unjobless rate",
        "jobless/rate",
        "jobless. Rate",
        "[jobless](https://example.org) rate",
        "<b>jobless</b> rate",
    ],
)
def test_no_candidate(text: str) -> None:
    assert find_candidates(text, phrases=_PHRASES) == []
    assert _replaced(text) == text


def test_the_span_runs_from_the_first_letter_to_the_last() -> None:
    text = "See **jobless** rate."
    [candidate] = find_candidates(text, phrases=_PHRASES)

    assert text[candidate.start : candidate.end] == "jobless** rate"


def test_a_line_break_inside_a_paragraph_joins_the_words() -> None:
    assert _replaced("The jobless\nrate rose.") == "The unemployment rate rose."


def test_a_line_starting_with_emphasis_is_not_a_list_item() -> None:
    assert _replaced("The jobless\n**rate** rose.") == "The **unemployment rate** rose."


def test_every_repeat_is_a_candidate() -> None:
    text = "The jobless rate rose; the jobless rate of youth rose more."

    assert len(find_candidates(text, phrases=_PHRASES)) == 2
    assert _replaced(text) == (
        "The unemployment rate rose; the unemployment rate of youth rose more."
    )


def test_a_title_that_writes_the_phrase_is_a_candidate_too() -> None:
    assert _replaced("Market Outlook: Jobless Rate Edition") == (
        "Market Outlook: Unemployment Rate Edition"
    )


# --- Candidates that stay as written ------------------------------------------------------------


def test_a_dataset_name_is_replaced() -> None:
    assert _replaced("ACME Jobless Rate Survey") == "ACME Unemployment Rate Survey"


def test_a_link_address_stays() -> None:
    text = "[the release](https://example.org/jobless-rate-2026)"

    assert _replaced(text) == text


def test_a_link_label_is_replaced_and_its_address_stays() -> None:
    text = "[jobless rate](https://example.org/jobless-rate)"

    assert _replaced(text) == "[unemployment rate](https://example.org/jobless-rate)"


def test_a_bare_web_address_stays() -> None:
    text = "See https://example.org/jobless-rate for the jobless rate."

    assert _replaced(text) == ("See https://example.org/jobless-rate for the unemployment rate.")


def test_a_glossary_marker_stays_on_a_glossary_channel() -> None:
    text = "The jobless rate [glossary jobless rate] rose."

    assert _report_replaced(text, glossary=True) == (
        "The unemployment rate [glossary jobless rate] rose."
    )


def test_a_glossary_marker_is_text_on_a_channel_without_a_glossary() -> None:
    text = "The jobless rate [glossary jobless rate] rose."

    assert _report_replaced(text, glossary=False) == (
        "The unemployment rate [glossary unemployment rate] rose."
    )


def test_a_dataset_marker_stays() -> None:
    text = "The rate rose [dataset ACME:JOBLESS_RATE(1.0)]."
    phrases = [ForbiddenPhrase(phrase="jobless rate", replacement="unemployment rate")]
    # The URN's words are joined by an underscore, which is no separator, so it holds no candidate.
    assert find_candidates(text, phrases=phrases) == []
    hyphenated = "The rate rose [dataset ACME:JOBLESS-RATE(1.0)]."
    assert _replaced(hyphenated) == hyphenated


def test_a_quotation_is_replaced() -> None:
    assert _replaced('The minister said: "the jobless rate fell".') == (
        'The minister said: "the unemployment rate fell".'
    )


def test_a_cited_publication_title_is_replaced_and_its_marker_stays() -> None:
    text = "*ACME Jobless Rate Review 2025* [doc 3, page 1] covers ten countries."

    assert _report_replaced(text) == (
        "*ACME Unemployment Rate Review 2025* [doc 3, page 1] covers ten countries."
    )


# --- How a candidate is replaced ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("jobless rate", "unemployment rate"),
        ("Jobless rate", "Unemployment rate"),
        ("Jobless Rate", "Unemployment Rate"),
        ("JOBLESS RATE", "UNEMPLOYMENT RATE"),
        ("jobless Rate", "unemployment rate"),
        ("jobless-rate data", "unemployment-rate data"),
        ("Jobless–Rate", "Unemployment-Rate"),
        ("jobless - rate", "unemployment rate"),
        ("**jobless** rate", "**unemployment rate**"),
        ("jobless **rate**", "**unemployment rate**"),
        ("*jobless* *rate*", "*unemployment rate*"),
        ("jobless-**rate**", "**unemployment-rate**"),
        ("**jobless rate**", "**unemployment rate**"),
        ("_Jobless_ rate", "_Unemployment rate_"),
    ],
)
def test_the_replacement(text: str, expected: str) -> None:
    assert _replaced(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "The job**less** rate rose, and **this** stays.",
            "The unemployment rate rose, and **this** stays.",
        ),
        ("job*less* rate", "unemployment rate"),
    ],
)
def test_emphasis_on_a_part_of_a_word_is_dropped(text: str, expected: str) -> None:
    assert _replaced(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("job**less rate**", "**unemployment rate**"),
        ("**job**less rate", "**unemployment rate**"),
        ("**bold** then jobless **rate**", "**bold** then **unemployment rate**"),
        ("* job*less rate*", "* *unemployment rate*"),
    ],
)
def test_a_run_inside_a_word_faces_its_partner(text: str, expected: str) -> None:
    assert _replaced(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("* The *jobless* rate rose", "* The *unemployment rate* rose"),
        ("* The jobless *rate* rose", "* The *unemployment rate* rose"),
        ("2 * 3 and the *jobless* rate", "2 * 3 and the *unemployment rate*"),
        (
            "See [src](https://x.org/a_b.pdf): the _jobless_ rate rose",
            "See [src](https://x.org/a_b.pdf): the _unemployment rate_ rose",
        ),
        ("**_jobless_** rate", "**_unemployment rate_**"),
    ],
)
def test_literal_marks_on_the_line_do_not_change_the_emphasis(text: str, expected: str) -> None:
    assert _replaced(text) == expected


def test_a_code_fence_starts_a_block() -> None:
    text = "Text jobless\n```rate\ncode\n```"

    assert find_candidates(text, phrases=_PHRASES) == []


def test_a_replacement_with_an_acronym() -> None:
    phrases = [ForbiddenPhrase(phrase="jobless rate", replacement="ILO unemployment rate")]

    assert _replaced("Jobless rate and Jobless Rate", phrases) == (
        "ILO unemployment rate and ILO Unemployment Rate"
    )


def test_a_one_word_candidate_and_a_replacement_of_several_words() -> None:
    phrases = [ForbiddenPhrase(phrase="jobless", replacement="out of work")]

    assert _replaced("jobless people and JOBLESS FIGURES", phrases) == (
        "out of work people and OUT OF WORK FIGURES"
    )


def test_a_one_letter_capital_is_not_all_capitals() -> None:
    phrases = [ForbiddenPhrase(phrase="a", replacement="one item")]

    assert _replaced("A", phrases) == "One item"


def test_a_configured_hyphen_stays() -> None:
    phrases = [ForbiddenPhrase(phrase="jobless rate", replacement="labour-market slack")]

    assert _replaced("Jobless Rate", phrases) == "Labour-market Slack"


def test_the_rest_of_the_text_is_untouched() -> None:
    lines = [f"Line {number}: nothing to change." for number in range(20)]
    lines[11] = "Line 11: the jobless rate rose."
    text = "\n\n".join(lines)

    result = _replaced(text)

    assert result == text.replace("the jobless rate rose", "the unemployment rate rose")


def test_two_phrases() -> None:
    phrases = [
        _JOBLESS_RATE,
        ForbiddenPhrase(phrase="price surge", replacement="inflation"),
    ]

    assert _replaced("The jobless rate and the price surge.", phrases) == (
        "The unemployment rate and the inflation."
    )


# --- The replacement's log records and failures -------------------------------------------------


def test_one_record_per_text_with_counts_and_no_text(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=module.__name__)

    replace_in_texts(
        ["Find the jobless rate.", "Read [x](https://example.org/jobless-rate)."],
        phrases=_PHRASES,
        target=Target.PLAN,
    )

    [record] = caplog.records
    message = record.getMessage()
    assert record.levelno == logging.INFO
    assert "target=plan candidates=2 stayed=1 replaced=1" in message
    assert "jobless" not in message
    assert "unemployment" not in message


def test_no_record_for_a_text_without_a_candidate(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=module.__name__)

    replace_in_texts(["Nothing here."], phrases=_PHRASES, target=Target.QUERY)

    assert caplog.records == []


def test_a_channel_without_phrases_gets_the_text_unchanged() -> None:
    assert replace_in_texts(["The jobless rate."], phrases=[], target=Target.QUERY) == [
        "The jobless rate."
    ]


def test_an_error_leaves_the_text_as_given(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "find_candidates", broken)

    assert _replaced("The jobless rate.") == "The jobless rate."
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "target=query error=RuntimeError" in record.getMessage()


def test_an_error_in_the_report_leaves_the_draft_as_given(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(module, "apply_replacements", broken)

    assert _report_replaced("The jobless rate.") == "The jobless rate."
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "target=report error=RuntimeError" in record.getMessage()
