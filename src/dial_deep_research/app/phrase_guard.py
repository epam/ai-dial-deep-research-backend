"""Keeping a client rule's forbidden phrases out of the text Deep Research shows its user.

Code finds every use of a phrase, a small model rewords only the parts of the text that use one,
and code checks each answer. The rest of the text never reaches the model.

1. Find. Each phrase is found as whole words, in any case, with white space, hyphens or dashes
   between its words, also where Markdown emphasis splits it (`**jobless** rate`). A use inside a
   known source name, written in the name's own case, keeps the phrase and costs no call. A use
   inside a link address is not a use.
2. Split. The part around each other use is a heading, a table cell, or a sentence of a paragraph,
   a list item or a quotation block. A code block holds no part.
3. Fix. One call per batch of parts. Each part goes with its context: where it stands, what it
   cites, and excerpts of the sources that use the phrase. The model keeps the part or rewords it,
   and lists the source names and the quotations it kept the phrase in.
4. Verify. A source name counts when it holds a known source name, or when it holds more words
   than the phrase, at most as many as a name has, and the sources write it word for word, in the
   same case. A quotation counts when it also stands inside quotation marks in the part. Every
   other use must be gone, and every number, citation marker, link address, table bar and source
   name must stay. A part that fails is asked once more with the failure, then left as written and
   counted as unresolved.
5. Patch. Each settled part goes back at its place.

Nothing here raises for a failed call: a part the call could not settle stays as written.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field

from dial_deep_research.app.research.citations import find_citation_markers
from dial_deep_research.app_properties import (
    PHRASE_WORD_SEPARATORS,
    QualityRule,
    phrase_pattern,
    phrase_words,
)
from dial_deep_research.utils.llm import (
    LLMModelConfig,
    LLMModelsEnum,
    ReasoningEffortEnum,
    format_token_usage,
    get_chat_model,
    with_stream_drop_retry,
)

logger = logging.getLogger(__name__)

# A small model with no reasoning: each part is one sentence, and code checks every answer.
GUARD_MODEL = LLMModelConfig(
    deployment=LLMModelsEnum.GPT_5_6_LUNA, reasoning_effort=ReasoningEffortEnum.NONE
)

# Parts per call. A call with more parts answers more slowly, and one failure costs more parts.
_BATCH_SIZE = 20

# Excerpts of the sources per part, and the characters of source text on each side of a use.
_EXCERPTS_PER_PART = 3
_EXCERPT_MARGIN = 160
# Uses read per source text and in all, so that a long transcript costs a bounded search.
_EXCERPTS_PER_SOURCE = 20
_EXCERPTS_IN_ALL = 300


class GuardTarget(StrEnum):
    """The text a guard checks. The value names it in the model's prompt and in log records."""

    REPORT = "report"
    QUERY_AND_PLAN = "query and plan"


# How the model is told where the data-sources string came from.
DATA_SOURCES_ORIGIN = "the description of the data sources"


@dataclass(frozen=True)
class SourceText:
    """Text a source gave, and where it came from, in words the model reads."""

    origin: str
    text: str


@dataclass(frozen=True)
class GuardSources:
    """What the sources say, which decides whether a use names a source or quotes one.

    `names` are names of sources, such as dataset names and document titles; the ones that hold a
    phrase keep it without a call. `texts` are what the sources gave: a kept source use must stand
    in one of them word for word. `describe_citations`, when given, describes the sources a part
    cites, one line per citation.
    """

    names: Sequence[str] = ()
    texts: Sequence[SourceText] = ()
    describe_citations: Callable[[str], list[str]] | None = None


class GuardOutcome(BaseModel):
    """The checked texts, in the order given, and what the guard did to them."""

    texts: list[str]
    parts: int = 0
    """Parts that used a phrase outside a known source name."""
    kept: int = 0
    reworded: int = 0
    unresolved: int = 0
    calls: int = 0
    error: str | None = None
    """The exception kind of a failed call, when one failed."""


class PartDecision(BaseModel):
    """The model's answer for one part."""

    number: int = Field(description="The part's number.")
    source_names: list[str] = Field(
        description="Each source name in the part that holds a forbidden phrase, exactly as the"
        " sources write it. An empty list when the part has none."
    )
    quotations: list[str] = Field(
        description="Each quotation in the part that holds a forbidden phrase: the text inside the"
        " quotation marks, without the marks. An empty list when the part has none."
    )
    action: Literal["keep", "reword"] = Field(
        description="keep: each forbidden phrase in the part is inside a source name or a"
        " quotation. reword: otherwise."
    )
    text: str | None = Field(
        default=None, description="The whole part, reworded. Only when the action is reword."
    )


