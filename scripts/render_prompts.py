#!/usr/bin/env python3
"""Render every LLM prompt of the Deep Research app as the model receives it.

For each production LLM call, the script writes one Markdown file: the system prompt, the fixed
messages the call sends, the tools bound to it and the fixed tool responses it can receive, its
structured-output schema, and a size table. `index.md` lists the size totals of every call. Every
text comes from the app's own render functions and constants. The list of calls and of tool
responses is kept by hand in this script. A runtime value is a `{{NAME}}` placeholder, unless
`--value NAME=PATH` gives it from a file.

A render from a client's properties is client data, so `--out` must be outside the git checkout.

    PYTHONPATH=src python scripts/render_prompts.py --out "$TMPDIR/prompts"
    PYTHONPATH=src python scripts/render_prompts.py --properties applications.json \\
        --deployment deep-research-acme --value query=query.txt --out "$TMPDIR/prompts"
"""

from __future__ import annotations

import os

# The settings need a DIAL URL when the app modules are imported. The script calls no server.
os.environ.setdefault("DIAL_URL", "http://localhost:8080")

import argparse  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
from collections.abc import Sequence  # noqa: E402
from datetime import date  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage  # noqa: E402
from langchain_core.tools import BaseTool  # noqa: E402
from langchain_core.utils.function_calling import convert_to_openai_tool  # noqa: E402
from langchain_mcp_adapters.client import MultiServerMCPClient  # noqa: E402
from openai.lib._parsing._completions import type_to_response_format_param  # noqa: E402
from pydantic import BaseModel, Field, field_validator  # noqa: E402

from dial_deep_research.app import data_sources as sources  # noqa: E402
from dial_deep_research.app.document_stats import DocumentStatsFetch  # noqa: E402
from dial_deep_research.app.glossary import GlossaryFetch  # noqa: E402
from dial_deep_research.app.history import CrossTurnPrepState, Plan  # noqa: E402
from dial_deep_research.app.middleware import ImageBudgetMiddleware  # noqa: E402
from dial_deep_research.app.preparation import prompts as prep  # noqa: E402
from dial_deep_research.app.preparation.tools import PrepTools, _numbered  # noqa: E402
from dial_deep_research.app.research import prompts as research  # noqa: E402
from dial_deep_research.app.research.citation_lookups import CitationLookups  # noqa: E402
from dial_deep_research.app.research.data_queries import DataQueryStore  # noqa: E402
from dial_deep_research.app.research.nodes import (  # noqa: E402
    _render_plans,
    grounded_review_messages,
    render_research_agent_system_prompt,
    render_research_review_system_prompt,
)
from dial_deep_research.app.research.report_length import (  # noqa: E402
    LENGTH_EXEMPTIONS,
    count_report_words,
)
from dial_deep_research.app.research.report_rules import (  # noqa: E402
    build_report_rules,
    render_writer_instructions,
)
from dial_deep_research.app.research.state import (  # noqa: E402
    ResearchState,
    build_initial_state,
)
from dial_deep_research.app.research.tools import (  # noqa: E402
    UPDATE_STATUS_TOOL_NAME,
    build_finish_iteration_tool,
    build_update_status_tool,
)
from dial_deep_research.app.tool_failures import (  # noqa: E402
    RetryVerdict,
    _FailureSummary,
    _render_failure_message,
)
from dial_deep_research.app_properties import ApplicationProperties  # noqa: E402
from dial_deep_research.settings import settings  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROPERTIES = REPO_ROOT / "dial_conf" / "core" / "applications-template.json"

# Runtime values that no `--value` file replaces: message lists, server answers, failure details.
HISTORY = "{{CONVERSATION_HISTORY}}"
TRANSCRIPT = "{{RESEARCH_TRANSCRIPT}}"
MCP_TOOLS = "{{MCP_SERVER_TOOLS}}"
MCP_RESULT = "{{MCP_TOOL_RESULT}}"
DATASETS_SECTION = "{{DATASETS_SECTION}}"
GLOSSARY_SECTION = "{{GLOSSARY_SECTION}}"
DOCUMENT_STATS = "{{DOCUMENT_STATS}}"
TOOL_NAME = "{{TOOL_NAME}}"
ERROR_KIND = "{{ERROR_KIND}}"
ASSESSMENT = "{{ASSESSMENT}}"


