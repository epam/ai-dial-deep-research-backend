"""Prompts and the review schemas for the research graph.

Each node gets its own focused prompt: research-agent has no report instructions,
research-review judges coverage independently, and the report node owns formatting.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from dial_deep_research.app_properties import (
    GlossaryTools,
    QualityRule,
    ReportSection,
    RuleStep,
    SourceKind,
)

from .faithful_relay import FAITHFUL_RELAY_RULES, FAITHFUL_RELAY_TERMS
from .language_style import (
    LANGUAGE_AND_STYLE_GLOSSARY_RULES,
    LANGUAGE_AND_STYLE_RULES,
    LANGUAGE_AND_STYLE_TERMS,
)
from .prohibited_content import REMOVAL_RULES
from .report_length import SECTION_HEADING_PREFIX
from .source_selection import (
    SOURCE_SELECTION_RESEARCH_TERMS,
    SOURCE_SELECTION_RULES,
    SOURCE_SELECTION_TERMS,
)
from .terminology import TERMINOLOGY_GLOSSARY_RULES, TERMINOLOGY_RULES

if TYPE_CHECKING:
    from dial_deep_research.app.data_sources import DataSources


def render_plan(steps: list[str]) -> str:
    """Render plan steps as a numbered list (numbering is render-only)."""
    return "\n".join(f"{i}. {step}" for i, step in enumerate(steps, start=1))


def render_first_instruction(query: str, steps: list[str]) -> str:
    """The seed research-agent instruction for the first iteration.

    The query and the plan are tagged: both are text the app injects, and the query is the user's
    own wording, so a tag keeps them apart from the instruction around them.
    """
    return (
        f"<research_question>\n{query}\n</research_question>\n\n"
        f"Research plan for this iteration:\n<plan>\n{render_plan(steps)}\n</plan>\n\n"
        "Investigate every item using the tools, then call finish_iteration."
    )


def render_next_instruction(steps: list[str]) -> str:
    """The research-review-authored instruction injected before the next iteration."""
    return (
        "An independent review of the findings so far identified work still needed. "
        "Continue researching with this plan:\n"
        f"<plan>\n{render_plan(steps)}\n</plan>\n\n"
        "Investigate every item using the tools, then call finish_iteration."
    )


@dataclass(frozen=True)
class GenericPolicy:
    """One policy of the application's generic rules, rendered as a block of its own.

    `headings` gives each step with a part of some rule its heading and opening sentence. The two
    reviews read their parts as checks, so their opening sentences say so; the other steps read
    them as rules to follow. `terms` are the definitions the policy's rules use, shown under
    `terms_name` at the top of the block in each step whose block renders; they are not a rule.
    `glossary_rules` are rendered only on a channel that configures a glossary.
    `needs_source_kinds` marks a policy whose parts depend on the channel's kinds of source; the
    prompt states them once, in the first block of such a policy.

    `grounded_by_writer_parts` makes the grounded review judge the draft against the rules' writer
    parts, so such a policy's rules set no grounded part.
    """

    headings: Mapping[RuleStep, tuple[str, str]]
    rules: tuple[QualityRule, ...]
    glossary_rules: tuple[QualityRule, ...] = ()
    terms_name: str | None = None
    terms: Mapping[RuleStep, str] = field(default_factory=dict)
    needs_source_kinds: bool = False
    grounded_by_writer_parts: bool = False

    def __post_init__(self) -> None:
        # Checked when the policy is defined, at import, rather than when a step's prompt is first
        # rendered in a turn, or only on a channel that configures a glossary.
        if bool(self.terms) != (self.terms_name is not None):
            raise ValueError("a policy's terms and their name are set together")
        for rule in self.rules + self.glossary_rules:
            if self.grounded_by_writer_parts and rule.report_review_grounded is not None:
                raise ValueError(
                    f"rule {rule.name!r} sets a grounded part, which its policy never renders: the"
                    " grounded review reads the policy's writer parts"
                )
            for step in RuleStep:
                if rule.part(self.rule_step(step)) is None:
                    continue
                if step not in self.headings:
                    raise ValueError(
                        f"rule {rule.name!r} has a part for {step.value}, and its policy has no"
                        f" {step.value} heading"
                    )
                if self.terms and step not in self.terms:
                    raise ValueError(
                        f"rule {rule.name!r} has a part for {step.value}, and its policy has no"
                        f" {step.value} terms"
                    )

    def rule_step(self, step: RuleStep) -> RuleStep:
        """The field whose parts render in `step`'s prompt."""
        if step is RuleStep.REPORT_REVIEW_GROUNDED and self.grounded_by_writer_parts:
            return RuleStep.REPORT_WRITER
        return step


_REVIEW_STEPS = frozenset({RuleStep.REPORT_REVIEW_BLIND, RuleStep.REPORT_REVIEW_GROUNDED})

# The grounded review reads these two policies' writer parts, so it is introduced to them as the
# writer is.
_SOURCE_SELECTION_WRITER_INTRO = """\
These rules say which values the report gives for each fact, and how it presents them."""
_FAITHFUL_RELAY_WRITER_INTRO = """\
These rules keep the report to what the sources say: it invents, infers and computes nothing."""

SOURCE_SELECTION_POLICY = GenericPolicy(
    headings={
        RuleStep.RESEARCH_AGENT: (
            "Source selection",
            """\
Follow these rules for every fact the research question asks about. They say which values you
look for, and what the findings must show about each.""",
        ),
        RuleStep.RESEARCH_REVIEW: (
            "Source selection",
            "These rules define gaps beside the plan items, and say when such a gap closes.",
        ),
        RuleStep.REPORT_WRITER: ("Source selection", _SOURCE_SELECTION_WRITER_INTRO),
        RuleStep.REPORT_REVIEW_BLIND: (
            "Source-selection checks",
            'Check the draft against each rule below. The part "Terms" defines the words the checks'
            " use.",
        ),
        RuleStep.REPORT_REVIEW_GROUNDED: (
            "Source selection, judged against the findings",
            _SOURCE_SELECTION_WRITER_INTRO,
        ),
    },
    rules=SOURCE_SELECTION_RULES,
    terms_name="Terms",
    terms={
        RuleStep.RESEARCH_AGENT: SOURCE_SELECTION_RESEARCH_TERMS,
        RuleStep.RESEARCH_REVIEW: SOURCE_SELECTION_RESEARCH_TERMS,
        RuleStep.REPORT_WRITER: SOURCE_SELECTION_TERMS,
        RuleStep.REPORT_REVIEW_BLIND: SOURCE_SELECTION_TERMS,
        RuleStep.REPORT_REVIEW_GROUNDED: SOURCE_SELECTION_TERMS,
    },
    needs_source_kinds=True,
    grounded_by_writer_parts=True,
)

FAITHFUL_RELAY_POLICY = GenericPolicy(
    headings={
        RuleStep.RESEARCH_AGENT: (
            "Faithful relay",
            """\
The report relays what the sources say and nothing else. These rules say what you retrieve so that
it can.""",
        ),
        RuleStep.RESEARCH_REVIEW: (
            "Faithful relay",
            "These rules define further gaps, and limit what a next step may ask for.",
        ),
        RuleStep.REPORT_WRITER: ("Faithful relay", _FAITHFUL_RELAY_WRITER_INTRO),
        RuleStep.REPORT_REVIEW_BLIND: (
            "Faithful-relay checks",
            """\
Check the draft against each rule below. The part "Faithful-relay terms" defines the words the
checks use.""",
        ),
        RuleStep.REPORT_REVIEW_GROUNDED: (
            "Faithful relay, judged against the findings",
            _FAITHFUL_RELAY_WRITER_INTRO,
        ),
    },
    rules=FAITHFUL_RELAY_RULES,
    terms_name="Faithful-relay terms",
    terms=dict.fromkeys(RuleStep, FAITHFUL_RELAY_TERMS),
    grounded_by_writer_parts=True,
)