class PartsAnswer(BaseModel):
    """The model's answers, one per part."""

    parts: list[PartDecision]


_SYSTEM = """\
You check the wording of parts of {target}. Each part uses a phrase that a client rule forbids.
For each part, you keep the part or you reword it.

<client_rules>
{rules}
</client_rules>

Each rule above gives its forbidden phrases and says what to write instead.

A forbidden phrase stays in two places:
- In a source name: the name of a publication, a publication series, a dataset or a data series.
- In a quotation: text in quotation marks that a source wrote word for word.
Text that repeats the words of a source without quotation marks is not a quotation.

Do these steps for each part:
1. In "source_names", write each source name in the part that holds a forbidden phrase. Write
each name exactly as the sources write it.
2. In "quotations", write each quotation in the part that holds a forbidden phrase. Write the text
inside the quotation marks, without the marks.
3. When each forbidden phrase in the part is inside a source name or a quotation, write "keep" in
"action".
4. When a forbidden phrase in the part is outside each source name and each quotation, write
"reword" in "action". Then write the whole part again in "text".

When you reword a part:
- Change each forbidden phrase outside a source name and a quotation, as its rule says.
- When the part writes a source name differently from the sources, write the name as the sources
write it.
- Keep each number, each citation marker in square brackets and each Markdown mark.
- Change only what the rule needs. Keep each other word as it is.
- Do not add a fact. Do not remove a fact.

Each part comes with its context:
- "location" says where the part stands. It can give the text around the part.
- "cites" names the sources that the part cites.
- "names_in_sources" gives names that the sources write and that the part uses, in any case.
- "source_excerpts" gives text from the sources that holds a forbidden phrase.
Use this context to decide if a phrase is in a source name or in a quotation.
When the message has a "known_source_names" list, it names sources that hold a forbidden phrase.
The list can be incomplete."""

_TARGET_WORDS = {
    GuardTarget.REPORT: "a research report",
    GuardTarget.QUERY_AND_PLAN: "a research query and a research plan",
}


@dataclass(frozen=True)
class _Part:
    """One part of a text: its span, and its context for the model."""

    start: int
    end: int
    location: str


@dataclass(frozen=True)
class _Flagged:
    """A part that uses a phrase outside a known source name, as the model is asked about it."""

    text: str
    location: str


@dataclass
class _Settled:
    status: Literal["kept", "reworded", "unresolved"]
    text: str


@dataclass
class _Batch:
    """The results of asking about some parts."""

    settled: dict[str, _Settled] = field(default_factory=dict)
    failed_calls: set[str] = field(default_factory=set)
    """The parts that a failed call left as written."""
    usage: list[dict[str, Any]] = field(default_factory=list)
    calls: int = 0
    error: str | None = None


