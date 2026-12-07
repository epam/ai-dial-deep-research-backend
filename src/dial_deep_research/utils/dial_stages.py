import json
import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from aidial_sdk.chat_completion import Choice
from pydantic import BaseModel

from dial_deep_research.settings import settings

_RESULT_EMOJI = "✅"
_ERROR_EMOJI = "❌"
_WARNING_EMOJI = "⚠️"
# An outcome that sends a review loop round again. Not a warning: more work following is the loop
# working as designed, and a warning icon would claim a problem where there is none.
_IN_PROGRESS_EMOJI = "🔄"


def emit_debug_stage(*, choice: Choice, title: str, body: str) -> None:
    """Emit a closed stage carrying `body`, unless the deployment hides debug stages.

    Use it for every stage that helps the people running Deep Research rather than telling the
    user what the research is doing (see the debug-stages spec).
    """
    if not settings.show_debug_stages:
        return
    with choice.create_stage(title) as stage:
        stage.append_content(body)


class PendingToolCall(BaseModel):
    """Bookkeeping for a tool call awaiting its result."""

    start: datetime
    tool_name: str
    args_json: str


def log_tool_call_completed(
    log: logging.Logger,
    *,
    tool_call: PendingToolCall,
    tool_call_id: str,
    end: datetime,
    is_error: bool,
    level: int = logging.INFO,
) -> None:
    """Emit the tool-call event of the logging-policy INFO skeleton.

    One renderer for every runner, so the event's shape — a scraping hook — cannot
    drift between flows. Takes the caller's logger so the record carries the
    emitting flow's logger name.
    """
    log.log(
        level,
        "Tool call completed: tool=%s tool_call_id=%s duration=%.1fs outcome=%s",
        tool_call.tool_name,
        tool_call_id,
        (end - tool_call.start).total_seconds(),
        "error" if is_error else "success",
    )


def timed_stage_title(base_name: str, start: datetime, end: datetime) -> str:
    elapsed = (end - start).total_seconds()
    return f"{base_name} ({elapsed:.2f}s, start: {start:%H:%M:%S}, end: {end:%H:%M:%S})"


class DialStageResearchReviewFormatter:
    """Renders one research review as a DIAL stage: what the reviewer judged, and what follows.

    The title shape and the `RESULT` prefix are the report-review formatter's, so the two review
    stages read as siblings and are told apart by their prefix alone. The body carries the
    assessment and the next steps, which is the one place they appear — the logs get the step count.
    """

    _PREFIX = "[RESEARCH REVIEW RESULT]"

    @classmethod
    def format_title(
        cls, *, research_iteration: int, will_continue: bool, duration_seconds: float
    ) -> str:
        action = "continue" if will_continue else "report"
        emoji = _IN_PROGRESS_EMOJI if will_continue else _RESULT_EMOJI
        return (
            f"{cls._PREFIX} iteration {research_iteration} - {action} {emoji}"
            f" ({duration_seconds:.2f}s)"
        )

    @classmethod
    def format_body(
        cls,
        *,
        research_iteration: int,
        max_research_iterations: int,
        assessment: str,
        next_steps: Sequence[str],
    ) -> str:
        lines = [
            f"**Iteration** {research_iteration} of at most {max_research_iterations}",
            "",
            "**Assessment**",
            "",
            assessment,
            "",
        ]
        if next_steps:
            lines.append("**Next steps**")
            lines.append("")
            # Stage content renders as markdown, so the numbered lines render as a list.
            lines.extend(f"{i}. {step}" for i, step in enumerate(next_steps, start=1))
        else:
            lines.append(
                "**Next steps** none — the plan and the quality rules are covered, so research is"
                " complete."
            )
        return "\n".join(lines)

    @classmethod
    def format_budget_exhausted_title(cls) -> str:
        # No duration: no call was made — the skip is pure Python over the iteration count.
        return f"{cls._PREFIX} review budget is exhausted - proceeding to report {_WARNING_EMOJI}"

    @classmethod
    def format_budget_exhausted_body(
        cls, *, research_iteration: int, max_research_iterations: int
    ) -> str:
        return "\n".join(
            [
                f"**Iteration** {research_iteration} of at most {max_research_iterations}",
                "",
                f"**Verdict** none — the iteration budget ({max_research_iterations}) is exhausted,"
                " so the findings go to the report without a coverage review. Any gap a review"
                " would have named remains.",
            ]
        )