class Values(BaseModel):
    """The runtime values a render fills in. Each one is a placeholder unless a file gives it.

    A list value is read from its file one item per non-empty line. `today` is a real ISO date,
    because the preparation prompts compute their year spans from it. `data_sources`, when unset,
    is built from the properties: the server descriptions, with placeholders for what the turn
    fetches.
    """

    today: str = Field(default_factory=lambda: date.today().isoformat())
    query: str = "{{QUERY}}"
    plan: list[str] = ["{{PLAN_STEP_1}}", "{{PLAN_STEP_2}}"]
    next_steps: list[str] = ["{{NEXT_STEP_1}}", "{{NEXT_STEP_2}}"]
    questions: list[str] = ["{{QUESTION_1}}", "{{QUESTION_2}}"]
    conversation: str = "{{CONVERSATION}}"
    findings: str = "{{FINDINGS}}"
    draft: str = "{{DRAFT}}"
    revision_instruction: str = "{{REVISION_INSTRUCTION}}"
    added_scope: str = "{{ADDED_SCOPE}}"
    failure_reason: str = "{{FAILURE_REASON}}"
    glossary_tool_results: str = "{{GLOSSARY_TOOL_RESULTS}}"
    data_sources: str | None = None

    @field_validator("today")
    @classmethod
    def _iso_date(cls, value: str) -> str:
        return date.fromisoformat(value).isoformat()


class Part(BaseModel):
    """One rendered piece of a call: its title and its text as the model receives it."""

    title: str
    text: str
    language: str = ""
    conditional: bool = False


class CallRender(BaseModel):
    """One LLM call, rendered: what it is, then its parts by section."""

    slug: str
    title: str
    about: str
    system: list[Part]
    messages: list[Part] = Field(default_factory=list)
    tools: list[Part] = Field(default_factory=list)
    tool_responses: list[Part] = Field(default_factory=list)
    output_schema: list[Part] = Field(default_factory=list)

    def sections(self) -> list[tuple[str, list[Part]]]:
        return [
            ("System prompt", self.system),
            ("Messages", self.messages),
            ("Tools", self.tools),
            ("Tool responses", self.tool_responses),
            ("Structured output", self.output_schema),
        ]


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def tool_part(tool: BaseTool) -> Part:
    """A tool as the chat model is sent it."""
    return Part(title=tool.name, text=_json(convert_to_openai_tool(tool)), language="json")


def schema_part(model: type[BaseModel]) -> Part:
    """A structured-output schema as the OpenAI client sends it (`response_format`)."""
    return Part(
        title=model.__name__,
        text=_json(type_to_response_format_param(model)),
        language="json",
    )


def message_part(message: BaseMessage, title: str) -> Part:
    return Part(title=f"{message.type}: {title}", text=str(message.content))


def build_data_sources(
    properties: ApplicationProperties, override: str | None
) -> sources.DataSources:
    """The turn's data sources for a fetch that succeeded, with placeholders for what it fetched.

    The glossary is given one listed term, so every prompt part that needs listed terms renders.
    """
    dataset_server = properties.dataset_server
    document_server = properties.document_server
    datasets = (
        sources.DatasetsFetch(
            section=DATASETS_SECTION,
            catalogue={},
            structures_rendered=properties.dataset_structure_tool is not None,
        )
        if dataset_server is not None
        else None
    )
    glossary = (
        GlossaryFetch(text=GLOSSARY_SECTION, records=[{}])
        if properties.glossary is not None
        else None
    )
    documents = (
        DocumentStatsFetch(text=DOCUMENT_STATS)
        if document_server is not None and document_server.document_stats is not None
        else None
    )
    text = sources.join_data_sources(
        document_stats=documents.text if documents is not None else None,
        documents_description=document_server.description if document_server else None,
        datasets=datasets.section if datasets is not None else None,
        datasets_description=dataset_server.description if dataset_server else None,
        glossary=glossary.text if glossary is not None else None,
    )
    return sources.DataSources(
        text=override if override is not None else text,
        datasets=datasets,
        glossary=glossary,
        documents=documents,
    )


