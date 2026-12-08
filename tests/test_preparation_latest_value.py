"""The preparation agent's prompt plans the newest value of an indicator as its latest actual
value, because the last observation of a series can be a forecast."""

from __future__ import annotations

from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.preparation import prompts as prep_prompts

_TEXT = "Publications: the quarterly economic bulletin."


def _rendered_prompt() -> str:
    prompt = prep_prompts.render_prep_agent_system(
        agent_name="ACME",
        today_date="2026-10-28",
        data_sources=DataSources(text=_TEXT),
        client_rules=[],
    )
    return " ".join(prompt.split())


def test_the_newest_value_in_any_words_is_planned_as_the_latest_actual_value() -> None:
    prompt = _rendered_prompt()
    assert (
        "When the query asks for the newest value of an indicator, in any words, the plan item"
        " asks for its latest actual value." in prompt
    )
    assert "The last observation of a series can be a forecast." in prompt


def test_the_word_actual_is_not_a_qualifier_in_the_plan_item_for_the_newest_value() -> None:
    prompt = _rendered_prompt()
    assert "do not add a qualifier or a condition to it" in prompt
    assert 'The word "actual" in this plan item is not a qualifier.' in prompt