class DialStageResearchStoppedFormatter:
    """Renders research stopping at a limit as a DIAL stage: which limit, and its numbers.

    The body gives the measured value beside the limit, so the stage reads without the channel's
    configuration or the model's limits. No model call decided the stop, so the stage carries no
    duration.
    """

    _PREFIX = "[RESEARCH STOPPED]"
    _LIMIT_NAMES = {"time": "time limit", "context": "context limit"}
    _OUTCOME = (
        "**Report** written from the findings so far. Its first paragraph tells the reader that it"
        " may not cover the whole request."
    )

    @classmethod
    def format_title(cls, *, limit: str) -> str:
        return (
            f"{cls._PREFIX} {cls._LIMIT_NAMES[limit]} reached - proceeding to report"
            f" {_WARNING_EMOJI}"
        )

    @classmethod
    def format_time_body(
        cls, *, research_iteration: int, elapsed_minutes: float, max_minutes: int
    ) -> str:
        return "\n".join(
            [
                f"**Iteration** {research_iteration}",
                "",
                f"**Time** research ran for {elapsed_minutes:.1f} minutes, and the limit is"
                f" {max_minutes} minutes.",
                "",
                cls._OUTCOME,
            ]
        )

    @classmethod
    def format_context_body(
        cls,
        *,
        research_iteration: int,
        next_call_tokens: int,
        token_limit: int,
        context_window: int,
    ) -> str:
        return "\n".join(
            [
                f"**Iteration** {research_iteration}",
                "",
                f"**Context** research's next model call would send about {next_call_tokens:,}"
                f" tokens, and the limit is {token_limit:,} tokens of the model's context window"
                f" of {context_window:,} tokens.",
                "",
                cls._OUTCOME,
            ]
        )


class DialStageReportFormatter:
    """Renders what becomes of a report draft when the report step cannot write the next one.

    Its own prefix, because a prefix names the step a stage speaks for: this is the report step
    reporting on itself, where the two exhausted-budget stages are each a review step reporting
    that it did not run, which is why those keep their review prefixes. The prefix names the
    failure, so the outcome is legible before the numbers are read. The stage names draft numbers
    and a failure kind only — a draft the loop did not settle on stays out of the response.
    """

    _REVISION_FAILED_PREFIX = "[REPORT REVISION FAILED]"

    @classmethod
    def format_revision_failed_title(
        cls, *, failed_draft_number: int, delivered_draft_number: int
    ) -> str:
        return (
            f"{cls._REVISION_FAILED_PREFIX} writing draft {failed_draft_number} failed,"
            f" delivering draft {delivered_draft_number} {_ERROR_EMOJI}"
        )

    @classmethod
    def format_revision_failed_body(
        cls, *, failed_draft_number: int, delivered_draft_number: int, error: str
    ) -> str:
        return "\n".join(
            [
                f"**Draft** {failed_draft_number} — not written",
                "",
                f"{_ERROR_EMOJI} **Error** the LLM report call failed ({error}), so no revised"
                " draft exists.",
                "",
                f"**Delivered** draft {delivered_draft_number}, as it stood. The violations the"
                " last review recorded may remain unaddressed.",
            ]
        )


class ReviewTally(BaseModel):
    """How many of a report review's violations one check found, and how long its call took.

    `duration_seconds` is None for a check that makes no model call.
    """

    name: str
    violation_count: int
    duration_seconds: float | None = None


