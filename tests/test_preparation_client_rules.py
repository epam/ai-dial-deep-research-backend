"""A channel's client rules reach the preparation agent through their preparation-agent parts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dial_deep_research.app.data_sources import DataSources
from dial_deep_research.app.preparation import prompts as prep_prompts
from dial_deep_research.app.research.prompts import GenericPolicy
from dial_deep_research.app_properties import ApplicationProperties, QualityRule, RuleStep
from tests.test_app_properties import _with_client_rules

_TEXT = "Publications: the quarterly economic bulletin."

_PREFERRED_TERM = QualityRule(
    name="Preferred term",
    preparation_agent='Write "unemployment rate" wherever you would write "jobless rate".',
    report_writer="Writer part of the preferred term.",
)


def _prompt(client_rules: list[QualityRule]) -> str:
    return prep_prompts.render_prep_agent_system(
        agent_name="ACME",
        today_date="2026-10-28",
        data_sources=DataSources(text=_TEXT),
        client_rules=client_rules,
    )


def test_the_preparation_agent_gets_the_preparation_part_before_the_data_sources() -> None:
    prompt = _prompt([_PREFERRED_TERM])
    block = (
        "<client_rules>\n### Preferred term\n\n"
        'Write "unemployment rate" wherever you would write "jobless rate".\n</client_rules>'
    )
    assert block in prompt
    assert "Writer part of the preferred term." not in prompt
    assert (
        prompt.index("## Conversation style")
        < prompt.index("## Client-specific rules")
        < prompt.index("## Data sources available to research")
    )


def test_no_preparation_part_gives_no_block() -> None:
    rules = [QualityRule(name="Writer only", report_writer="Do it.")]
    assert _prompt(rules) == _prompt([])
    assert "<client_rules>" not in _prompt(rules)
    assert "Client-specific rules" not in _prompt(rules)


def test_no_client_rule_overrides_the_plans_no_calculation_rule() -> None:
    prompt = " ".join(_prompt([_PREFERRED_TERM]).split())
    assert (
        "The one exception is the rule that the plan never asks for a calculation: no rule below"
        " overrides it." in prompt
    )


def test_the_client_rules_apply_to_the_recorded_query_and_plan() -> None:
    # Without this sentence, the agent can follow a wording rule in the plan but copy the user's
    # own words into a query restated from a short first message.
    prompt = " ".join(_prompt([_PREFERRED_TERM]).split())
    assert (
        "Apply them to the query and the plan you record with your tools, as well as to your"
        " messages." in prompt
    )


def test_a_generic_rule_with_a_preparation_part_is_rejected() -> None:
    with pytest.raises(ValueError, match="'Preferred term' sets a preparation_agent part"):
        GenericPolicy(
            headings={RuleStep.REPORT_WRITER: ("Writing", "Write so.")},
            rules=(_PREFERRED_TERM,),
        )


def test_a_client_rule_with_only_a_preparation_part_validates() -> None:
    properties = ApplicationProperties.model_validate(
        _with_client_rules([{"name": "Preferred term", "preparation_agent": "Do this."}])
    )
    (rule,) = properties.prompts.client_rules
    assert rule.preparation_agent == "Do this."
    assert rule.part(RuleStep.PREPARATION_AGENT) == "Do this."


def test_a_blank_preparation_part_is_rejected() -> None:
    with pytest.raises(ValidationError, match="preparation_agent"):
        ApplicationProperties.model_validate(
            _with_client_rules([{"name": "Preferred term", "preparation_agent": "  "}])
        )