def offered_tool_names(properties: ApplicationProperties) -> set[str]:
    """The configured tool names the research agent is offered, when each server advertises them:
    those in `tools_to_include`, or all of them when the filter is empty."""
    names: set[str] = set()
    for server in properties.mcp_servers:
        configured = {server.list_datasets_tool, server.dataset_structure_tool}
        if server.glossary is not None:
            configured |= {server.glossary.list_terms_tool, server.glossary.definitions_tool}
        known = {name for name in configured if name is not None}
        names |= known & set(server.tools_to_include) if server.tools_to_include else known
    return names


class Context(BaseModel):
    """Everything the calls are rendered from."""

    properties: ApplicationProperties
    values: Values
    data_sources: sources.DataSources

    @property
    def glossary(self) -> bool:
        return self.properties.glossary is not None


def render_preparation_agent(ctx: Context) -> CallRender:
    prep_tools = PrepTools(
        state=CrossTurnPrepState(), today_date=ctx.values.today, data_sources=ctx.data_sources.text
    ).build()
    system = [
        Part(
            title="Preparation agent system prompt",
            text=prep.render_prep_agent_system(
                agent_name=ctx.properties.prompts.agent_name,
                today_date=ctx.values.today,
                data_sources=ctx.data_sources,
                client_rules=ctx.properties.prompts.client_rules,
            ),
        )
    ]
    if ctx.properties.dataset_server is not None:
        system.append(
            Part(
                title="Added at the end of the system prompt only when the list of datasets failed",
                text=prep.DATASET_LIST_FAILED_INSTRUCTION,
                conditional=True,
            )
        )
    gate_reasons = {
        "QUERY_GATE_NO_QUERY": prep.QUERY_GATE_NO_QUERY,
        "QUERY_GATE_NOT_REVIEWED": prep.QUERY_GATE_NOT_REVIEWED,
        "QUERY_GATE_NOT_CLEAR": prep.QUERY_GATE_NOT_CLEAR,
    }
    gate = "{{GATE_REASON}}"
    responses = {
        "update_query: clarification needed (QUERY_CLARIFICATION_NEEDED)": (
            prep.QUERY_CLARIFICATION_NEEDED.format(questions=_numbered(ctx.values.questions))
        ),
        "update_query: query clear (QUERY_CLEAR)": prep.QUERY_CLEAR,
        "update_plan: blocked (UPDATE_PLAN_BLOCKED)": prep.UPDATE_PLAN_BLOCKED.format(reason=gate),
        "update_plan: recorded (PLAN_RECORDED)": prep.PLAN_RECORDED.format(
            query=ctx.values.query, plan=_numbered(ctx.values.plan)
        ),
        "approve_plan: blocked (APPROVE_PLAN_BLOCKED)": prep.APPROVE_PLAN_BLOCKED.format(
            reason=gate
        ),
        "approve_plan: no plan (APPROVE_NO_PLAN)": prep.APPROVE_NO_PLAN,
        "approve_plan: approved (PLAN_APPROVED)": prep.PLAN_APPROVED,
        "approve_plan: not approved (PLAN_NOT_APPROVED)": prep.PLAN_NOT_APPROVED.format(
            failure_reason=ctx.values.failure_reason
        ),
        "start_research: blocked (START_RESEARCH_BLOCKED)": prep.START_RESEARCH_BLOCKED.format(
            reason=gate
        ),
        "start_research: no plan (START_NO_PLAN)": prep.START_NO_PLAN,
        "start_research: not approved (START_NOT_APPROVED)": prep.START_NOT_APPROVED,
        "start_research: started (RESEARCH_READY)": prep.RESEARCH_READY,
        **{
            f"gate reason, filled into {gate} ({name})": text for name, text in gate_reasons.items()
        },
    }
    return CallRender(
        slug="preparation-agent",
        title="Preparation agent",
        about="The agent that clarifies the query, aligns the plan with the user and starts "
        "research. It answers in free text and tool calls.",
        system=system,
        messages=[
            Part(title="runtime: the conversation history", text=HISTORY),
            message_part(
                SystemMessage(content=prep.FAILED_TURN_NOTE),
                "after each assistant answer whose turn failed (FAILED_TURN_NOTE)",
            ),
        ],
        tools=[tool_part(tool) for tool in prep_tools],
        tool_responses=[Part(title=title, text=text) for title, text in responses.items()],
    )