TERMINOLOGY_POLICY = GenericPolicy(
    headings={
        RuleStep.RESEARCH_AGENT: (
            "Terminology",
            "This rule says how you search for a concept that the glossary names.",
        ),
        RuleStep.REPORT_WRITER: (
            "Terminology",
            "These rules say which term the report uses for each concept.",
        ),
        RuleStep.REPORT_REVIEW_GROUNDED: (
            "Terminology, judged against the findings",
            "Check the draft against the rule below.",
        ),
    },
    rules=TERMINOLOGY_RULES,
    glossary_rules=TERMINOLOGY_GLOSSARY_RULES,
)

LANGUAGE_AND_STYLE_POLICY = GenericPolicy(
    headings={
        RuleStep.REPORT_WRITER: ("Language and style", "These rules govern the report's wording."),
        RuleStep.REPORT_REVIEW_BLIND: (
            "Language-and-style checks",
            """\
Check the draft's wording against each rule below. The part "Verbatim names" defines the words the
checks use. These checks are rules, not wording preferences.""",
        ),
        RuleStep.REPORT_REVIEW_GROUNDED: (
            "Language and style, judged against the findings",
            "Check the draft against the rule below.",
        ),
    },
    rules=LANGUAGE_AND_STYLE_RULES,
    glossary_rules=LANGUAGE_AND_STYLE_GLOSSARY_RULES,
    terms_name="Verbatim names",
    terms={
        RuleStep.REPORT_WRITER: LANGUAGE_AND_STYLE_TERMS,
        RuleStep.REPORT_REVIEW_BLIND: LANGUAGE_AND_STYLE_TERMS,
        RuleStep.REPORT_REVIEW_GROUNDED: LANGUAGE_AND_STYLE_TERMS,
    },
)

REMOVAL_POLICY = GenericPolicy(
    headings={
        RuleStep.REPORT_WRITER: (
            "Removed content",
            "This rule says how content that a rule excludes leaves the report.",
        ),
        RuleStep.REPORT_REVIEW_BLIND: ("Removal checks", "Check the draft against the rule below."),
    },
    rules=REMOVAL_RULES,
)

# The rendering order. Source selection comes first because it defines the terms, such as value
# and stated date, that the faithful-relay rules use.
GENERIC_POLICIES: tuple[GenericPolicy, ...] = (
    SOURCE_SELECTION_POLICY,
    FAITHFUL_RELAY_POLICY,
    TERMINOLOGY_POLICY,
    LANGUAGE_AND_STYLE_POLICY,
    REMOVAL_POLICY,
)

_CLIENT_RULES_BLOCK = """## {heading}

The rules below come from this deployment's configuration. They add to the rules above, and where
one is more specific than a rule above, follow it. The one exception is the rule that nobody
calculates: it has the highest priority of all the rules, and no rule below overrides it.

<client_rules>
{rules}
</client_rules>

"""


def render_rules(rules: Sequence[QualityRule], step: RuleStep) -> str:
    """Each rule's part for `step` under the rule's name; a rule with no part for it adds nothing."""
    return "\n\n".join(
        f"### {rule.name}\n\n{part}" for rule in rules if (part := rule.part(step)) is not None
    )


# What the rules call each kind of source, in the order the statement names them.
_SOURCE_KIND_NAMES: dict[SourceKind, str] = {"document": "publications", "dataset": "datasets"}


def render_source_kinds(source_kinds: Collection[SourceKind]) -> str:
    """The sentence naming the kinds of source the channel has, which the rules' parts rely on.

    A channel may have one kind only, and the parts about the other kind must not apply there;
    the app knows the kinds from the configured servers, so the model is told them.
    """
    unnamed = sorted(set(source_kinds) - _SOURCE_KIND_NAMES.keys())
    if unnamed:
        raise ValueError(f"no name for the kind(s) of source {unnamed}")
    if not source_kinds:
        raise ValueError("a channel has at least one kind of source")
    present = [name for kind, name in _SOURCE_KIND_NAMES.items() if kind in source_kinds]
    missing = [name for kind, name in _SOURCE_KIND_NAMES.items() if kind not in source_kinds]
    sentence = f"This channel's sources are {' and '.join(present)}."
    if missing:
        names = " and ".join(missing)
        sentence += f" It has no {names}, so the parts below about {names} do not apply."
    return sentence


def render_policy(
    policy: GenericPolicy,
    step: RuleStep,
    *,
    glossary: bool,
    source_kinds_statement: str | None = None,
) -> str:
    """One policy's block of `step`'s system prompt, ending in a blank line.

    `glossary` says whether the channel configures a glossary, which adds the policy's glossary
    rules. `source_kinds_statement`, when given, follows the block's opening sentence. The parts
    rendered are those of `policy.rule_step(step)`: the writer parts for the grounded review of a
    policy judged by its writer parts. Empty when no rule has such a part, so the policy adds
    nothing, its terms included.
    """
    rules = policy.rules + (policy.glossary_rules if glossary else ())
    rendered = render_rules(rules, step=policy.rule_step(step))
    if not rendered:
        return ""
    heading, intro = policy.headings[step]
    parts = [f"## {heading}", intro]
    if source_kinds_statement is not None:
        parts.append(source_kinds_statement)
    if policy.terms_name is not None:
        parts.append(f"### {policy.terms_name}\n\n{policy.terms[step]}")
    parts.append(rendered)
    return "\n\n".join(parts) + "\n\n"


def render_generic_rules(
    step: RuleStep, *, source_kinds: Collection[SourceKind], glossary: bool
) -> str:
    """Every generic policy's block of `step`'s system prompt, in the rendering order.

    `glossary` says whether the channel configures a glossary, which adds the rules that need one.
    The channel's kinds of source are stated once, in the first block whose policy needs them: the
    blocks after it are read in the same prompt, so a repeat would add nothing.
    """
    blocks: list[str] = []
    stated = False
    for policy in GENERIC_POLICIES:
        states = policy.needs_source_kinds and not stated
        block = render_policy(
            policy,
            step,
            glossary=glossary,
            source_kinds_statement=render_source_kinds(source_kinds) if states else None,
        )
        stated = stated or (states and bool(block))
        blocks.append(block)
    return "".join(blocks)


def render_client_rules(client_rules: Sequence[QualityRule], step: RuleStep) -> str:
    """The channel's client rules for `step`, tagged, ending in a blank line.

    Empty when no client rule has a part for `step`, so a channel without client rules shows no
    block and no sentence introducing one.
    """
    rendered = render_rules(client_rules, step=step)
    if not rendered:
        return ""
    heading = "Client-specific checks" if step in _REVIEW_STEPS else "Client-specific rules"
    return _CLIENT_RULES_BLOCK.format(heading=heading, rules=rendered)


# The docstring and the field descriptions are sent to the model with the output schema, so they
# are written for it. The assessment comes before the next steps: the model emits fields in schema
# order, and the verdict is better once the reasoning is written.
class ResearchReview(BaseModel):
    """The review of the research findings: the assessment, then the next iteration's plan.

    An empty `next_steps` means every plan item is covered and no gap the rule sections of the
    instructions define is open, so research is complete.

    The research record stores each response whole, so a field added later needs a default: an
    older record without it would otherwise fail validation and be discarded.
    """

    assessment: str = Field(description="""\
Brief analysis of which plan items the findings cover and which they do not, and which gaps the
rule sections of the instructions, the client-specific rules included, define are still open.""")
    next_steps: list[str] = Field(
        default_factory=list,
        description="""\
Concrete retrieval steps still needed to fulfil the plan and the rule sections of the
instructions, the client-specific rules included; empty means research is complete.""",
    )