class DialStageReportReviewFormatter:
    """Renders one report review as a DIAL stage, and the closing stage of a draft the
    revision budget left unreviewed.

    Its own title shape rather than the tool-call one: a review is not a tool call, and the
    `[TOOL] <name>` form would read as one. `RESULT` in the prefix separates it from the activity
    stage, which names work that has not happened yet. The body carries the review's violations,
    which is the one place they appear — the logs get counts only.
    """

    _PREFIX = "[REPORT REVIEW RESULT]"

    @classmethod
    def format_title(
        cls, *, draft_number: int, revising: bool, review_failed: bool, duration_seconds: float
    ) -> str:
        action = "revise" if revising else "deliver"
        # The cross marks a real error — a review call failed, blind or grounded — and outranks the
        # action in the title; a revision is the loop going round again, which the in-progress mark
        # says without claiming anything is wrong.
        emoji = _ERROR_EMOJI if review_failed else _IN_PROGRESS_EMOJI if revising else _RESULT_EMOJI
        return f"{cls._PREFIX} draft {draft_number} - {action} {emoji} ({duration_seconds:.2f}s)"

    @classmethod
    def format_body(
        cls,
        *,
        draft_number: int,
        word_count: int,
        max_words: int,
        length_exemptions: str,
        violations: Sequence[str],
        blind_review_error: str | None,
        grounded_review_error: str | None = None,
        reviews: Sequence[ReviewTally] | None = None,
    ) -> str:
        lines = [
            f"**Draft** {draft_number}",
            "",
            f"**Length** {word_count} words, excluding {length_exemptions}"
            f" (ceiling {max_words})",
            "",
        ]
        if reviews:
            # Which check found how many of the violations below, in their order, and how long each
            # review call took, so that a reader or an eval can tell the reviews apart.
            parts = [
                f"{review.name} {review.violation_count}"
                + (
                    f" ({review.duration_seconds:.1f}s)"
                    if review.duration_seconds is not None
                    else ""
                )
                for review in reviews
            ]
            lines.append("**Reviews** " + " · ".join(parts))
            lines.append("")
        if blind_review_error is not None:
            # A failed call still lists the app-measured length violation when there is one, so
            # the two facts stay separate: what broke, and what the revision still acts on.
            lines.append(
                f"{_ERROR_EMOJI} **Error** the blind review failed ({blind_review_error}), and "
                "produced no review. The deterministic checks were still executed."
            )
            lines.append("")
        if grounded_review_error is not None:
            lines.append(
                f"{_ERROR_EMOJI} **Error** the grounded review failed ({grounded_review_error}),"
                " and checked nothing against the sources. The other checks still stand."
            )
            lines.append("")
        if violations:
            lines.append("**Violations**")
            lines.append("")
            # Stage content renders as markdown, so the numbered lines render as a list.
            lines.extend(f"{i}. {violation}" for i, violation in enumerate(violations, start=1))
        elif blind_review_error is None and grounded_review_error is None:
            lines.append("**Violations** none — the draft satisfies every check.")
        return "\n".join(lines)

    @classmethod
    def format_budget_exhausted_title(cls, *, draft_number: int) -> str:
        # No duration: no call was made — the delivery decision is pure Python over the state.
        return f"{cls._PREFIX} draft {draft_number} - delivered without review {_WARNING_EMOJI}"

    @classmethod
    def format_budget_exhausted_body(
        cls,
        *,
        draft_number: int,
        word_count: int,
        max_words: int,
        length_exemptions: str,
        max_versions: int,
    ) -> str:
        return "\n".join(
            [
                f"**Draft** {draft_number}",
                "",
                f"**Length** {word_count} words, excluding {length_exemptions}"
                f" (ceiling {max_words})",
                "",
                f"**Verdict** none — the version budget ({max_versions}) is exhausted, so this"
                " draft is delivered without review. The previous review's findings may remain"
                " if the rewrite missed them.",
            ]
        )