class PhraseGuard:
    """Checks texts for the forbidden phrases of `rules`, and rewords the parts that use one.

    One guard serves one target for one turn. It remembers each part it settled, so that the same
    part, checked again in the same turn, gets the same wording and costs no call.
    """

    def __init__(self, *, rules: Sequence[QualityRule], target: GuardTarget) -> None:
        self._rules = tuple(rule for rule in rules if rule.forbidden_phrases)
        self._target = target
        self._patterns = [
            phrase_pattern(phrase, ignore_case=True)
            for rule in self._rules
            for phrase in rule.forbidden_phrases
        ]
        self._settled: dict[str, _Settled] = {}

    @property
    def active(self) -> bool:
        """Whether any rule forbids a phrase. An inactive guard returns every text as given."""
        return bool(self._rules)

    async def check(self, texts: Sequence[str], *, sources: GuardSources) -> GuardOutcome:
        """Return `texts` with each part that uses a forbidden phrase kept or reworded."""
        if not self.active:
            return GuardOutcome(texts=list(texts))
        started = time.monotonic()
        names = self._known_names(sources)
        flagged_per_text = [self._flagged_parts(text, names=names) for text in texts]
        unique: dict[str, _Flagged] = {}
        for flagged in flagged_per_text:
            for _, part in flagged:
                unique.setdefault(part.text, part)
        if not unique:
            return GuardOutcome(texts=list(texts))

        to_ask = [part for text, part in unique.items() if text not in self._settled]
        batch = await self._settle(to_ask, sources=sources, names=names)
        settled = {**self._settled, **batch.settled}
        # A part a failed call left is not remembered, so the next check asks about it again.
        self._settled.update(
            {
                text: result
                for text, result in batch.settled.items()
                if text not in batch.failed_calls
            }
        )

        outcome = GuardOutcome(
            texts=[
                _patch(text, flagged=flagged, settled=settled)
                for text, flagged in zip(texts, flagged_per_text, strict=True)
            ],
            parts=len(unique),
            calls=batch.calls,
            error=batch.error,
        )
        for text in unique:
            status = settled[text].status
            outcome.kept += status == "kept"
            outcome.reworded += status == "reworded"
            outcome.unresolved += status == "unresolved"
        self._log(outcome, duration=time.monotonic() - started, usage=batch.usage)
        return outcome

    def _known_names(self, sources: GuardSources) -> list[str]:
        """The names that keep a phrase without a call: the rules' allowed names and the sources'
        names that hold a phrase."""
        names = [name for rule in self._rules for name in rule.allowed_names]
        names.extend(name for name in sources.names if self._uses(name))
        return list(dict.fromkeys(name for name in names if name.strip()))

    def _uses(self, text: str) -> list[tuple[int, int]]:
        """Where a forbidden phrase stands in `text`, as spans of `text` itself."""
        view, positions = _markup_free_view(text)
        spans = {
            (positions[match.start()], positions[match.end() - 1] + 1)
            for pattern in self._patterns
            for match in pattern.finditer(view)
        }
        return sorted(spans)

    def _uncovered_uses(self, text: str, *, covers: Sequence[str]) -> list[tuple[int, int]]:
        """The uses in `text` that stand inside no occurrence of `covers`, matched in their case,
        and inside no link address."""
        view, positions = _markup_free_view(text)
        covered = [
            (positions[match.start()], positions[match.end() - 1] + 1)
            for cover in covers
            if phrase_words(cover)
            for match in phrase_pattern(cover, ignore_case=False).finditer(view)
        ]
        covered.extend(
            (positions[match.start()], positions[match.end() - 1] + 1)
            for match in _LINK_ADDRESS.finditer(view)
        )
        return [
            (start, end)
            for start, end in self._uses(text)
            if not any(low <= start and end <= high for low, high in covered)
        ]

    def _flagged_parts(self, text: str, *, names: Sequence[str]) -> list[tuple[_Part, _Flagged]]:
        """The parts of `text` that use a phrase outside a known source name."""
        uses = self._uncovered_uses(text, covers=names)
        flagged: list[tuple[_Part, _Flagged]] = []
        for part in _split_parts(text):
            # A use that crosses a part boundary, such as a heading's last word and the next
            # line's first, is not a use of the phrase.
            if any(part.start <= start and end <= part.end for start, end in uses):
                flagged.append(
                    (part, _Flagged(text=text[part.start : part.end], location=part.location))
                )
        return flagged

    async def _settle(
        self, parts: Sequence[_Flagged], *, sources: GuardSources, names: Sequence[str]
    ) -> _Batch:
        """Ask about each part, then once more about each answer that failed a check.

        A failed call is not repeated: the model client already retries a dropped connection,
        and the parts it left stay as written.
        """
        result = _Batch()
        if not parts:
            return result
        source_views = [_strip_markup(source.text) for source in sources.texts]
        excerpts = _source_excerpts(sources.texts, patterns=self._patterns)
        candidates = _source_name_candidates(sources.texts, patterns=self._patterns)
        pending = list(parts)
        problems: dict[str, tuple[str, str | None]] = {}
        for _ in range(2):
            batches = [pending[i : i + _BATCH_SIZE] for i in range(0, len(pending), _BATCH_SIZE)]
            answers = await asyncio.gather(
                *(
                    self._ask(
                        batch,
                        sources=sources,
                        names=names,
                        candidates=candidates,
                        excerpts=excerpts,
                        problems=problems,
                    )
                    for batch in batches
                ),
                return_exceptions=True,
            )
            problems = {}
            for batch, answer in zip(batches, answers, strict=True):
                result.calls += 1
                if isinstance(answer, BaseException):
                    if not isinstance(answer, Exception):
                        raise answer
                    result.error = type(answer).__name__
                    logger.warning(
                        "Phrase guard call failed: target=%s parts=%d error=%s",
                        self._target.value,
                        len(batch),
                        result.error,
                    )
                    for part in batch:
                        result.settled[part.text] = _Settled(status="unresolved", text=part.text)
                        result.failed_calls.add(part.text)
                    continue
                decisions, usage = answer
                if usage:
                    result.usage.append(usage)
                for number, part in enumerate(batch, start=1):
                    decision = decisions.get(number)
                    settled, problem = self._verify(
                        part, decision=decision, names=names, source_views=source_views
                    )
                    if settled is not None:
                        result.settled[part.text] = settled
                    else:
                        last_text = decision.text if decision is not None else None
                        problems[part.text] = (problem or "", last_text)
            pending = [part for part in pending if part.text in problems]
            if not pending:
                break
        for part in pending:
            result.settled[part.text] = _Settled(status="unresolved", text=part.text)
        return result

    async def _ask(
        self,
        parts: Sequence[_Flagged],
        *,
        sources: GuardSources,
        names: Sequence[str],
        candidates: Sequence[str],
        excerpts: Sequence[_Excerpt],
        problems: dict[str, tuple[str, str | None]],
    ) -> tuple[dict[int, PartDecision], dict[str, Any] | None]:
        llm = with_stream_drop_retry(
            get_chat_model(GUARD_MODEL).with_structured_output(PartsAnswer, include_raw=True)
        )
        messages = [
            ("system", self._render_system()),
            (
                "human",
                _render_parts(
                    parts,
                    sources=sources,
                    names=names,
                    candidates=candidates,
                    excerpts=excerpts,
                    problems=problems,
                ),
            ),
        ]
        result: dict[str, Any] = await llm.ainvoke(messages)
        if result["parsing_error"] is not None:
            raise result["parsing_error"]
        answer: PartsAnswer | None = result["parsed"]
        if answer is None:
            raise ValueError("the phrase guard call returned no structured output")
        usage = getattr(result["raw"], "usage_metadata", None)
        return {decision.number: decision for decision in answer.parts}, usage

    def _render_system(self) -> str:
        blocks = []
        for rule in self._rules:
            instruction = _instruction(rule, target=self._target)
            phrases = ", ".join(f'"{phrase}"' for phrase in rule.forbidden_phrases)
            blocks.append(f"### {rule.name}\n\nForbidden phrases: {phrases}\n\n{instruction}")
        return _SYSTEM.format(target=_TARGET_WORDS[self._target], rules="\n\n".join(blocks))

    def _verify(
        self,
        part: _Flagged,
        *,
        decision: PartDecision | None,
        names: Sequence[str],
        source_views: Sequence[str],
    ) -> tuple[_Settled | None, str | None]:
        """The settled part, or `None` and what the answer got wrong."""
        if decision is None:
            return None, "The answer gave no decision for this part."
        if decision.action == "keep":
            holder = part.text
        else:
            if not decision.text or not decision.text.strip():
                return None, "The action is reword, but the answer gave no text."
            holder = decision.text.strip()
            if problem := _changed_structure(part.text, holder):
                return None, problem
        # Without marks, each name is spelled as the check against the sources read it.
        source_names = [
            name
            for name in (_strip_markup(_unquoted(claim)) for claim in decision.source_names)
            if self._is_source_name(name, names=names, source_views=source_views)
        ]
        if decision.action == "reword" and _drops_a_name(
            part.text, holder, names=[*names, *source_names]
        ):
            return None, (
                "The reworded part changes a source name. Keep each source name as the sources"
                " write it."
            )
        # A source name the part writes in another case is written as the sources write it.
        holder = _write_names_as_given(holder, names=source_names)
        covers = [
            *names,
            *source_names,
            # A name that opens the part keeps the part's capital letter.
            *_names_that_open(holder, names=source_names),
            *(
                quotation
                for quotation in map(_unquoted, decision.quotations)
                if self._is_quotation(quotation, holder=holder, source_views=source_views)
            ),
        ]
        if self._uncovered_uses(holder, covers=covers):
            if decision.action == "keep":
                return None, (
                    "The part keeps a forbidden phrase outside a source name and outside a"
                    " quotation that the sources hold word for word. Reword the part."
                )
            return None, (
                "The reworded part still uses a forbidden phrase outside a source name and outside"
                " a quotation that the sources hold word for word."
            )
        if holder == part.text:
            return _Settled(status="kept", text=part.text), None
        return _Settled(status="reworded", text=holder), None

    def _is_source_name(
        self, name: str, *, names: Sequence[str], source_views: Sequence[str]
    ) -> bool:
        """Whether `name` may keep the phrases it holds.

        It must hold a phrase. A name that holds a known source name counts as it is. Any other
        name must hold more words than the phrase alone, since the phrase alone names nothing, and
        at most `_MAX_NAME_WORDS`, since more words make a sentence. The sources must write it
        word for word, in the same case.
        """
        name = _strip_markup(name)
        if not phrase_words(name) or not self._uses(name):
            return False
        if any(phrase_pattern(known, ignore_case=False).search(name) for known in names):
            return True
        if len(phrase_words(name)) > _MAX_NAME_WORDS or not self._holds_more_than_a_phrase(name):
            return False
        pattern = phrase_pattern(name, ignore_case=False)
        return any(pattern.search(view) for view in source_views)

    def _is_quotation(self, quotation: str, *, holder: str, source_views: Sequence[str]) -> bool:
        """Whether `quotation` keeps the phrases it holds in `holder`: it stands inside quotation
        marks there, holds more words than the phrase alone, and the sources hold it word for
        word, in the same case."""
        quotation = _strip_markup(quotation)
        if not self._holds_more_than_a_phrase(quotation):
            return False
        pattern = phrase_pattern(quotation, ignore_case=False)
        quoted = [match.group(1) for match in _QUOTED.finditer(_strip_markup(holder))]
        if not any(pattern.search(span) for span in quoted):
            return False
        return any(pattern.search(view) for view in source_views)

    def _holds_more_than_a_phrase(self, text: str) -> bool:
        """Whether `text` holds a phrase and at least one word more than the longest use in it."""
        if not phrase_words(text):
            return False
        lengths = [
            len(phrase_words(match.group(0)))
            for pattern in self._patterns
            for match in pattern.finditer(text)
        ]
        return bool(lengths) and len(phrase_words(text)) > max(lengths)

    def _log(
        self, outcome: GuardOutcome, *, duration: float, usage: Sequence[dict[str, Any]]
    ) -> None:
        tokens = _sum_usage(usage)
        logger.info(
            "Phrase guard checked: target=%s parts=%d kept=%d reworded=%d unresolved=%d calls=%d"
            " duration=%.1fs tokens=%s",
            self._target.value,
            outcome.parts,
            outcome.kept,
            outcome.reworded,
            outcome.unresolved,
            outcome.calls,
            duration,
            format_token_usage(tokens),
        )
        if outcome.unresolved:
            logger.warning(
                "Phrase guard left forbidden phrases: target=%s unresolved=%d error=%s",
                self._target.value,
                outcome.unresolved,
                outcome.error,
            )