def render_query_review(ctx: Context) -> CallRender:
    return CallRender(
        slug="query-review",
        title="Query clarity check",
        about="The `update_query` tool's check of whether the query is clear enough to research.",
        system=[
            Part(
                title="Query check system prompt",
                text=prep.render_query_review_system(
                    today_date=ctx.values.today, data_sources=ctx.data_sources.text
                ),
            )
        ],
        messages=[
            Part(
                title="human: the conversation and the query",
                text=prep.render_query_review_request(
                    conversation=ctx.values.conversation, query=ctx.values.query
                ),
            )
        ],
        output_schema=[schema_part(prep.QueryReviewResponse)],
    )


def render_plan_review(ctx: Context) -> CallRender:
    return CallRender(
        slug="plan-review",
        title="Plan approval check",
        about="The `approve_plan` tool's check of whether the user approved the recorded plan.",
        system=[
            Part(
                title="Plan check system prompt",
                text=prep.PLAN_REVIEW_SYSTEM.format(today_date=ctx.values.today),
            )
        ],
        messages=[
            Part(
                title="human: the recorded plan and the conversation",
                text=prep.PLAN_REVIEW_REQUEST.format(
                    plan=_numbered(ctx.values.plan), conversation=ctx.values.conversation
                ),
            )
        ],
        output_schema=[schema_part(prep.PlanReviewResponse)],
    )


def _research_state(ctx: Context) -> ResearchState:
    """The research graph's state after one review that planned a second iteration."""
    state = build_initial_state(
        CrossTurnPrepState(current_query=ctx.values.query, plan=Plan(steps=ctx.values.plan))
    )
    state["research_reviews"] = [
        research.ResearchReview(assessment=ASSESSMENT, next_steps=ctx.values.next_steps)
    ]
    return state