class DialStageToolCallFormatter:
    _PREFIX = "[TOOL]"

    @classmethod
    def format_title(
        cls, tool_name: str, start: datetime, end: datetime, is_error: bool = False
    ) -> str:
        # The mark carries the outcome on its own, so the title spends no width on a word for it.
        emoji = _ERROR_EMOJI if is_error else _RESULT_EMOJI
        return timed_stage_title(f"{cls._PREFIX} {tool_name} {emoji}", start, end)

    @classmethod
    def format_body(cls, *, args_json: str, content: object, is_error: bool) -> str:
        """Render the **Input** + **Output**/**Error** markdown body for a tool stage.

        Tool content frequently arrives as one or more LangChain content blocks
        of the shape ``{"type": "text", "text": "...", "id": "..."}``; those
        are rendered as a structured **id** / **type** / **text** layout (see
        :py:meth:`_render_content_block`). Non-block content falls back to a
        single fenced code block so multi-line payloads stay readable.
        """
        output_label = "Error" if is_error else "Output"
        return (
            f"**Input**\n\n```json\n{args_json}\n```\n\n"
            f"**{output_label}**\n\n{cls._render_output_section(content)}"
        )

    @classmethod
    def _render_output_section(cls, content: object) -> str:
        """Render the body of the Output/Error section"""
        if isinstance(content, list):
            return "\n\n---\n\n".join(cls._render_output_section(item) for item in content)
        if isinstance(content, dict) and cls._looks_like_content_block(content):
            return cls._render_content_block(content)
        return str(content)

    @staticmethod
    def _looks_like_content_block(d: dict) -> bool:
        """LangChain convention: content blocks carry a ``type`` discriminator."""
        return "type" in d

    @classmethod
    def _render_content_block(cls, block: dict) -> str:
        """Render a single ``{type, text, id, ...}`` block as **id** / **type** / **text**."""
        lines: list[str] = []

        block_id = block.get("id", 'missing')
        lines.append(f"**id**: {block_id}")

        block_type = block.get("type", 'missing')
        lines.append(f"**type**: {block_type}")

        text = block.get("text")
        if text is not None:
            text_str = text if isinstance(text, str) else str(text)
            pretty, lang = cls._maybe_prettify_json(text_str)
            lines.append(f"**text**:\n\n```{lang}\n{pretty}\n```")

        return "\n\n".join(lines) if lines else "_(empty content block)_"

    @classmethod
    def _maybe_prettify_json(cls, text: str) -> tuple[str, str]:
        """Try to parse `text` as JSON; on success re-dump with indent=2.

        Recursively unwraps JSON-encoded strings inside the structure so that a
        field whose value is itself a JSON document (e.g. ``{"text": "{\"foo\": 1}"}``)
        renders as nested JSON rather than as an escaped string blob.

        Returns ``(rendered, fence_lang)``. Only objects/arrays trigger
        prettification — bare scalars round-trip to themselves so we leave them
        as-is. Any parse error falls back to the original text.
        """
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, ValueError):
            return text, ""
        if not isinstance(parsed, (dict, list)):
            return text, ""
        return json.dumps(cls._deep_parse_json(parsed), indent=2, ensure_ascii=False), "json"

    @classmethod
    def _deep_parse_json(cls, value: Any) -> Any:
        """Walk ``value`` and replace any JSON-encoded object/array string with
        the parsed structure, recursing through dicts, lists, and the parsed
        result. Strings that don't parse — or that parse to a bare scalar — are
        left as-is so we don't mangle plain text that happens to look like a
        number/boolean.
        """
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except (json.JSONDecodeError, ValueError):
                return value
            if not isinstance(parsed, (dict, list)):
                return value
            return cls._deep_parse_json(parsed)
        if isinstance(value, dict):
            return {k: cls._deep_parse_json(v) for k, v in value.items()}
        if isinstance(value, list):
            return [cls._deep_parse_json(item) for item in value]
        return value