def _instruction(rule: QualityRule, *, target: GuardTarget) -> str:
    """The rule's part that says what to write instead, for the guarded text."""
    if target is GuardTarget.QUERY_AND_PLAN:
        preferred = (rule.preparation_agent, rule.report_writer)
    else:
        preferred = (rule.report_writer, rule.preparation_agent)
    for instruction in preferred:
        if instruction is not None:
            return instruction
    raise ValueError(
        f"quality rule {rule.name!r} forbids phrases but says nothing to write instead"
    )


# ---------------------------------------------------------------------------------------------
# Finding a phrase where Markdown splits it.

# Emphasis and code marks, which may stand inside a phrase: `**jobless** rate`, `jobless _rate_`.
_MARKUP_CHARACTERS = frozenset("*_~`")
_NBSP_ENTITY = "&nbsp;"


def _markup_free_view(text: str) -> tuple[str, list[int]]:
    """`text` without emphasis and code marks, with `&nbsp;` read as a space, and the position in
    `text` of each character of the view."""
    characters: list[str] = []
    positions: list[int] = []
    index = 0
    while index < len(text):
        if text.startswith(_NBSP_ENTITY, index):
            characters.append(" ")
            positions.append(index)
            index += len(_NBSP_ENTITY)
            continue
        if text[index] not in _MARKUP_CHARACTERS:
            characters.append(text[index])
            positions.append(index)
        index += 1
    return "".join(characters), positions