def render_research_agent(ctx: Context) -> CallRender:
    properties = ctx.properties
    glossary = properties.glossary
    structure_tool = properties.dataset_structure_tool
    instructions = research.render_data_sources_instructions(
        data_sources=ctx.data_sources,
        bound_tools=offered_tool_names(properties),
        list_datasets_tool=properties.list_datasets_tool,
        dataset_structure_tool=structure_tool.tool_name if structure_tool else None,
        glossary=glossary.tools if glossary is not None else None,
    )
    state = _research_state(ctx)
    finish_tool = build_finish_iteration_tool()
    status_tool = build_update_status_tool()

    def status_answer(*tool_names: str) -> str:
        calls = [{"name": name, "args": {}, "id": str(i)} for i, name in enumerate(tool_names)]
        message = AIMessage(content="", tool_calls=calls)
        return str(status_tool.invoke({"status": "{{STATUS}}", "state": {"messages": [message]}}))

    def failure(verdict: RetryVerdict, *, rate_limited: bool = False) -> str:
        summary = _FailureSummary(
            kind=ERROR_KIND, status=None, verdict=verdict, rate_limited=rate_limited
        )
        return _render_failure_message(tool_name=TOOL_NAME, summary=summary)

    limit = settings.max_context_images
    servers = "\n".join(
        f"- {server.server_name} ({server.server_type}): tools_to_include = "
        f"{server.tools_to_include or 'all'}"
        for server in properties.mcp_servers
    )
    return CallRender(
        slug="research-agent",
        title="Research agent",
        about="The agent that researches each iteration's plan with the MCP tools. Every step is "
        "a tool call (tool_choice is forced), and finish_iteration ends the iteration.",
        system=[
            Part(
                title="Research agent system prompt",
                text=render_research_agent_system_prompt(
                    today_date=ctx.values.today,
                    client_name=properties.prompts.client_name,
                    data_sources=ctx.data_sources.text,
                    data_sources_instructions=instructions,
                    source_kinds=properties.source_kinds,
                    client_rules=properties.prompts.client_rules,
                    glossary=ctx.glossary,
                ),
            )
        ],
        messages=[
            message_part(state["research_agent_messages"][0], "first iteration's instruction"),
            Part(title="runtime: the research transcript so far", text=TRANSCRIPT),
            Part(
                title="human: each later iteration's instruction, after research review",
                text=research.render_next_instruction(ctx.values.next_steps),
            ),
        ],
        tools=[
            Part(title="runtime: the MCP server tools", text=f"{MCP_TOOLS}\n\nServers:\n{servers}"),
            tool_part(finish_tool),
            tool_part(status_tool),
        ],
        tool_responses=[
            Part(title="runtime: an MCP tool result", text=MCP_RESULT),
            Part(title="finish_iteration", text=str(finish_tool.invoke({}))),
            Part(
                title=f"{UPDATE_STATUS_TOOL_NAME}: called correctly",
                text=status_answer(UPDATE_STATUS_TOOL_NAME, "{{OTHER_TOOL}}"),
            ),
            Part(
                title=f"{UPDATE_STATUS_TOOL_NAME}: called twice, and alone",
                text=status_answer(UPDATE_STATUS_TOOL_NAME, UPDATE_STATUS_TOOL_NAME),
            ),
            Part(title="a failed tool: retrying may help", text=failure(RetryVerdict.RETRY_NOW)),
            Part(
                title="a failed tool: retry later, rate limited",
                text=failure(RetryVerdict.RETRY_LATER, rate_limited=True),
            ),
            Part(
                title="a failed tool: retry later, server error",
                text=failure(RetryVerdict.RETRY_LATER),
            ),
            Part(
                title="a failed tool: retrying will not help",
                text=failure(RetryVerdict.WILL_NOT_HELP),
            ),
            Part(
                title=f"a result dropped by the image budget (example: budget {limit}, "
                f"{limit - 2} images held, a result with 4 images)",
                text=ImageBudgetMiddleware(limit=limit)._render_drop_text(
                    num_images=4, cum=limit + 2
                ),
            ),
        ],
    )


def render_research_review(ctx: Context) -> CallRender:
    properties = ctx.properties
    state = _research_state(ctx)
    return CallRender(
        slug="research-review",
        title="Research review",
        about="The check after each research iteration: it judges coverage and plans the next "
        "iteration.",
        system=[
            Part(
                title="Research review system prompt",
                text=render_research_review_system_prompt(
                    today_date=ctx.values.today,
                    data_sources=ctx.data_sources.text,
                    source_kinds=properties.source_kinds,
                    client_rules=properties.prompts.client_rules,
                    glossary=ctx.glossary,
                ),
            )
        ],
        messages=[
            Part(
                title="human: the question, the findings and the plans "
                "(shown after one review that planned a second iteration)",
                text=research.RESEARCH_REVIEW_HUMAN_MESSAGE.format(
                    query=ctx.values.query, findings=ctx.values.findings, plans=_render_plans(state)
                ),
            )
        ],
        output_schema=[schema_part(research.ResearchReview)],
    )