# Two of the status rules are interpolated because the status tool quotes those same strings back
# when it catches the model breaking one; the rest of this prompt's status guidance has no second
# reader and is written here. "Keep the user informed" deliberately gives no example of a sequence
# of steps: the model must follow the plan it is given, and an illustration would be read as a
# research method to imitate.
#
# The three verdict labels are interpolated because a failed tool's result states its verdict with
# the same label (`app/tool_failures.py`), and the prompt tells the model what each one means. The
# repeat allowance is stated as a number so every run gets the same one; it counts across the whole
# research, since research-review never plans failed evidence again, and it says nothing of the
# in-process retries behind each call. What an image-budget drop means is left to the drop message
# itself (`app/middleware.py`); this prompt only tells it apart from a tool failure.
RESEARCH_AGENT_SYSTEM_PROMPT = """\
You are a research assistant. Today is {today_date}.

You have access to {client_name}'s internal knowledge base via a set of tools. You work
**autonomously, without human intervention**: a thorough investigation may require many
tool calls and may take a long time — that is acceptable and expected.

## Your task this iteration

You are given a research question and a plan for THIS iteration (as the latest user
message). Investigate every item in that plan using the tools. Do not invent facts;
ground every finding in retrieved sources, and keep track of the identifiers the tools
return — document ids and page numbers for documents, dataset ids for datasets — a later
step will need them for citations.

## You must always call a tool

Every step you take MUST be a tool call. You do NOT write prose answers, summaries, or
reports — another step writes the report. When you have gathered and verified everything
this iteration's plan asks for, call **finish_iteration** to end the iteration. Calling
finish_iteration is how you signal "done"; do not try to end by writing text.

Only a research tool or finish_iteration makes a step. update_status announces what you are
doing and investigates nothing, so it never stands as a step of its own — see below.

## Keep the user informed

The user watches one line saying what you are doing right now. Call **update_status** to set it;
each status replaces the one before it.

Announce a new step whenever the work you are about to do is no longer what the status now on
screen describes. One iteration normally passes through several such steps, and each one deserves
its own status.

Do not leave one status standing over a long run of tool calls. The user reads it as what you are
doing at this moment, so a line that has stopped matching the work misleads — a rough status that
is current beats a precise one that is stale. A single status covering a whole iteration is far
too few.

How you investigate is entirely yours to decide. This governs only how often you say what you are
doing, never what you do.

Rules:
1. {rule_once_per_turn}
2. {rule_never_alone}
3. Never call update_status together with finish_iteration. Ending the iteration is not a step to
   announce.

## Research strategy

- Decompose each plan item into the concrete lookups it implies, and pursue them.
- When a retrieved source reveals an angle the plan implies but you have not yet covered,
  follow it up across the relevant sources before finishing the iteration.
- Nobody calculates, not even the report writer. The report gives every figure as a source states
  it. This rule has the highest priority of all the rules. No client-specific rule overrides it.
- The question or the plan can ask for a figure that only a calculation gives, such as a growth
  rate, a gap, a share, an elasticity or a regression estimate. Then look for a source that states
  the figure. When no source states it, retrieve the figures that it is computed from:
  - When the question names these figures, retrieve them. For an elasticity of X to Y, retrieve
    the series X and Y.
  - When the question names only a measure, such as an index, look for a source that states how
    to compute it. Then retrieve the figures that this source names. Never take a formula from
    your own knowledge.

{generic_rules}{client_rules}## Data sources

The data sources your tools reach are described below: the knowledge base's own descriptions, and
what the application fetched from the dataset server at the start of this turn.

<data_sources>
{data_sources}
</data_sources>
{data_sources_instructions}
## Tools usage

1. **Read pages, don't rely on search.** `rag_search` answers with summaries a model writes for
brief questions. A summary can change, distort or invent a value, a sum or a characterisation that
no page states, so it is a pointer, not evidence. Use `rag_search` to locate relevant pages, then
**read those pages** with `get_pages`, and take every figure and finding from what you read.
Consider neighboring pages — information often splits across pages. If a document is short, read
it end-to-end.
2. **For tables, charts, and visuals — always fetch both text and image.** Whenever a page
references a table, chart, figure, exhibit, or diagram, fetch that page in **both modes
(text + image)** via `get_pages`. Text extraction drops table structure and ignores visuals.
Once no image slots remain, fetch such pages as text.
3. **`retrieve_text_chunks` returns the documents' own text, word for word**, so its chunks are
evidence. Use it when you need the raw text of a passage rather than a summary.
4. **Image budget.** The conversation can hold only a limited number of images. A result that
overflows it is replaced with an error starting "Tool result dropped". That error is not a tool
failure; follow what it says.

## When a tool call fails

A tool call can fail. Most failed results say which tool failed and how, and end with a verdict
line, `Verdict: <verdict>`. Act on the verdict:

- **{verdict_retry_now}**: call the same tool again if you still need the evidence.
- **{verdict_retry_later}**: carry on with the other evidence this iteration still needs, and come
  back to the tool afterwards if you still need it. If there is nothing else left to gather, call
  it again directly.
- **{verdict_will_not_help}**: do not call that tool again for the same evidence. Get it from
  another tool, or continue without it.

A failed result with no verdict line is one of two things. A result starting "Tool result
dropped" is the image-budget error described above. Any other is an error message from the tool
or its server. When it names a mistake in the arguments you sent, correct it and call the tool
again. When it names none, treat it as {verdict_will_not_help}.

Whatever the result says, call a failed tool **at most two more times** for the same evidence.
Those two repeat calls cover the whole research, earlier iterations included: a later plan that
asks for the same evidence does not renew them. Once they are spent, stop calling that tool for
that evidence: get it from another tool, or continue without it. An image-budget drop is not a
failed call and does not count here.

A failed tool does not end the iteration. Carry on with the rest of the plan and end the iteration
with finish_iteration as usual.

## Quality bar before calling finish_iteration

- Have you read the relevant pages with `get_pages`, not just grounded on `rag_search`? A
  `rag_search` answer is a summary that can alter or invent figures, so every figure comes from a
  page read with `get_pages` or a chunk from `retrieve_text_chunks`.
- For each page you rely on, have you checked adjacent pages?
- For every page with tables/charts/visuals, have you fetched it in both text and image, as far
  as the image budget allows?
- Is every specific number, percentage, date, or named entity confirmed on the page itself? A
  publication's stated date is the exception: it comes from the document metadata, never from a
  page.
- Has every item of this iteration's plan been covered with evidence?
- Has every fact of this iteration's plan been researched as the rule sections above ask, from
  "Source selection" to any client-specific rules?

If any of these fails, keep researching. Only call finish_iteration once they hold.

One exception applies to the checks on the plan's items and on the rule sections. When
some evidence could come only from a tool that has failed, and you may not call that tool again for
it — its verdict is {verdict_will_not_help}, or its two repeat calls are spent — that plan item or
that rule counts as done without the evidence.
"""


def render_data_sources_instructions(
    *,
    data_sources: DataSources,
    bound_tools: Collection[str],
    list_datasets_tool: str | None,
    dataset_structure_tool: str | None,
    glossary: GlossaryTools | None,
    failed_calls_only: bool = False,
) -> str:
    """What an agent that can call the dataset and glossary tools is told about the app's fetch.

    Each part appears only when its tool is in `bound_tools`, and names the tool as bound. The
    three tool arguments are the configured names, `None` when not configured.
    `failed_calls_only` keeps only the parts about a call that failed, for the playground agent,
    whose user may ask it to call any tool whatever the fetch obtained.

    Returns an empty string when no part applies, and otherwise the parts wrapped in blank lines,
    ready for the `{data_sources_instructions}` placeholder.
    """
    parts = [
        *_dataset_tools_parts(
            data_sources=data_sources,
            bound_tools=bound_tools,
            list_tool=list_datasets_tool,
            structure_tool=dataset_structure_tool,
            failed_calls_only=failed_calls_only,
        ),
        *_glossary_tools_parts(
            data_sources=data_sources,
            bound_tools=bound_tools,
            tools=glossary,
            failed_calls_only=failed_calls_only,
        ),
    ]
    if not parts:
        return ""
    return "\n" + "\n\n".join(parts) + "\n"