_MARKUP = re.compile(r"[*_~`]")


def _strip_markup(text: str) -> str:
    """The view of `_markup_free_view` without the positions, for a text only searched."""
    return _MARKUP.sub("", text.replace(_NBSP_ENTITY, " "))


# ---------------------------------------------------------------------------------------------
# Splitting a Markdown text into parts.

_FENCE = re.compile(r"^[ \t]{0,3}(?:`{3,}|~{3,})")
_HEADING = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+(?P<body>.*?)[ \t]*#*[ \t]*$")
_LIST_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+")
_QUOTE_MARKER = re.compile(r"^[ \t]*(?:>[ \t]?)+")
_TABLE_SEPARATOR_CELL = re.compile(r"^[ \t]*:?-+:?[ \t]*$")
# A sentence ends at `.`, `!`, `?` or `…`, with any closing marks, before white space and a
# capital letter or a digit, with any opening marks.
_SENTENCE_END = re.compile(r"[.!?…][\"'”’)\]*_]*(?=\s+[\"'“‘(\[*_]*[A-Z0-9])")
_ABBREVIATION = re.compile(
    r"(?:[A-Za-z]\.){2,}|[A-Z]\.|(?:e\.g|i\.e|etc|vs|approx|fig|no|dr|mr|ms|mrs|st)\.",
    re.IGNORECASE,
)