def render_added_scope(ctx: Context) -> CallRender:
    return CallRender(
        slug="added-scope",
        title="Added scope",
        about="The call that the report node makes once, before the first draft. It gets only the "
        "research query and the approved plan, and names what the plan asks for that the query "
        "does not, or answers \"None\". It answers in free text and binds no tools.",
        system=[Part(title="Added-scope system prompt", text=research.ADDED_SCOPE_SYSTEM_PROMPT)],
        messages=[
            Part(
                title="human: the query and the approved plan",
                text=research.ADDED_SCOPE_REQUEST.format(
                    query=ctx.values.query, plan=research.render_plan(ctx.values.plan)
                ),
            )
        ],
    )


def render_report_writer(ctx: Context) -> CallRender:
    properties = ctx.properties
    sections = properties.default_report_structure
    lookups = CitationLookups(
        dataset_tool=None,
        client=MultiServerMCPClient(),
        document_source=None,
        data_queries=DataQueryStore(),
    )
    rules = render_writer_instructions(
        build_report_rules(
            sections=sections,
            max_words=properties.max_report_words,
            references_name=properties.references_section_name,
            lookups=lookups,
        )
    )
    state = _research_state(ctx)
    draft = ctx.values.draft
    word_count = "{{DRAFT_WORD_COUNT}}" if draft == "{{DRAFT}}" else count_report_words(draft)
    return CallRender(
        slug="report-writer",
        title="Report writer",
        about="The call that writes the first draft and every revision. It answers in free text "
        "and binds no tools.",
        system=[
            Part(
                title="Report writer system prompt",
                text=research.render_report_system_prompt(
                    today_date=ctx.values.today,
                    rules=rules,
                    protected_sections=research.render_protected_section_names(sections),
                    data_sources=ctx.data_sources.text,
                    glossary=ctx.glossary,
                    source_kinds=properties.source_kinds,
                    client_rules=properties.prompts.client_rules,
                ),
            )
        ],
        messages=[
            Part(title="runtime: the research transcript, without status calls", text=TRANSCRIPT),
            Part(
                title="human: the report request, on every draft "
                "(shown after one review that planned a second iteration)",
                text=research.REPORT_REQUEST.format(
                    query=ctx.values.query, plans=_render_plans(state)
                ),
            ),
            Part(
                title="human: the added-scope note, on every draft when the plan adds scope",
                text=research.ADDED_SCOPE_NOTE.format(added_scope=ctx.values.added_scope),
                conditional=True,
            ),
            Part(
                title="human: the revision request, from the second draft on",
                text=research.REPORT_REVISION_REQUEST.format(
                    word_count=word_count,
                    max_words=properties.max_report_words,
                    length_exemptions=LENGTH_EXEMPTIONS,
                    instruction=ctx.values.revision_instruction,
                    draft=draft,
                ),
            ),
        ],
    )


def _review_request(ctx: Context) -> str:
    sections = ctx.properties.default_report_structure
    return research.REPORT_REVIEW_REQUEST.format(
        report_structure=research.render_report_structure(sections),
        protected_sections=research.render_protected_section_names(sections),
        query=ctx.values.query,
        plan=research.render_plan(ctx.values.plan),
        draft=ctx.values.draft,
    )


def render_blind_review(ctx: Context) -> CallRender:
    properties = ctx.properties
    return CallRender(
        slug="blind-review",
        title="Blind report review",
        about="The report review that sees the draft, the configuration, the query and the plan, "
        "but not the findings. Rendered as on a turn whose glossary fetch listed terms and whose "
        "research obtained glossary tool results, when the channel configures a glossary.",
        system=[
            Part(
                title="Blind review system prompt",
                text=research.render_blind_review_system_prompt(
                    today_date=ctx.values.today,
                    data_sources=ctx.data_sources.text,
                    glossary=ctx.glossary,
                    glossary_check=ctx.glossary,
                    glossary_tool_results=[ctx.values.glossary_tool_results],
                    source_kinds=properties.source_kinds,
                    client_rules=properties.prompts.client_rules,
                ),
            )
        ],
        messages=[
            Part(title="human: the review request", text=_review_request(ctx)),
            Part(
                title="human: the added-scope note, when the plan adds scope",
                text=research.ADDED_SCOPE_NOTE.format(added_scope=ctx.values.added_scope),
                conditional=True,
            ),
        ],
        output_schema=[schema_part(research.ReportReview)],
    )