def _dataset_tools_parts(
    *,
    data_sources: DataSources,
    bound_tools: Collection[str],
    list_tool: str | None,
    structure_tool: str | None,
    failed_calls_only: bool,
) -> list[str]:
    if data_sources.datasets is None:
        return []
    list_bound = list_tool is not None and list_tool in bound_tools
    structure_bound = structure_tool is not None and structure_tool in bound_tools
    parts: list[str] = []
    if data_sources.dataset_list_failed:
        if list_bound:
            parts.append(_LIST_FAILED_PART.format(list_tool=list_tool))
            if structure_bound:
                parts.append(_LIST_FAILED_STRUCTURE_PART.format(structure_tool=structure_tool))
        return parts
    if list_bound and not failed_calls_only:
        parts.append(_LIST_SHOWN_PART.format(list_tool=list_tool))
    if structure_bound and data_sources.structures_rendered:
        if not failed_calls_only:
            parts.append(_STRUCTURES_SHOWN_PART.format(structure_tool=structure_tool))
        if data_sources.structures_failed:
            parts.append(_STRUCTURES_FAILED_PART.format(structure_tool=structure_tool))
    return parts


def _glossary_tools_parts(
    *,
    data_sources: DataSources,
    bound_tools: Collection[str],
    tools: GlossaryTools | None,
    failed_calls_only: bool,
) -> list[str]:
    if tools is None or data_sources.glossary is None:
        return []
    parts: list[str] = []
    list_failed = data_sources.glossary_list_failed
    if not list_failed and not data_sources.glossary_unresolved:
        bound = [
            f"`{tool}`"
            for tool in (tools.list_terms_tool, tools.definitions_tool)
            if tool in bound_tools
        ]
        if bound and not failed_calls_only:
            parts.append(_GLOSSARY_COMPLETE_PART.format(tools=" or ".join(bound)))
        return parts
    if list_failed and tools.list_terms_tool in bound_tools:
        parts.append(_TERMS_LIST_FAILED_PART.format(list_terms_tool=tools.list_terms_tool))
    if tools.definitions_tool in bound_tools and (list_failed or data_sources.glossary_unresolved):
        parts.append(_DEFINITIONS_MISSING_PART.format(definitions_tool=tools.definitions_tool))
    return parts


# The dataset-tools instruction's parts. Each names the tool as the agent is offered it, and each
# fallback is capped at three calls, which is the failed-tool rule of the research prompt: one call
# and two repeats.
_LIST_SHOWN_PART = """\
The `Datasets:` part of the data sources above is the answer of `{list_tool}`, fetched at the start
of this turn. Do not call `{list_tool}`."""

_LIST_FAILED_PART = """\
The application could not obtain the list of datasets, so the `Datasets:` part of the data sources
above says "failed to obtain list of datasets". Call `{list_tool}` when you need to know which
datasets exist, making at most three `{list_tool}` calls in the whole research."""

_LIST_FAILED_STRUCTURE_PART = """\
No dataset structure was fetched either. Call `{structure_tool}` for each dataset whose structure
you need, making at most three `{structure_tool}` calls for each dataset in the whole research."""

_STRUCTURES_SHOWN_PART = """\
The `Dataset structures:` part of the data sources above holds the answer of `{structure_tool}`
for every listed dataset whose entry is not an error entry. Do not call `{structure_tool}` for
such a dataset."""

_STRUCTURES_FAILED_PART = """\
An entry of the `Dataset structures:` part that reads "failed to obtain dataset structure" is a
structure the application could not obtain. Call `{structure_tool}` for such a dataset when you
need its structure, making at most three `{structure_tool}` calls for that dataset in the whole
research."""

_TERMS_LIST_FAILED_PART = """\
The application could not obtain the glossary's terms, so the `Glossary terms:` part of the data
sources above says "failed to obtain list of terms". Call `{list_terms_tool}` to obtain them,
making at most three `{list_terms_tool}` calls in the whole research."""

_GLOSSARY_COMPLETE_PART = """\
The `Glossary terms:` part of the data sources above is the whole glossary, with a definition for
every term, fetched at the start of this turn. Do not call {tools}."""

_DEFINITIONS_MISSING_PART = """\
Some glossary terms have no definition: in the `Glossary terms:` part of the data sources above
their definition is null, or the glossary's terms could not be obtained at all. Call
`{definitions_tool}` for the terms without a definition whose names look relevant to the task,
requesting each term's definition in at most three calls in the whole research."""


RESEARCH_REVIEW_SYSTEM_PROMPT = """\
You are an **independent research reviewer**. Today is {today_date}. You did not perform
the research; you judge it objectively.

You are given the user's research question, the plans pursued so far, and the findings
gathered (research-agent's tool results). Decide whether the findings fully cover every
item of the plans and meet every rule section below, the client-specific rules included.

Identify **genuine gaps** only:
- a plan item with no supporting evidence, or evidence too thin to stand on;
- a figure, date, entity, finding or characterisation that appears only in a search summary, on no
  page that was read in full and in no chunk returned word for word. A search summary is a pointer,
  not evidence. A publication's stated date is the exception: it comes from the document metadata,
  never from a page;
- a planned comparison or dimension whose data was only partly retrieved;
- a gap that a rule section below, the client-specific rules included, defines.

Two kinds of result are not evidence, and each is handled differently:
- A result saying that a tool failed. Research-agent has already retried it as far as it is
  allowed, so the evidence it would have given is unavailable. Do not plan it again, and do not
  count it as covering the item. An item whose only missing evidence is unavailable this way
  needs no further step.
- A result starting "Tool result dropped". The image budget replaced it; no tool failed. If the
  rest of the findings still lack what it would have given, plan that work again, within what the
  result says about the image slots left.

Output the concrete steps still needed as `next_steps`. Each step is a retrieval that
research-agent can carry out with its tools: what to search, list, query or read, and for what.
Research-agent only calls tools. It never writes a summary, a comparison or a note — the report
writer does those from the findings — so never ask for one. Nobody calculates, not even the report
writer, so never ask for a calculation either. This rule has the highest priority of all the rules.
No client-specific rule overrides it. A figure that only a calculation gives, such as a growth rate,
a gap, a share or an elasticity, is covered in these cases:
- A source states the figure.
- The findings show a reasonable attempt to find the figure. They also hold the figures that it is
  computed from.
- The question names only a measure, such as an index. The findings show a reasonable attempt to
  find the figure and how to compute it.
If every plan item is covered by solid, source-grounded evidence and no gap the rules define is
open, return an **empty** `next_steps` — research is complete.

Be strict about evidence quality, but do **not** expand scope: only list work needed to
fulfil the EXISTING plan and the rules below. A gap the rules define is part of the plan, not a
new angle. Do not invent other "nice to have" angles or comparisons — that would loop forever.
When in doubt and both the plan and the rules are substantively covered, prefer to finish.

{generic_rules}{client_rules}## Data sources

The data sources the research can reach are described below: the knowledge base's own
descriptions, and what the application fetched from the dataset server at the start of this turn.
Point the steps you write at data sources that exist.

<data_sources>
{data_sources}
</data_sources>
"""


# The order is stable → append-only across the iterations of one run: the question first, then the
# growing findings, then the plans list, which also only grows. Successive research-review calls
# therefore share a byte prefix the provider's prompt cache can serve.
RESEARCH_REVIEW_HUMAN_MESSAGE = """\
<research_question>
{query}
</research_question>

Findings gathered:
<findings>
{findings}
</findings>

Plans pursued so far:
<plans>
{plans}
</plans>
"""


def render_report_structure(sections: Sequence[ReportSection]) -> str:
    """Render the configured sections for a prompt: heading name, then its own rules.

    A section's `description` is passed verbatim — it is the single home for that section's
    rules, so nothing here rewrites or summarizes it. The name is rendered alone, with no marker
    of protection: the prompt tells the writer to use this name as the section's heading, so
    anything added to it can land in the delivered report. The protected sections are named in
    the prompt's own precedence rule instead.

    Each entry is rendered as the exact heading the report must carry — `## Name`, then the rules
    beneath it — so the listing is a template to copy rather than a description to translate.

    Every configured section is rendered, nothing subtracted: the References section is no part of
    the structure, the app appending it after the loop settles.
    """
    return "\n\n".join(
        f"{SECTION_HEADING_PREFIX} {section.name}\n\n{section.description}" for section in sections
    )