def _split_parts(text: str) -> list[_Part]:
    """The parts of a Markdown text: each heading, each table cell, and each sentence of a
    paragraph, a list item or a quotation block. A code block holds no part."""
    parts: list[_Part] = []
    heading: str | None = None
    in_fence = False
    block: list[int] = []  # the open paragraph or list item: [start, end]

    def close_block() -> None:
        if block:
            parts.extend(_sentences(text, start=block[0], end=block[1], heading=heading))
            block.clear()

    position = 0
    for line in text.splitlines(keepends=True):
        start = position
        position += len(line)
        body = line.rstrip("\r\n")
        end = start + len(body)
        if in_fence:
            in_fence = not _FENCE.match(body)
            continue
        if _FENCE.match(body):
            close_block()
            in_fence = True
            continue
        if not body.strip():
            close_block()
            continue
        if match := _HEADING.match(body):
            close_block()
            if match.group("body"):
                parts.append(
                    _Part(
                        start=start + match.start("body"),
                        end=start + match.end("body"),
                        location="A heading.",
                    )
                )
                heading = match.group("body")
            continue
        if body.lstrip().startswith("|"):
            close_block()
            parts.extend(_table_cells(body, line_start=start, heading=heading))
            continue
        if match := _LIST_MARKER.match(body):
            close_block()
            block.extend((start + match.end(), end))
            continue
        if match := _QUOTE_MARKER.match(body):
            close_block()
            parts.extend(_sentences(text, start=start + match.end(), end=end, heading=heading))
            continue
        # A plain line continues the open paragraph or list item, or opens a paragraph.
        if block:
            block[1] = end
        else:
            block.extend((start + len(body) - len(body.lstrip()), end))
    close_block()
    return parts


def _section(heading: str | None) -> str:
    return f' in the section "{heading}"' if heading else ""


def _sentences(text: str, *, start: int, end: int, heading: str | None) -> list[_Part]:
    segment = text[start:end]
    cuts = [0]
    for match in _SENTENCE_END.finditer(segment):
        if segment[match.start()] == "." and _ends_with_abbreviation(segment[: match.start() + 1]):
            continue
        cuts.append(match.end())
    cuts.append(len(segment))
    spans: list[tuple[int, int]] = []
    for low, high in zip(cuts, cuts[1:], strict=False):
        piece = segment[low:high]
        if not piece.strip():
            continue
        low += len(piece) - len(piece.lstrip())
        high -= len(piece) - len(piece.rstrip())
        spans.append((start + low, start + high))
    parts: list[_Part] = []
    for number, (low, high) in enumerate(spans):
        location = f"A sentence{_section(heading)}."
        if number > 0:
            before = text[spans[number - 1][0] : spans[number - 1][1]]
            location += f' The sentence before it: "{before}"'
        parts.append(_Part(start=low, end=high, location=location))
    return parts


def _ends_with_abbreviation(text: str) -> bool:
    words = text.split()
    return bool(words) and _ABBREVIATION.fullmatch(words[-1]) is not None


def _table_cells(line: str, *, line_start: int, heading: str | None) -> list[_Part]:
    bars = [i for i, char in enumerate(line) if char == "|" and (i == 0 or line[i - 1] != "\\")]
    cells = [(low + 1, high) for low, high in zip(bars, bars[1:], strict=False)]
    if bars and line[bars[-1] + 1 :].strip():
        cells.append((bars[-1] + 1, len(line)))
    if all(_TABLE_SEPARATOR_CELL.match(line[low:high]) for low, high in cells):
        return []
    parts: list[_Part] = []
    for low, high in cells:
        piece = line[low:high]
        if not piece.strip():
            continue
        low += len(piece) - len(piece.lstrip())
        high -= len(piece) - len(piece.rstrip())
        parts.append(
            _Part(
                start=line_start + low,
                end=line_start + high,
                location=f'A table cell{_section(heading)}. Its row: "{line.strip()}"',
            )
        )
    return parts


# ---------------------------------------------------------------------------------------------
# The model's input.


@dataclass(frozen=True)
class _Excerpt:
    origin: str
    text: str
    words: frozenset[str]


_WORD = re.compile(r"\w{4,}")


