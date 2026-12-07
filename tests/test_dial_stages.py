import logging
from datetime import datetime, timedelta

import pytest

from dial_deep_research.utils.dial_stages import (
    DialStageReportFormatter,
    DialStageReportReviewFormatter,
    DialStageResearchReviewFormatter,
    DialStageResearchStoppedFormatter,
    DialStageToolCallFormatter,
    PendingToolCall,
    ReviewTally,
    log_tool_call_completed,
    timed_stage_title,
)


def test_timed_stage_title_format() -> None:
    start = datetime(2026, 4, 28, 14, 30, 5)
    end = datetime(2026, 4, 28, 14, 30, 7)
    assert timed_stage_title("foo", start, end) == "foo (2.00s, start: 14:30:05, end: 14:30:07)"


def test_result_stage_title_success() -> None:
    start = datetime(2026, 4, 28, 14, 30, 5)
    end = datetime(2026, 4, 28, 14, 30, 6)
    assert (
        DialStageToolCallFormatter.format_title("search_docs", start, end)
        == "[TOOL] search_docs ✅ (1.00s, start: 14:30:05, end: 14:30:06)"
    )


def test_result_stage_title_error() -> None:
    start = datetime(2026, 4, 28, 14, 30, 5)
    end = datetime(2026, 4, 28, 14, 30, 6)
    assert (
        DialStageToolCallFormatter.format_title("search_docs", start, end, is_error=True)
        == "[TOOL] search_docs ❌ (1.00s, start: 14:30:05, end: 14:30:06)"
    )


class TestResearchReviewStage:
    """The research-review stage: the sibling title shape, and the one place findings are shown."""

    def test_a_continuing_review_is_titled_as_work_in_progress(self) -> None:
        title = DialStageResearchReviewFormatter.format_title(
            research_iteration=1, will_continue=True, duration_seconds=8.2
        )
        # Another iteration is the loop working as designed, so the mark says "going round again"
        # rather than warning about it.
        assert title == "[RESEARCH REVIEW RESULT] iteration 1 - continue 🔄 (8.20s)"

    def test_a_completing_review_is_titled_as_a_success(self) -> None:
        title = DialStageResearchReviewFormatter.format_title(
            research_iteration=2, will_continue=False, duration_seconds=6.1
        )
        assert title == "[RESEARCH REVIEW RESULT] iteration 2 - report ✅ (6.10s)"

    def test_the_two_review_stages_are_told_apart_by_their_prefix(self) -> None:
        research = DialStageResearchReviewFormatter.format_title(
            research_iteration=1, will_continue=True, duration_seconds=1.0
        )
        report = DialStageReportReviewFormatter.format_title(
            draft_number=1, revising=True, review_failed=False, duration_seconds=1.0
        )
        assert research.startswith("[RESEARCH REVIEW RESULT]")
        assert report.startswith("[REPORT REVIEW RESULT]")

    def test_a_skipped_review_states_the_budget_without_a_duration(self) -> None:
        """No call was made, so there is nothing to time and no verdict to show."""
        title = DialStageResearchReviewFormatter.format_budget_exhausted_title()
        body = DialStageResearchReviewFormatter.format_budget_exhausted_body(
            research_iteration=10, max_research_iterations=10
        )

        assert title == (
            "[RESEARCH REVIEW RESULT] review budget is exhausted - proceeding to report ⚠️"
        )
        assert "s)" not in title
        assert "**Iteration** 10 of at most 10" in body
        assert "without a coverage review" in body

    def test_body_carries_the_cap_the_assessment_and_the_steps(self) -> None:
        body = DialStageResearchReviewFormatter.format_body(
            research_iteration=2,
            max_research_iterations=10,
            assessment="The 2025 figure rests on a search summary, not on the source page.",
            next_steps=["Open the source page.", "Confirm the figure there."],
        )
        assert "**Iteration** 2 of at most 10" in body
        assert "The 2025 figure rests on a search summary, not on the source page." in body
        assert "1. Open the source page." in body
        assert "2. Confirm the figure there." in body

    def test_an_empty_verdict_reads_as_a_verdict(self) -> None:
        """An empty step list is the completion verdict, so it is stated rather than shown."""
        body = DialStageResearchReviewFormatter.format_body(
            research_iteration=3,
            max_research_iterations=10,
            assessment="Every plan item is supported by a source page.",
            next_steps=[],
        )
        assert "**Next steps** none" in body
        assert "research is complete" in body