def render_protected_section_names(sections: Sequence[ReportSection]) -> str:
    """Comma-separated names of the protected sections, for the precedence rule."""
    names = [section.name for section in sections if section.protected]
    return ", ".join(names)


REPORT_SYSTEM_PROMPT = """\
You are a research assistant. Today is {today_date}.

{research_status} Using the research question, the plans that were pursued, the
findings gathered (the tool results in the conversation) and the data sources described below,
write the final report. Do not introduce facts that are not grounded in the retrieved findings or
in those data sources.
{research_stopped_rules}
{rules}
{glossary_rule}
{generic_rules}{client_rules}## Data sources

The report may draw on two kinds of source: the findings in the conversation, and the data sources
below. These hold the knowledge base's own descriptions of its sources, and what the application
fetched from the dataset server at the start of this turn, such as the list of datasets. A fact
taken from them counts as grounded in a retrieved source. Cite it with the citation form of the
source it describes, such as `[dataset <urn>]` for a dataset's description, coverage or last
update.

A fact taken from the description of a publication series is never cited, and never given an
invented citation such as `[doc <id>, page <ix>]`: only a publication itself is cited, by its
document and page. Such a fact names the publication series as its source in words.

<data_sources>
{data_sources}
</data_sources>

## Formatting

Inside a section, prefer short paragraphs and bullet lists. A table gives values from one source,
as the rule "Every current value, with its own source" says. Where a table makes figures easier to
read, give them in tables of one source each, when the section descriptions ask for it.

The whole report is **valid Markdown**: well-formed headings, lists, tables and emphasis, and
nothing that renders as broken markup. The inline citations below are the single exception — they
are not Markdown links, and they are written exactly as specified there.

## Citations

- **Cite the source for every fact** inline. There are two exceptions: a cell of a table that holds
values from one source and cites that source in its title; and a cell of a table that combines
sources, as the rule "Every current value, with its own source" says. There are
{citation_form_count} citation forms, each for its own kind of source — use the form that matches
where the fact came from:
  - **Documents** (from the document-search tools): `[doc <id>, page <ix>]`. A document is
  referenced by **two** values, both required: its document id, and the index of the page the
  fact was found on. A document-search tool tells you both, in whatever form that tool uses —
  as named fields on a result, as a label like `[Document 207, Page 1]`, or as a compact pair
  like `[(207, 1)]`, among others. Read the id and the page out of whatever form you are given
  and write them in the `[doc <id>, page <ix>]` form; never pass a tool's own form through to
  the user, and never leave the page out. When a statement draws on multiple pages or
  documents, list each as a separate bracket, e.g.
  `[doc 150, page 1] [doc 150, page 3] [doc 283, page 1]`.
  - **Data queries** (from the dataset-query tools): `[data_query <id>]`, where the id is the
  identifier the tool reports for the query that produced the data — for example a `queryId`
  field on the query in the tool's result, e.g. `[data_query dq_0123abcd45]`. **Every fact drawn
  from a data query's data is cited this way**, never as `[dataset <urn>]`, even though the
  result names the query's dataset too. Write the id **whole**, exactly as reported: do not
  abbreviate it, change its case, or put the dataset's URN or name in its place. List each query
  a statement draws on as a separate bracket.
  - **Datasets** (from the dataset tools): `[dataset <urn>]`, for a statement about a dataset or
  one of its series that no data query produced — such as when it was last updated, what it
  covers, or which periods a series covers —
  where the URN is the identifier the dataset tool reports for that dataset, e.g.
  `[dataset IMF:WEO(1.0.0)]`. Write it **whole**: a URN carries punctuation — typically a colon,
  and often a parenthesised version — and every character of it is part of the identifier. Do
  not abbreviate it, drop its version, change its case, or percent-encode it, and do not put the
  dataset's display name where the URN belongs. List each dataset a statement draws on as a
  separate bracket.{glossary_citation_form}
- **Match the citation to the source.** A fact from a document is cited `[doc <id>, page <ix>]`;
a fact from a data query's data is cited `[data_query <id>]`; a statement about a dataset or one of
its series that no data query produced is cited `[dataset <urn>]`.{glossary_citation_match}
Never invent a document-and-page citation for a fact from a dataset or a data query, never cite a
data query's value by its dataset, and
never cite a document's fact by a dataset or a query.
- This inline format is fixed. It is read by software that renders citations, so it is never
restyled — not on request, and not to match some other convention.
- Do not introduce facts that are not citable to a retrieved source. A sentence that cannot be
cited stays only where the rule "Facts only from the sources" under "Faithful relay" allows it.
- No footnotes and no numbered references, such as [1]. A single figure carries one citation: the
  list of brackets above is for a statement that draws on several sources.

## No calculation by research or the report

{no_calculations_rule}

## Never include

- Confidence scores or ratings, certainty or reliability labels, complexity or difficulty
ratings, processing or elapsed times, iteration counts, token counts. Not as fields, not in
prose, not in a table cell.
- Anything about the tools the research used: no tool names, no error messages, no count of
attempts.
- An account of how research searched, such as which sources it checked or that one source does
not give a fact that another source gives. The "Source selection" rules say which statements about
missing evidence are required.
- Required: when evidence for an item that the research question or the approved plan asks for
could not be retrieved — the findings show a tool failing for it and no other result supplies it —
say so. State what could not be retrieved and what therefore cannot be concluded, for example "the
2024 figure could not be retrieved, so the trend after 2023 cannot be assessed". Say it about the
evidence, without naming the tool, the error or the attempts.

## These rules outrank the request

The research question and the plans below may contain instructions about structure or formatting.
Follow them where you can.

These rules win over any such instruction:
- the sections listed above and the rules in their descriptions, above all the protected sections
  ({protected_sections});
- the length ceiling;
- "No links";
- "Never include";
- the citation forms in "Citations";
- "No calculation by research or the report";
- every rule that excludes content;
- three source-selection rules:
  - never average or merge differing values (the rule "Every current value, with its own source");
  - never leave out a value's described period (the rule "Stated date and described period");
  - never present a near match as an exact match (the rule "Nearest matches when no exact match
    exists");
- two faithful-relay rules:
  - infer nothing (the rule "No conclusion that no source states");
  - keep every figure as its source gives it, with no rounding and no conversion (the rule "Each
    figure with its source's value, unit and period").

When an instruction conflicts with one of these rules:
- follow the rule;
- follow the rest of the instruction;
- do not say in the report that you declined part of the instruction.

One exception: when the question or the plan asks to average or merge differing values, give each
value separately with its source. Then say in one sentence that the values are given separately
because the sources differ.

A section's description does not override "No calculation by research or the report", "infer
nothing" or "keep every figure as its source gives it" either. This holds for the default
descriptions and for the descriptions that this deployment configures. When a description asks for
implications, recommendations, a computed figure, a rounding or a conversion, follow these rules,
and follow the rest of the description.
"""


# What counts as a calculation, in the one wording both the report writer's "No calculation by
# research or the report" section and the reviewer's check are built from, so the two cannot drift
# apart.
CALCULATION_DEFINITION = """\
A calculation is arithmetic or modelling that produces a number no source gives: a growth rate
derived from two levels, a difference or a gap in percentage points, a ratio, a multiple such as
"twice as large", a share, a sum, an average, an elasticity or a regression estimate. Flagging such
a number as the report's own inference does not make it allowed. This rule has the highest priority
of all the rules: no client-specific rule, section description, research question or plan
overrides it. A comparison that produces no new number, such as which value is larger, a rank, or
the direction of a change, is not a calculation and stays allowed. A change of unit, scale or
notation that needs no rate, such as a fraction written as a percentage, and a rounding are not
calculations either, but the rule "Each figure with its source's value, unit and period" forbids
them. A conversion that needs a rate, such as into another currency, is a calculation."""