def _source_excerpts(
    texts: Sequence[SourceText], *, patterns: Sequence[re.Pattern[str]]
) -> list[_Excerpt]:
    """The text around each use of a phrase in the sources, a bounded number of them."""
    excerpts: dict[str, _Excerpt] = {}
    for source in texts:
        view = source.text
        spans = sorted({match.span() for pattern in patterns for match in pattern.finditer(view)})
        for start, end in spans[:_EXCERPTS_PER_SOURCE]:
            low = max(0, start - _EXCERPT_MARGIN)
            high = min(len(view), end + _EXCERPT_MARGIN)
            # Cut at white space, so that no word is cut in two.
            if low > 0 and (space := view.find(" ", low, start)) != -1:
                low = space + 1
            if high < len(view) and (space := view.rfind(" ", end, high)) != -1:
                high = space
            excerpt = " ".join(view[low:high].split())
            excerpt = f"{'…' if low > 0 else ''}{excerpt}{'…' if high < len(view) else ''}"
            if excerpt not in excerpts:
                excerpts[excerpt] = _Excerpt(
                    origin=source.origin,
                    text=excerpt,
                    words=frozenset(word.casefold() for word in _WORD.findall(excerpt)),
                )
            if len(excerpts) >= _EXCERPTS_IN_ALL:
                return list(excerpts.values())
    return list(excerpts.values())


# A name a source gives: a whole quoted value, such as `"name": "…"`, or a list item's label, such
# as `- Name: description`. Group 1 or group 2 is the name.
_NAME_IN_SOURCE = re.compile(
    r'"([^"\n]{1,200})"|^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+([^:\n]{1,200}):', re.MULTILINE
)
# More words than this make a sentence rather than a name.
_MAX_NAME_WORDS = 12


def _source_name_candidates(
    texts: Sequence[SourceText], *, patterns: Sequence[re.Pattern[str]]
) -> list[str]:
    """The names the sources give that hold a phrase, in the sources' own spelling."""
    names: dict[str, None] = {}
    for source in texts:
        for match in _NAME_IN_SOURCE.finditer(source.text):
            name = (match.group(1) or match.group(2) or "").strip()
            if (
                name
                and len(phrase_words(name)) <= _MAX_NAME_WORDS
                and any(pattern.search(name) for pattern in patterns)
            ):
                names.setdefault(name, None)
    return list(names)


def _names_used(part: str, candidates: Sequence[str]) -> list[str]:
    """The candidates that `part` uses, in any case."""
    view = _strip_markup(part)
    return [name for name in candidates if phrase_pattern(name, ignore_case=True).search(view)]


def _closest_excerpts(part: str, excerpts: Sequence[_Excerpt]) -> list[_Excerpt]:
    """The excerpts that share most words with `part`."""
    words = {word.casefold() for word in _WORD.findall(part)}
    ranked = sorted(enumerate(excerpts), key=lambda item: (-len(words & item[1].words), item[0]))
    return [excerpt for _, excerpt in ranked[:_EXCERPTS_PER_PART]]


def _render_parts(
    parts: Sequence[_Flagged],
    *,
    sources: GuardSources,
    names: Sequence[str],
    candidates: Sequence[str],
    excerpts: Sequence[_Excerpt],
    problems: dict[str, tuple[str, str | None]],
) -> str:
    blocks: list[str] = []
    if names:
        listed = "\n".join(f"- {name}" for name in names)
        blocks.append(f"<known_source_names>\n{listed}\n</known_source_names>")
    rendered: list[str] = []
    for number, part in enumerate(parts, start=1):
        lines = [f'<part number="{number}">', f"<location>{part.location}</location>"]
        cited = sources.describe_citations(part.text) if sources.describe_citations else []
        if cited:
            lines.append("<cites>\n" + "\n".join(f"- {line}" for line in cited) + "\n</cites>")
        used = _names_used(part.text, candidates)
        if used:
            listed = "\n".join(f'- "{name}"' for name in used)
            lines.append(f"<names_in_sources>\n{listed}\n</names_in_sources>")
        closest = _closest_excerpts(part.text, excerpts)
        if closest:
            listed = "\n".join(f'- From {excerpt.origin}: "{excerpt.text}"' for excerpt in closest)
            lines.append(f"<source_excerpts>\n{listed}\n</source_excerpts>")
        lines.append(f"<text>{part.text}</text>")
        if part.text in problems:
            problem, last_text = problems[part.text]
            lines.append(f"<problem>Your last answer for this part failed a check. {problem}")
            if last_text:
                lines.append(f'Your last text: "{last_text}"')
            lines.append("</problem>")
        lines.append("</part>")
        rendered.append("\n".join(lines))
    blocks.append("<parts>\n" + "\n\n".join(rendered) + "\n</parts>")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------------------------------------