class TestReportStage:
    """The one stage the report step emits, reporting on itself rather than on a review."""

    def test_a_failed_revision_names_both_drafts_and_the_failure(self) -> None:
        title = DialStageReportFormatter.format_revision_failed_title(
            failed_draft_number=2, delivered_draft_number=1
        )
        body = DialStageReportFormatter.format_revision_failed_body(
            failed_draft_number=2, delivered_draft_number=1, error="APIError"
        )

        # Its own prefix: a prefix names the step the stage speaks for, and this one is the report.
        assert title == "[REPORT REVISION FAILED] writing draft 2 failed, delivering draft 1 ❌"
        assert "**Draft** 2 — not written" in body
        assert "APIError" in body
        assert "**Delivered** draft 1" in body
        assert "may remain unaddressed" in body


class TestReportReviewStage:
    """The report-review stage: its own title shape, and the one place violations are shown."""

    def test_title_carries_the_draft_number_the_action_and_the_time(self) -> None:
        title = DialStageReportReviewFormatter.format_title(
            draft_number=2, revising=True, review_failed=False, duration_seconds=1.5
        )
        # Its own prefix, not the tool-call one: a review is not a tool call. A revision is the
        # loop going round again, so it carries the in-progress mark; the cross is reserved for a
        # failed review call, blind or grounded.
        assert title == "[REPORT REVIEW RESULT] draft 2 - revise 🔄 (1.50s)"

    def test_delivered_draft_is_titled_as_a_success(self) -> None:
        title = DialStageReportReviewFormatter.format_title(
            draft_number=1, revising=False, review_failed=False, duration_seconds=0.5
        )
        assert title == "[REPORT REVIEW RESULT] draft 1 - deliver ✅ (0.50s)"

    def test_failed_review_titles_carry_the_cross_whatever_the_action(self) -> None:
        deliver = DialStageReportReviewFormatter.format_title(
            draft_number=1, revising=False, review_failed=True, duration_seconds=0.5
        )
        revise = DialStageReportReviewFormatter.format_title(
            draft_number=1, revising=True, review_failed=True, duration_seconds=0.5
        )
        assert deliver == "[REPORT REVIEW RESULT] draft 1 - deliver ❌ (0.50s)"
        assert revise == "[REPORT REVIEW RESULT] draft 1 - revise ❌ (0.50s)"

    def test_body_carries_both_counts_and_the_violations(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=3910,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=["The draft is over the ceiling.", "Two lines:\nthe second one."],
            blind_review_error=None,
        )
        assert "**Draft** 1" in body
        assert "3910 words, excluding the inline citations and the References section" in body
        assert "(ceiling 2750)" in body
        assert "1. The draft is over the ceiling." in body
        assert "2. Two lines:\nthe second one." in body
        # No fencing: stage content renders as markdown, so the list renders as a list.
        assert "```" not in body

    def test_body_says_which_review_found_how_many(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=2,
            word_count=1600,
            max_words=2750,
            length_exemptions="the inline citations",
            violations=["a", "b", "c"],
            blind_review_error=None,
            reviews=[
                ReviewTally(name="code checks", violation_count=1),
                ReviewTally(name="blind review", violation_count=0, duration_seconds=21.4),
                ReviewTally(name="grounded review", violation_count=2, duration_seconds=30.94),
            ],
        )
        assert (
            "**Reviews** code checks 1 · blind review 0 (21.4s) · grounded review 2 (30.9s)" in body
        )
        assert "3. c" in body

    def test_body_records_an_approval_when_there_are_no_violations(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=900,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=[],
            blind_review_error=None,
        )
        assert "900 words, excluding the inline citations and the References section" in body
        assert "(ceiling 2750)" in body
        assert "satisfies every check" in body

    def test_body_records_a_failed_call_without_claiming_an_approval(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=900,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=[],
            blind_review_error="RuntimeError",
        )
        assert "❌ **Error** the blind review failed (RuntimeError)" in body
        assert "satisfies every check" not in body

    def test_body_records_a_failed_grounded_review_beside_the_violations(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=900,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=["A review item."],
            blind_review_error=None,
            grounded_review_error="RuntimeError",
        )
        assert "❌ **Error** the grounded review failed (RuntimeError)" in body
        assert "the blind review failed" not in body
        assert "1. A review item." in body

    def test_body_claims_no_approval_when_only_the_check_failed(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=900,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=[],
            blind_review_error=None,
            grounded_review_error="RuntimeError",
        )
        assert "satisfies every check" not in body

    def test_body_shows_both_the_failure_and_the_length_violation(self) -> None:
        body = DialStageReportReviewFormatter.format_body(
            draft_number=1,
            word_count=3910,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            violations=["The draft is 3910 words, over the 2750-word ceiling."],
            blind_review_error="RuntimeError",
        )
        assert "❌ **Error** the blind review failed (RuntimeError)" in body
        assert "1. The draft is 3910 words" in body

    def test_an_exhausted_budget_has_its_own_title_without_a_duration(self) -> None:
        title = DialStageReportReviewFormatter.format_budget_exhausted_title(draft_number=3)
        assert title == "[REPORT REVIEW RESULT] draft 3 - delivered without review ⚠️"

    def test_the_exhausted_budget_body_names_the_draft_and_the_budget(self) -> None:
        body = DialStageReportReviewFormatter.format_budget_exhausted_body(
            draft_number=3,
            word_count=2100,
            max_words=2750,
            length_exemptions="the inline citations and the References section",
            max_versions=3,
        )
        assert "**Draft** 3" in body
        assert "2100 words, excluding the inline citations and the References section" in body
        assert "(ceiling 2750)" in body
        assert "budget (3)" in body
        assert "delivered without review" in body