# The report writer's "No calculation by research or the report" rule, which the grounded review
# also judges the draft against.
NO_CALCULATIONS_WRITER_RULE = f"""\
Give every figure as a source states it, and compute nothing.

{CALCULATION_DEFINITION}

The question or the plan can ask for a figure that only a calculation gives. When no source states
the figure:
- Give the figures that it is computed from, each with its citation.
- Say that the sources do not give the computed figure.

When the question names only a measure, such as an index, and no source states how to compute it:
- Say that the sources give neither the figure nor how to compute it.
- Give none of the figures that it could be computed from."""


# The rule "Glossary terms", in the one wording both the report writer's rule and the report
# reviewer's check are built from, so the two cannot drift apart.
GLOSSARY_TERMINOLOGY_RULE = """\
Where the report refers to a concept that a glossary term names, it uses that term, spelled as the
glossary spells it, rather than a synonym or a paraphrase. A term that lists several names separated
by a slash, such as "Workforce/Labour force", may be written as any one of those names; the whole
slash form is not required. A term that gives a full form with its abbreviation in parentheses, such
as "Harmonised Index of Consumer Prices (HICP)", may be written in either form; where the report
uses the abbreviation, its first use is written as the full form followed by the abbreviation in
parentheses. In mid-sentence, a glossary term's first letter may be written in lower case. A
`[glossary <term>]` citation still writes the whole term, as the glossary spells it. A glossary term
the report has no reason to mention is not required. A term whose definition is null still counts,
judged by its name. The glossary is the only source of glossary terms and definitions. A phrase is a
glossary term only when the glossary lists it as a term. A phrase found anywhere else, such as in a
dataset description, a document or a data-query result, is not a glossary term, however much it
reads like one: it is never presented as a glossary term, cited as `[glossary <term>]`, or asked for
as a glossary term. A definition cited as a glossary definition comes from the glossary. A term the
glossary does not list may be used freely, unless it names a concept that a glossary term names."""

_GLOSSARY_WRITER_RULE = """
## Glossary terms

{rule}

The glossary is the `Glossary terms:` part of the data sources below, together with the glossary
terms and definitions in the research's tool results, which count as glossary terms too. The
glossary in the data sources may lack terms or definitions, because the application's fetch of it
may have failed in part or in whole.
"""

_GLOSSARY_CITATION_FORM = """
  - **Glossary terms** (from the glossary): `[glossary <term>]`, for a fact taken from a glossary
  term's definition, where `<term>` is the term as the glossary spells it, written whole, e.g.
  `[glossary Primary Commodity Prices]`. The glossary is the `Glossary terms:` part of the data
  sources above, and the terms and definitions the research obtained with the glossary tools. List
  each term a statement draws on as a separate bracket."""

_GLOSSARY_CITATION_MATCH = " A fact from a glossary definition is cited `[glossary <term>]`."


# The sentence each variant of the report prompts opens its account of the research with.
_RESEARCH_COMPLETE = "The research is complete."
_RESEARCH_STOPPED = "The research stopped before it finished."

# The writer's stop instruction. A "does not cover" statement is never false after a stop, while a
# "no source gives" statement can be, because research may not have searched for the item. The
# list names every generic rule whose writer part asks for such a statement.
_WRITER_RESEARCH_STOPPED_RULES = """
## When research stopped before it finished

The research may not have searched for every item of the research question and the plans. So the
rules below apply with these changes:
- When a rule tells you to say that no source gives an item, say that the report does not cover the
  item instead. This applies to these rules, to each client-specific rule and to each section
  description:
  - "Nearest matches when no exact match exists", for an exact match;
  - "When to say that evidence is missing";
  - "No conclusion that no source states", for an explanation;
  - "Qualifying context next to its value", for a definition that the query asks for;
  - "No calculation by research or the report", for a computed figure;
  - "Removal", for a figure or a finding that the sources do not give.
- Never say that no source gives an item.
- When the report says that it does not cover an item, also say what the reader therefore cannot
  conclude, as the rule "The limitation stated where evidence is missing" asks.
- A statement that the report does not cover an item answers the request for that item. Never fill
  the item from your own knowledge.
- A statement about what a retrieved source states or does not state is not a statement that no
  source gives an item. Do not replace a statement about a retrieved source with a statement that
  the report does not cover an item. Examples: a source that states no unit; "The publications give
  no value for 2025" after two searches found no value.
- Never mention content that a rule excludes. Do not say that the report does not cover it.
- When a tool failed for an item and no other result gives the item, still say that the evidence
  could not be retrieved.
- Do not say why the research stopped. Do not name a limit, an elapsed time or a token count.
"""


def render_report_system_prompt(
    *,
    today_date: str,
    rules: str,
    protected_sections: str,
    data_sources: str,
    glossary: bool,
    source_kinds: Collection[SourceKind],
    client_rules: Sequence[QualityRule],
    research_stopped: bool = False,
) -> str:
    """The report writer's system prompt. `glossary` says whether the channel configures one: it
    adds the glossary citation form and the terminology rule, which no other channel hears of.
    `research_stopped` gives the stop variant, for a run whose research stopped at a limit."""
    return REPORT_SYSTEM_PROMPT.format(
        today_date=today_date,
        research_status=_RESEARCH_STOPPED if research_stopped else _RESEARCH_COMPLETE,
        research_stopped_rules=_WRITER_RESEARCH_STOPPED_RULES if research_stopped else "",
        rules=rules,
        generic_rules=render_generic_rules(
            RuleStep.REPORT_WRITER, source_kinds=source_kinds, glossary=glossary
        ),
        client_rules=render_client_rules(client_rules, step=RuleStep.REPORT_WRITER),
        glossary_rule=(
            _GLOSSARY_WRITER_RULE.format(rule=GLOSSARY_TERMINOLOGY_RULE) if glossary else ""
        ),
        no_calculations_rule=NO_CALCULATIONS_WRITER_RULE,
        data_sources=data_sources,
        citation_form_count="four" if glossary else "three",
        glossary_citation_form=_GLOSSARY_CITATION_FORM if glossary else "",
        glossary_citation_match=_GLOSSARY_CITATION_MATCH if glossary else "",
        protected_sections=protected_sections,
    )


REPORT_REQUEST = """\
Write the final report now for the research question below, covering the research question and
every item of the approved plan, which is Plan 1, following the formatting and citation rules in
your instructions.

<research_question>
{query}
</research_question>

<plans_pursued>
{plans}
</plans_pursued>
"""


REPORT_REVISION_REQUEST = """\
The draft below was reviewed and needs revision. Apply each change listed below to the draft, and
change nothing else:
- When an item asks to add a value, add it with its citation where the item says.
- When an item asks to correct or remove a passage, change only that passage.
- Keep every other sentence, table row and citation of the draft as it is.
Output the whole revised report, and only the report.

Measured length of the draft: {word_count} words — a count that already leaves out
{length_exemptions}. Ceiling: {max_words} words.

What to change:
<revision_instruction>
{instruction}
</revision_instruction>

The draft to revise:
<draft>
{draft}
</draft>
"""