# Checking and applying an answer.

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# A quotation on one line, in straight, curly or angle double quotation marks; group 1 is its text.
_QUOTED = re.compile(r'["\u201c\u00ab]([^"\u201c\u201d\u00ab\u00bb\n]+)["\u201d\u00bb]')
_QUOTE_MARKS = " \"'“”‘’«»"
# The address of a Markdown link with its title, in its parentheses, or a bare web address.
_LINK_ADDRESS = re.compile(r"(?<=\])\([^)\n]*\)|https?://[^\s)>\]]+")


def _unquoted(use: str) -> str:
    return use.strip().strip(_QUOTE_MARKS)


def _changed_structure(original: str, reworded: str) -> str | None:
    """What a rewording changed that it must keep, or `None` when it kept all of it."""
    if _NUMBER.findall(original) != _NUMBER.findall(reworded):
        return (
            "The reworded part changes, adds, drops or moves a number. Keep each number as it"
            " is, in order."
        )
    if _LINK_ADDRESS.findall(original) != _LINK_ADDRESS.findall(reworded):
        return "The reworded part changes a link address. Keep each link address as it is."
    markers = [marker.text for marker in find_citation_markers(original, glossary=True)]
    if markers != [marker.text for marker in find_citation_markers(reworded, glossary=True)]:
        return "The reworded part changes a citation marker. Keep each marker as it is, in order."
    if original.count("|") != reworded.count("|"):
        return "The reworded part changes the table bars. Keep each bar as it is."
    if reworded.count("\n") > original.count("\n") or re.search(r"\n[ \t]*\n", reworded):
        return "The reworded part adds a line break. Write the part on the lines it had."
    return None


def _drops_a_name(original: str, reworded: str, *, names: Sequence[str]) -> bool:
    """Whether `reworded` writes one of `names`, in its case, fewer times than `original` does."""
    before, after = _strip_markup(original), _strip_markup(reworded)
    for name in names:
        if not phrase_words(name):
            continue
        pattern = phrase_pattern(name, ignore_case=False)
        if len(pattern.findall(after)) < len(pattern.findall(before)):
            return True
    return False


def _names_that_open(text: str, *, names: Sequence[str]) -> list[str]:
    """Each of `names` that opens `text` with a capital first letter, as `text` writes it."""
    view = _strip_markup(text)
    capitalized = [name[:1].upper() + name[1:] for name in names if name[:1].islower()]
    return [name for name in capitalized if phrase_pattern(name, ignore_case=False).match(view)]


def _write_names_as_given(text: str, *, names: Sequence[str]) -> str:
    """`text` with each of `names` that it writes in another case written as `names` gives it.

    Only the case of letters changes: the marks and the separators inside the name stay. A
    capital letter that opens the text stays too, since it opens a sentence, a heading or a cell.
    """
    view, positions = _markup_free_view(text)
    characters = list(text)
    for name in names:
        words = phrase_words(name)
        if not words:
            continue
        body = PHRASE_WORD_SEPARATORS.join(f"({re.escape(word)})" for word in words)
        for match in re.finditer(rf"(?<!\w){body}(?!\w)", view, re.IGNORECASE):
            for number, word in enumerate(words, start=1):
                # A letter whose other case is longer cannot be changed in place.
                if len(match.group(number)) != len(word):
                    continue
                for offset, character in enumerate(word):
                    index = match.start(number) + offset
                    if index == 0 and view[0].isupper():
                        continue
                    characters[positions[index]] = character
    return "".join(characters)


def _patch(
    text: str, *, flagged: Sequence[tuple[_Part, _Flagged]], settled: dict[str, _Settled]
) -> str:
    for part, flag in sorted(flagged, key=lambda item: item[0].start, reverse=True):
        result = settled.get(flag.text)
        if result is not None and result.status == "reworded":
            text = text[: part.start] + result.text + text[part.end :]
    return text


def _sum_usage(usage: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    if not usage:
        return None
    total: dict[str, Any] = {"input_tokens": 0, "output_tokens": 0, "input_token_details": {}}
    cache_read = 0
    for record in usage:
        total["input_tokens"] += record.get("input_tokens", 0)
        total["output_tokens"] += record.get("output_tokens", 0)
        cache_read += (record.get("input_token_details") or {}).get("cache_read", 0)
    total["input_token_details"]["cache_read"] = cache_read
    return total