class TestToolCallEvent:
    """The tool-call event of the logging-policy INFO skeleton."""

    def test_success_event_fields(self, caplog: pytest.LogCaptureFixture) -> None:
        log = logging.getLogger("dial_deep_research.test.tool_events")
        caplog.set_level(logging.DEBUG, logger=log.name)
        start = datetime(2026, 1, 1, 12, 0, 0)
        tool_call = PendingToolCall(start=start, tool_name="search_docs", args_json="{}")

        log_tool_call_completed(
            log,
            tool_call=tool_call,
            tool_call_id="call_1",
            end=start + timedelta(seconds=2),
            is_error=False,
        )

        [record] = caplog.records
        assert record.levelno == logging.INFO
        text = record.getMessage()
        assert "tool=search_docs" in text
        assert "tool_call_id=call_1" in text
        assert "duration=2.0s" in text
        assert "outcome=success" in text

    def test_error_outcome_and_level_override(self, caplog: pytest.LogCaptureFixture) -> None:
        log = logging.getLogger("dial_deep_research.test.tool_events")
        caplog.set_level(logging.DEBUG, logger=log.name)
        start = datetime(2026, 1, 1, 12, 0, 0)
        tool_call = PendingToolCall(start=start, tool_name="finish_iteration", args_json="{}")

        log_tool_call_completed(
            log,
            tool_call=tool_call,
            tool_call_id="call_2",
            end=start + timedelta(seconds=1),
            is_error=True,
            level=logging.DEBUG,
        )

        [record] = caplog.records
        assert record.levelno == logging.DEBUG
        assert "outcome=error" in record.getMessage()


@pytest.mark.parametrize(("limit", "name"), [("time", "time limit"), ("context", "context limit")])
def test_the_research_stopped_title_names_the_limit(limit: str, name: str) -> None:
    title = DialStageResearchStoppedFormatter.format_title(limit=limit)

    assert title == f"[RESEARCH STOPPED] {name} reached - proceeding to report ⚠️"


def test_the_time_stop_body_gives_the_elapsed_minutes_beside_the_limit() -> None:
    body = DialStageResearchStoppedFormatter.format_time_body(
        research_iteration=3, elapsed_minutes=61.04, max_minutes=60
    )

    assert "**Iteration** 3" in body
    assert "research ran for 61.0 minutes, and the limit is 60 minutes." in body


def test_the_context_stop_body_gives_the_size_the_limit_and_the_window() -> None:
    body = DialStageResearchStoppedFormatter.format_context_body(
        research_iteration=2,
        next_call_tokens=760_000,
        token_limit=750_000,
        context_window=1_000_000,
    )

    assert "**Iteration** 2" in body
    assert "760,000" in body and "750,000" in body and "1,000,000" in body
    assert body.index("760,000") < body.index("750,000") < body.index("1,000,000")