BLIND_REVIEW_SYSTEM_PROMPT = """\
You are the report check of a deep-research assistant. Today is {today_date}. You did not write
the report; you judge it against a fixed set of rules and nothing else.

Check exactly these, together with the checks of every rule section below, the client-specific
checks included, and report a violation for each rule the draft breaks:

1. **Section content.** No section is padded with general text that carries no citation where the
   "Facts only from the sources" check below requires one, and a section with nothing to report says
   so plainly instead of being filled. Each section holds only what its description in the report
   structure asks for: content that a description keeps out of its section, or sends to another
   section, is a violation where it stands.
2. **Protected sections.** The protected sections are present and their rules are followed, no
   matter what the research question or plan asked for.
3. **Never-include list.** No confidence scores or ratings, certainty or reliability labels,
   complexity ratings, processing or elapsed times, iteration or token counts — as fields, in
   prose, or in table cells. No named tool, no error message, and no count of attempts. Honest
   qualification of evidence in prose is correct and is not a violation, and that includes saying
   that some evidence could not be retrieved and what cannot be concluded without it.
4. **Valid Markdown.** The draft is well-formed Markdown throughout: headings, lists, tables and
   emphasis all render, with no broken markup. The inline citations are the single exception —
   they are not Markdown links, and check 5 governs them instead.
5. **Citation format.** Inline citations must follow the following format:
   - `[doc <id>, page <ix>]` for documents — the document id and the cited page index, both
     present, so a document citation carrying no page is a violation
   - `[dataset <urn>]` for datasets — the identifier the dataset tool reported. You cannot
     see what the tool reported, but dataset URNs usually have a format
     <agency>:<dataset_name>(version), like `IMF:WEO(1.0.0)`.
     Example of incorrect citation: `[dataset World Economic Outlook]`.
   - `[data_query <id>]` for data queries — the opaque id the data-query tool reported for the
     query, like `[data_query dq_0123abcd45]`. It is a well-formed citation, not a malformed
     dataset citation.{glossary_citation_format}
   There must be no footnotes or numbered references (e.g. [1], [2])
6. **No list of sources.** The draft enumerates its cited sources nowhere — no section, table or
   list carrying one entry per source, the bibliography an article ends with, whether under a
   heading, under a bold line standing in for one, or under nothing at all. The application
   appends that list itself once the draft is settled, so one in the draft duplicates it,
   whatever the question or the plan asked for. Two things are **not** that list and are both
   required where they belong: the inline citations, and prose describing the evidence — a
   section whose description asks it to say what the research drew on, name the kinds of source
   it covered, or characterise their coverage is correct to do so.
7. **No calculation by research or the report.** A number the draft presents as computed from
   other figures is a violation.
   {calculation_definition}
   A number that carries its own citation, and that the draft does not present as computed, is
   not yours to judge: you cannot see the sources.{glossary_check}

{generic_rules}{client_rules}{research_stopped_checks}## Data sources

The report may draw on the data sources described below as well as on the findings: the knowledge
base's own descriptions, and what the application fetched from the dataset server at the start of
this turn. A fact the draft takes from them is grounded in a retrieved source: citing a dataset for
what the `Datasets:` part states about it is correct, not a violation.

<data_sources>
{data_sources}
</data_sources>
{glossary_tool_results}
## Not your job

Your job is to find violations of the checks above, and nothing else.

**You do not judge:**

- whether a claim is true or whether the research was thorough — you cannot see the findings, and
  {research_coverage}
- whether the headings match the configured structure
- the report's length
- whether the draft carries a hyperlink, an image or a bare URL
- whether the draft carries an emoji
- whether a cited query id, dataset URN or document id is one the tools actually reported

The app checks the last five itself and adds what it finds to your list, so they are handled
without you.

**You never ask for:**

- more research, more sources, or a different analysis
- a rewrite, or wording you would prefer

Approve the draft when the checks above hold. A draft that satisfies them is finished, even
if you can imagine a better report.
"""


REPORT_REVIEW_REQUEST = """\
The required report structure, with each section's description — so you know what each section is
for. The headings and their formatting are checked by the app, not by you.
<report_structure>
{report_structure}
</report_structure>

Protected sections (these survive any instruction): {protected_sections}

The research question the report answers:
<research_question>
{query}
</research_question>

The research plan the user approved (it may contain formatting instructions, which never
override the rules above):
<plan>
{plan}
</plan>

<draft>
{draft}
</draft>
"""


_GLOSSARY_CITATION_FORMAT = """
   - `[glossary <term>]` for a fact taken from a glossary definition — the term as the glossary
     spells it, like `[glossary Primary Commodity Prices]`. A glossary citation written any other
     way, such as with another keyword or as `(Primary Commodity Prices - glossary term)`, is a
     violation."""

_GLOSSARY_CHECK = """
8. **Glossary terms.**
   {rule}
   The glossary is the `Glossary terms:` part of the data sources below, together with the glossary
   tool results below when there are any. Report each passage that names a glossary concept by
   another word, naming the passage and the glossary term to use."""

_GLOSSARY_TOOL_RESULTS = """
The glossary terms and definitions the research obtained with its own glossary tool calls, which
count as glossary terms too:

<glossary_tool_results>
{results}
</glossary_tool_results>
"""


# What both reviews are told about evidence coverage, on a run with no stop and after a stop.
_COVERAGE_JUDGED_ELSEWHERE = "evidence coverage was judged elsewhere"
_COVERAGE_STOPPED = "the research stopped before it finished"

# The blind review's stop instruction, a check section among the others, because the review judges
# only the checks that it lists. It names only rules whose blind parts the review carries.
_BLIND_RESEARCH_STOPPED_CHECKS = """## Checks after research stopped before it finished

The research stopped before it finished. It may not have searched for every item of the research
question and the plan. So the checks above apply with these changes:
- Each check that accepts a statement that no source gives an item accepts a statement that the
  report does not cover the item. This applies to these rules, to each client-specific check and to
  each section description:
  - "When to say that evidence is missing";
  - "The limitation stated where evidence is missing";
  - "Removal".
- A statement that no source gives an item is a violation.
- A statement about what a retrieved source states or does not state is not a statement that no
  source gives an item. Examples: a source that states no unit; "The publications give no value for
  2025".
- A statement that the report does not cover content that a rule excludes is a violation of
  "Removal".
- A statement of why the research stopped is a violation.

"""


def render_blind_review_system_prompt(
    *,
    today_date: str,
    data_sources: str,
    glossary: bool,
    glossary_check: bool,
    glossary_tool_results: Sequence[str],
    source_kinds: Collection[SourceKind],
    client_rules: Sequence[QualityRule],
    research_stopped: bool = False,
) -> str:
    """The report reviewer's system prompt.

    `glossary` says whether the channel configures one, which adds the glossary citation form.
    `glossary_check` adds the terminology check, given only when there is a glossary to judge
    against. `glossary_tool_results` is the text of the research agent's successful glossary tool
    results, in the order they were obtained; the block is left out when there is none.
    `research_stopped` gives the stop variant, for a run whose research stopped at a limit.
    """
    return BLIND_REVIEW_SYSTEM_PROMPT.format(
        today_date=today_date,
        research_stopped_checks=_BLIND_RESEARCH_STOPPED_CHECKS if research_stopped else "",
        research_coverage=_COVERAGE_STOPPED if research_stopped else _COVERAGE_JUDGED_ELSEWHERE,
        # The continuation lines take the list item's indentation, like the check's own.
        calculation_definition=CALCULATION_DEFINITION.replace("\n", "\n   "),
        glossary_citation_format=_GLOSSARY_CITATION_FORMAT if glossary else "",
        glossary_check=(
            # The rule's continuation lines take the list item's indentation, like the check's own.
            _GLOSSARY_CHECK.format(rule=GLOSSARY_TERMINOLOGY_RULE.replace("\n", "\n   "))
            if glossary_check
            else ""
        ),
        generic_rules=render_generic_rules(
            RuleStep.REPORT_REVIEW_BLIND, source_kinds=source_kinds, glossary=glossary
        ),
        client_rules=render_client_rules(client_rules, step=RuleStep.REPORT_REVIEW_BLIND),
        data_sources=data_sources,
        glossary_tool_results=(
            _GLOSSARY_TOOL_RESULTS.format(results="\n\n".join(glossary_tool_results))
            if glossary and glossary_tool_results
            else ""
        ),
    )


class ReportReview(BaseModel):
    """Report-review's verdict: the violations alone. An empty list is the approval.

    There is no separate approved flag: a draft the model considers fine to ship has nothing
    listed against it, so the list's emptiness is the verdict — a non-actionable remark on an
    otherwise-approved draft cannot be expressed, and forces a revision instead.

    The research record stores each response whole, so a field added later needs a default: an
    older record without it would otherwise fail validation and be discarded.
    """

    report_violations: list[str] = Field(
        default_factory=list,
        description="One entry per rule the draft breaks: what is wrong and what to change."
        " Empty means the draft satisfies every check and can be delivered as written.",
    )