def render_grounded_review(ctx: Context) -> CallRender:
    properties = ctx.properties
    marker = SystemMessage(content=TRANSCRIPT)
    messages = grounded_review_messages(
        transcript=[marker],
        instructions=research.render_grounded_review_prompt(
            today_date=ctx.values.today,
            data_sources=ctx.data_sources.text,
            source_kinds=properties.source_kinds,
            glossary=ctx.glossary,
            client_rules=properties.prompts.client_rules,
        ),
        request=_review_request(ctx),
        added_scope_note=research.ADDED_SCOPE_NOTE.format(added_scope=ctx.values.added_scope),
    )
    opening, _, instructions, request, note = messages
    return CallRender(
        slug="grounded-review",
        title="Grounded report review",
        about="The report review that sees the research transcript and judges the draft against "
        "it. It answers in free text, a numbered list of violations. Its messages go in this "
        "order: the opening system message, the transcript, the instructions, the request, and "
        "the added-scope note when the plan adds scope.",
        system=[
            message_part(opening, "message 1, the opening message"),
            message_part(instructions, "message 3, the review instructions, after the transcript"),
        ],
        messages=[
            Part(
                title="message 2, runtime: the research transcript, without status calls",
                text=TRANSCRIPT,
            ),
            message_part(request, "message 4, the review request"),
            message_part(
                note, "message 5, the added-scope note, when the plan adds scope"
            ).model_copy(update={"conditional": True}),
        ],
    )


RENDERERS = (
    render_preparation_agent,
    render_query_review,
    render_plan_review,
    render_research_agent,
    render_research_review,
    render_added_scope,
    render_report_writer,
    render_blind_review,
    render_grounded_review,
)


def _tokens(chars: int) -> int:
    return round(chars / 4)


def fence(text: str, language: str = "") -> str:
    """`text` in a code fence longer than any backtick run inside it."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{language}\n{text}\n{ticks}"


def to_markdown(call: CallRender, number: int, header: str) -> str:
    lines = [f"# {number}. {call.title}", "", call.about, "", header, ""]
    rows: list[tuple[str, int]] = []
    for name, parts in call.sections():
        lines += [f"## {name}", ""]
        if not parts:
            lines += ["None.", ""]
        for part in parts:
            lines += [f"### {part.title}", "", fence(part.text, part.language), ""]
            rows.append((f"{name}: {part.title}", len(part.text)))
    total = sum(chars for _, chars in rows)
    lines += [
        "## Sizes",
        "",
        "Approximate tokens are characters / 4. The total adds up every part, including "
        "alternatives that never appear together in one request, such as the tool responses.",
        "",
        "| Part | Characters | ≈ Tokens |",
        "| --- | ---: | ---: |",
        *(f"| {title} | {chars:,} | {_tokens(chars):,} |" for title, chars in rows),
        f"| **Total** | **{total:,}** | **{_tokens(total):,}** |",
        "",
    ]
    return "\n".join(lines)


def checkout_roots() -> set[Path]:
    """The work trees of the git checkout this script runs from: its own, and the main one when
    it runs from a linked worktree."""
    here = Path(__file__).resolve().parent
    roots = {here.parent}
    for args in (["--show-toplevel"], ["--path-format=absolute", "--git-common-dir"]):
        result = subprocess.run(
            ["git", "-C", str(here), "rev-parse", *args], capture_output=True, text=True
        )
        if result.returncode == 0 and (path := result.stdout.strip()):
            resolved = Path(path).resolve()
            roots.add(resolved.parent if resolved.name == ".git" else resolved)
    return roots


def load_properties(path: Path, deployment: str | None) -> tuple[ApplicationProperties, str]:
    """The properties from a DIAL `applications.json` (the named instance, or the first one) or
    from a bare properties JSON, and a label naming where they came from."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if "applications" in data:
        applications = data["applications"]
        name = deployment or next(iter(applications))
        if name not in applications:
            raise SystemExit(f"{path} has no application {name!r}: {sorted(applications)}")
        return (
            ApplicationProperties.model_validate(applications[name]["applicationProperties"]),
            f"`{path.name}`, application `{name}`",
        )
    if deployment is not None:
        raise SystemExit("--deployment needs a DIAL applications.json")
    return ApplicationProperties.model_validate(data), f"`{path.name}`"