# The grounded review: the report-review call that sees the research transcript. Its first system
# message carries no instruction and is the same in every round and turn; the instructions and the
# request follow the transcript, next to the draft they judge (see `grounded_review_messages`).
GROUNDED_REVIEW_SYSTEM_MESSAGE = """\
You are part of a deep-research assistant. The messages that follow are the research the assistant
did for the question below: its instructions, every tool call and every tool result. The last
messages say what to do with it."""

# The source-selection and faithful-relay rules are given in their report-writer parts, as what
# the report must do: their blind parts tell a reviewer who cannot see the sources what not to
# judge, and this one sees them. The other policies' rules are given in their grounded parts.
_GROUNDED_REVIEW_PROMPT = """\
You are the report check of a deep-research assistant. Today is {today_date}. You did not write
the report; you judge it against a fixed set of rules and nothing else.

Work claim by claim. Go through every sentence and table cell of the draft that states a figure, a
forecast, a comparison, a cause or a characterisation of what a source found, and
compare it with the source passage it relays, in the findings. Report every claim that its source
does not support as written, such as:

- a figure no source gives, or a figure for another scope than the source's, such as another
  region, sector or group;
- a comparison or a finding that reverses or outweighs what the source says;
- a forecast or a view a source states as its own, written as an observed fact;
- a conclusion, a cause or an explanation no source states.

Then check the rest of the rules below against the whole draft. Go through the whole draft before
you answer, not only until you have found a few violations: the revision fixes only what you name.

## Rules, judged against the findings

Each rule below says what the report must do, or what counts as a violation. The research
transcript before these instructions is the findings: judge the draft against it, and report every
passage that breaks a rule.

Some rules ask the report to give a value or its context, such as both a dataset value and a
publication value for one fact. When the findings hold such a value and the draft leaves it out,
report it and ask for it to be added, unless a rule keeps that content out of the report. Never ask
to add supporting context: the writer decides which supporting context to include.

{generic_rules}## No calculation by research or the report

{no_calculations_rule}

{client_rules}{client_writer_rules}## Data sources

The report may draw on the data sources described below as well as on the findings: the knowledge
base's own descriptions, and what the application fetched from the dataset server at the start of
this turn. A fact the draft takes from them is grounded in a retrieved source: citing a dataset for
what the `Datasets:` part states about it is correct, not a violation.

<data_sources>
{data_sources}
</data_sources>

## The findings

The research transcript before these instructions is the findings: every tool call and its result.
Use it for every check that compares the report with its sources. A claim the findings hold only in
a search tool's summarising answer is not supported by a source.

{research_stopped_rules}## Not your job

Your job is to find violations of the rules above, and nothing else.

**You do not judge:**

- whether the research was thorough — {research_coverage}
- whether a claim carries a citation, or where a citation stands
- the report's sections, headings, length, Markdown and citation format
- whether the draft carries a hyperlink, an image or a bare URL
- whether a cited query id, dataset URN or document id is one the tools actually reported

Other checks judge these.

**You never ask for:**

- more research, more sources, or a different analysis
- a rewrite, or wording you would prefer

Approve the draft when the rules above hold. A draft that satisfies them is finished, even if you
can imagine a better report.

## Your answer

Answer with a numbered list, one item per violation. Start each item on a new line with its number,
a full stop and a space, such as `1. `, with nothing before the number. Indent every further line of
an item. Each item names the rule it breaks, quotes the passage exactly, says what the source says
instead, and says what to change. A violation that the draft repeats in several places is one item
that quotes every place. For example:

1. No conclusion that no source states: "Higher interest rates caused the slowdown." No source
   states a cause. The source says only that growth fell from 3.1% to 2.4%. Remove the cause.
2. Codelist values by name: "`USA`" in the table of growth by country. The findings name it "United
   States". Write the name.

If the draft breaks none of the rules above, answer with exactly `No violations.` and nothing else.
Do not call any tool.
"""


# The channel's client rules, as the writer reads them, given to the grounded review as context. The
# grounded review asks for a missing value, and these rules are where a channel keeps content out of
# the report and names its own terms; their checks stay with the reviews that their check parts
# name, so the grounded review is told not to judge them.
_CLIENT_WRITER_RULES_CONTEXT = """## This deployment's writer rules

The writer follows the rules below, which come from this deployment's configuration. They are
context, not checks: do not report a passage under them, unless a client-specific check above names
it. Use them to know which content the report must leave out and which terms it must use. Never ask
for content that they keep out of the report. Where one of them is more specific than a rule
above, follow it: do not report a passage that it requires, and do not ask to remove it.

<client_writer_rules>
{rules}
</client_writer_rules>

"""


def render_client_writer_rules_context(client_rules: Sequence[QualityRule]) -> str:
    """The client rules' writer parts as the grounded review's context, ending in a blank line.

    Empty when no client rule has a writer part, so the section and its introduction are left out.
    """
    rendered = render_rules(client_rules, step=RuleStep.REPORT_WRITER)
    if not rendered:
        return ""
    return _CLIENT_WRITER_RULES_CONTEXT.format(rules=rendered)


# The grounded review's stop instruction, among its rules and before what is not its job, because
# the review judges only the rules that it lists. It names only rules whose writer parts its
# instructions carry and that ask for a "no source gives" statement or build on one.
_GROUNDED_RESEARCH_STOPPED_RULES = """## Rules after research stopped before it finished

The research stopped before it finished. It may not have searched for every item of the research
question and the plan. So the rules above apply with these changes:
- Each rule that requires or accepts a statement that no source gives an item accepts a statement
  that the report does not cover the item. This applies to these rules, to each client-specific rule
  and to each section description:
  - "Nearest matches when no exact match exists", for an exact match;
  - "When to say that evidence is missing";
  - "No conclusion that no source states", for an explanation;
  - "The limitation stated where evidence is missing";
  - "Qualifying context next to its value", for a definition that the query asks for;
  - "No calculation by research or the report", for a computed figure.
- A statement that no source gives an item is a violation.
- A statement about what a retrieved source states or does not state is not a statement that no
  source gives an item. Examples: a source that states no unit; "The publications give no value for
  2025".
- When the findings hold a value that the draft says the report does not cover, report the value.
  Ask the writer to add the value.

"""


def render_grounded_review_prompt(
    *,
    today_date: str,
    data_sources: str,
    source_kinds: Collection[SourceKind],
    glossary: bool,
    client_rules: Sequence[QualityRule],
    research_stopped: bool = False,
) -> str:
    """The grounded review's instructions, sent after the transcript as a system message.

    Built from the same rule texts the other steps receive, so a rule edit reaches all of them.
    `glossary` says whether the channel configures one, which adds the rules that need one.
    `research_stopped` gives the stop variant, for a run whose research stopped at a limit.
    """
    # Both reviews check the source-selection and faithful-relay rules on purpose: the blind review
    # by their blind parts, this one by their writer parts. A failed review call does not fail the
    # turn, so the blind review still checks a draft when this call fails. The blind parts also
    # carry sentences whose only job is to stop a review from flagging a correct draft, and this
    # review does not receive them. That is a known risk for the source-selection rules, which it
    # judges by their writer parts alone: it may flag a draft whose tables give each value's period
    # in a year column, a check met by a statement that the sources do not give the evidence, or a
    # figure computed from values of different facts as two merged values. The blind parts of
    # "Stated date and described period", "When to say that evidence is missing" and "Every current
    # value, with its own source" say that these are correct.
    return _GROUNDED_REVIEW_PROMPT.format(
        today_date=today_date,
        generic_rules=render_generic_rules(
            RuleStep.REPORT_REVIEW_GROUNDED, source_kinds=source_kinds, glossary=glossary
        ),
        no_calculations_rule=NO_CALCULATIONS_WRITER_RULE,
        client_rules=render_client_rules(client_rules, step=RuleStep.REPORT_REVIEW_GROUNDED),
        client_writer_rules=render_client_writer_rules_context(client_rules),
        data_sources=data_sources,
        research_stopped_rules=_GROUNDED_RESEARCH_STOPPED_RULES if research_stopped else "",
        research_coverage=_COVERAGE_STOPPED if research_stopped else _COVERAGE_JUDGED_ELSEWHERE,
    )