def load_values(pairs: Sequence[str]) -> Values:
    """The values with each `NAME=PATH` pair read from its file."""
    given: dict[str, Any] = {}
    for pair in pairs:
        name, sep, path = pair.partition("=")
        field = Values.model_fields.get(name)
        if not sep or field is None:
            raise SystemExit(f"--value takes NAME=PATH, NAME one of: {sorted(Values.model_fields)}")
        text = Path(path).read_text(encoding="utf-8").strip()
        is_list = isinstance(field.default, list)
        given[name] = (
            [line.strip() for line in text.splitlines() if line.strip()] if is_list else text
        )
    return Values.model_validate(given)


def render_all(*, properties_path: Path, deployment: str | None, values: Values, out: Path) -> None:
    """Write one file per call and `index.md` into `out`, which must be outside the checkout."""
    out = out.resolve()
    if any(out.is_relative_to(root) for root in checkout_roots()):
        raise SystemExit(f"--out {out} is inside the git checkout; write the render elsewhere")
    properties, source = load_properties(properties_path, deployment)
    ctx = Context(
        properties=properties,
        values=values,
        data_sources=build_data_sources(properties, values.data_sources),
    )
    header = (
        f"Rendered from {source} for today = {values.today}, as on a turn whose data-source "
        "fetch succeeded. `{{NAME}}` marks a runtime value."
    )
    out.mkdir(parents=True, exist_ok=True)
    index = [
        "# Deep Research prompts",
        "",
        header,
        "",
        "Approximate tokens are characters / 4. System prompt adds up the system messages that "
        "every request of the call carries. All parts adds up every rendered part of a call, "
        "including alternatives that never appear together in one request.",
        "",
        "| # | Call | File | System prompt chars | ≈ Tokens | All parts chars | ≈ Tokens |",
        "| ---: | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for number, renderer in enumerate(RENDERERS, start=1):
        call = renderer(ctx)
        name = f"{number:02d}-{call.slug}.md"
        (out / name).write_text(to_markdown(call, number, header), encoding="utf-8")
        system = sum(len(part.text) for part in call.system if not part.conditional)
        total = sum(len(part.text) for _, parts in call.sections() for part in parts)
        index.append(
            f"| {number} | {call.title} | [{name}]({name}) | {system:,} | {_tokens(system):,} "
            f"| {total:,} | {_tokens(total):,} |"
        )
    (out / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--properties",
        type=Path,
        default=DEFAULT_PROPERTIES,
        help="a DIAL applications.json or a bare application-properties JSON "
        "(default: the committed template)",
    )
    parser.add_argument(
        "--deployment", help="the application in an applications.json (default: the first one)"
    )
    parser.add_argument(
        "--value",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help=f"read a runtime value from a file; NAME is one of {sorted(Values.model_fields)}",
    )
    parser.add_argument("--out", type=Path, required=True, help="a directory outside the checkout")
    args = parser.parse_args(argv)
    render_all(
        properties_path=args.properties,
        deployment=args.deployment,
        values=load_values(args.value),
        out=args.out,
    )
    print(f"wrote {args.out.resolve() / 'index.md'}")


if __name__ == "__main__":
    main()
