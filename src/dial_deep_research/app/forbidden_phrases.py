"""Replacing a client rule's forbidden phrases in the text Deep Research writes for its user: the
report it delivers, the research query and the plan it records, and the research status lines (see
the forbidden-phrases spec).

Code finds each use of a phrase and writes the replacement. A use stays as written only inside
markup: a link address or a citation marker. Every other use is replaced, a cited publication
title included.

1. Find. A **candidate** is a phrase's words, whole, in any case, with white space, hyphens or
   dashes between them, also where Markdown emphasis splits them (`**jobless** rate`). The search
   runs on the text with the emphasis marks left out, and each match is mapped back to the span of
   the original text from its first letter to its last.
2. Leave out. A candidate wholly inside a link address or a citation marker stays.
3. Replace. The replacement copies the candidate's capitals and hyphenation, and moves the
   emphasis marks inside the span to the edge they belong to.

Nothing here fails a turn: an error leaves the text as given and logs a WARNING.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from dial_deep_research.app.research.citations import find_citation_markers
from dial_deep_research.app_properties import (
    PHRASE_WORD_SEPARATOR_CHARS,
    ForbiddenPhrase,
    QualityRule,
    phrase_words,
)

logger = logging.getLogger(__name__)

# The Markdown emphasis and code marks, which may stand anywhere between and around a phrase's words.
_MARK_CHARS = frozenset("*_~`")
_MARK_RUN_RE = re.compile(r"[*_~`]+")
_SEPARATOR = rf"(?:[{PHRASE_WORD_SEPARATOR_CHARS}]|&nbsp;)+"
_HYPHEN_CHARS = frozenset("-­‐‑‒–—―")
# The start of a line that begins a block of its own: a list item, a quotation line, a heading, a
# table row or a code fence. A phrase never runs across a line break into such a line.
_BLOCK_START_RE = re.compile(r"[ \t]*(?:[-*+][ \t]|\d+[.)][ \t]|>|#|\||```|~~~)")
# A heading is one line, so a phrase never runs across the line break that ends one.
_HEADING_RE = re.compile(r"[ \t]*#")
# A Markdown link destination, with or without angle brackets, and a bare web address.
_LINK_DESTINATION_RE = re.compile(r"\]\(\s*(<[^>\n]*>|[^)\s]*)")
_BARE_URL_RE = re.compile(r"https?://[^\s<>()\[\]]+", re.IGNORECASE)


class Target(StrEnum):
    """A text the replacement runs on. The value names it in log records."""

    REPORT = "report"
    QUERY = "query"
    PLAN = "plan"
    STATUS = "status"


def forbidden_phrases_of(rules: Iterable[QualityRule]) -> list[ForbiddenPhrase]:
    """Every forbidden phrase that these rules set, in the order the rules list them."""
    return [phrase for rule in rules for phrase in rule.forbidden_phrases]


@dataclass(frozen=True)
class Candidate:
    """One use of a forbidden phrase: its span in the original text, and its words and separators
    as written there, with the emphasis marks left out."""

    start: int
    end: int
    phrase: ForbiddenPhrase
    words: tuple[str, ...]
    separators: tuple[str, ...]


def _phrase_pattern(phrase: ForbiddenPhrase) -> re.Pattern[str]:
    """The phrase's words as whole words, in any case, one group each, with separators between."""
    body = _SEPARATOR.join(f"({re.escape(word)})" for word in phrase_words(phrase.phrase))
    # A letter or a digit next to the first or the last word makes the match part of a longer word.
    return re.compile(rf"(?<![^\W_]){body}(?![^\W_])", re.IGNORECASE)


def _without_marks(text: str) -> tuple[str, list[int]]:
    """The text with the emphasis marks left out, and the original position of each character."""
    positions = [position for position, char in enumerate(text) if char not in _MARK_CHARS]
    return "".join(text[position] for position in positions), positions


def _separator_allowed(*, text: str, view: str, positions: list[int], start: int, end: int) -> bool:
    """Whether the separator at `view[start:end]` stays inside one paragraph, list item or cell."""
    separator = view[start:end]
    breaks = separator.count("\n")
    if breaks == 0:
        return True
    if breaks > 1:
        return False
    line_break = positions[start + separator.index("\n")]
    line_start = text.rfind("\n", 0, line_break) + 1
    if _HEADING_RE.match(text, line_start) is not None:
        return False
    return _BLOCK_START_RE.match(text, line_break + 1) is None


def find_candidates(text: str, *, phrases: Sequence[ForbiddenPhrase]) -> list[Candidate]:
    """Every candidate of these phrases in the text, in text order."""
    if not phrases:
        return []
    view, positions = _without_marks(text)
    found: list[Candidate] = []
    for phrase in phrases:
        for match in _phrase_pattern(phrase).finditer(view):
            groups = range(1, (match.lastindex or 0) + 1)
            gaps = [(match.end(group), match.start(group + 1)) for group in groups[:-1]]
            if not all(
                _separator_allowed(text=text, view=view, positions=positions, start=a, end=b)
                for a, b in gaps
            ):
                continue
            found.append(
                Candidate(
                    start=positions[match.start()],
                    end=positions[match.end() - 1] + 1,
                    phrase=phrase,
                    words=tuple(match.group(group) for group in groups),
                    separators=tuple(view[a:b] for a, b in gaps),
                )
            )
    found.sort(key=lambda candidate: candidate.start)
    # Phrases that share a word are not supported; this only keeps two matches from overlapping.
    candidates: list[Candidate] = []
    for candidate in found:
        if not candidates or candidate.start >= candidates[-1].end:
            candidates.append(candidate)
    return candidates


def protected_spans(text: str, *, glossary: bool) -> list[tuple[int, int]]:
    """The spans of markup in which a candidate stays: link addresses and citation markers.

    `glossary` also reads the `[glossary <term>]` marker, as the citation step does on a channel
    that configures a glossary.
    """
    spans = [match.span(1) for match in _LINK_DESTINATION_RE.finditer(text)]
    spans.extend(match.span() for match in _BARE_URL_RE.finditer(text))
    spans.extend(
        (marker.start, marker.end) for marker in find_citation_markers(text, glossary=glossary)
    )
    return spans


def _is_protected(candidate: Candidate, *, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start <= candidate.start and candidate.end <= end for start, end in spans)


def _split_candidates(
    text: str, *, phrases: Sequence[ForbiddenPhrase], glossary: bool
) -> tuple[list[Candidate], list[Candidate]]:
    """The candidates that stay inside markup, and the others."""
    candidates = find_candidates(text, phrases=phrases)
    if not candidates:
        return [], []
    spans = protected_spans(text, glossary=glossary)
    stayed = [candidate for candidate in candidates if _is_protected(candidate, spans=spans)]
    others = [candidate for candidate in candidates if not _is_protected(candidate, spans=spans)]
    return stayed, others


def _capitalised(word: str) -> str:
    return word[:1].upper() + word[1:]


def _cased_replacement(candidate: Candidate) -> list[str]:
    """The replacement's words, with the capitals the candidate's case pattern asks for."""
    words = candidate.phrase.replacement.split()
    letters = [char for word in candidate.words for char in word if char.isalpha()]
    if len(letters) >= 2 and all(char.isupper() for char in letters):
        return [word.upper() for word in words]
    # Only a first letter changes, so an acronym in the replacement keeps its capitals.
    if len(candidate.words) >= 2 and all(word[:1].isupper() for word in candidate.words):
        return [_capitalised(word) for word in words]
    if candidate.words[0][:1].isupper():
        return [_capitalised(words[0]), *words[1:]]
    return words


def _can_be_emphasis(text: str, start: int, end: int) -> bool:
    """Whether the mark run `text[start:end]` can open or close an emphasis.

    A run with white space or the line start on its left and white space or the line end on its
    right is literal, such as a `* ` list bullet or a multiplication sign, and so is an underscore
    run inside a word.
    """
    left = text[start - 1] if start > 0 else "\n"
    right = text[end] if end < len(text) else "\n"
    if left.isspace() and right.isspace():
        return False
    return not (text[start] == "_" and left.isalnum() and right.isalnum())


def _moved_marks(text: str, *, candidate: Candidate) -> tuple[str, str]:
    """The emphasis mark runs inside the candidate's span, as the runs that open and the runs that
    close an emphasis.

    Two consecutive runs of the same marks are dropped as a pair: they either split one emphasis in
    two (`*jobless* *rate*`) or emphasise only a part of the candidate (`job**less** rate`). Of the
    runs left, a run that directly follows a letter or a digit and stands before a character that is
    not one closes an emphasis, and a run that follows a character that is not a letter or a digit
    opens one. A run inside a word has a letter or a digit on both sides, so it faces the way its
    partner asks: it closes when the same run stands open before the span on its line, which is
    when the emphasis runs there, outside markup, hold it an odd number of times (`**job**less rate`,
    `job**less rate**`).
    """
    runs: list[tuple[str, int, int]] = []
    for match in _MARK_RUN_RE.finditer(text, candidate.start, candidate.end):
        if runs and runs[-1][0] == match.group():
            runs.pop()
            continue
        runs.append((match.group(), match.start(), match.end()))
    opening: list[str] = []
    closing: list[str] = []
    before: list[str] | None = None
    for run, start, end in runs:
        after_word = text[start - 1].isalnum()
        before_word = end < len(text) and text[end].isalnum()
        if after_word and before_word:
            if before is None:
                line_start = text.rfind("\n", 0, candidate.start) + 1
                spans = protected_spans(text, glossary=True)
                before = [
                    match.group()
                    for match in _MARK_RUN_RE.finditer(text, line_start, candidate.start)
                    if _can_be_emphasis(text, match.start(), match.end())
                    and not any(a <= match.start() < b for a, b in spans)
                ]
            closes = before.count(run) % 2 == 1
        else:
            closes = after_word
        (closing if closes else opening).append(run)
    return "".join(opening), "".join(closing)


def replacement_text(text: str, *, candidate: Candidate) -> str:
    """What replaces the candidate's span: the cased replacement, its marks moved to the edges."""
    words = _cased_replacement(candidate)
    hyphenated = len(candidate.words) >= 2 and all(
        separator and set(separator) <= _HYPHEN_CHARS for separator in candidate.separators
    )
    if hyphenated:
        replacement = "-".join(words)
    else:
        # The configured spacing stays: only the words change their case.
        configured = iter(words)
        replacement = re.sub(
            r"\S+", lambda _: next(configured), candidate.phrase.replacement.strip()
        )
    opening, closing = _moved_marks(text, candidate=candidate)
    return f"{opening}{replacement}{closing}"


def apply_replacements(text: str, *, candidates: Sequence[Candidate]) -> str:
    """The text with each candidate's span replaced, and every other character as it was."""
    # From the last span to the first, so each earlier span keeps its offsets.
    for candidate in sorted(candidates, key=lambda candidate: candidate.start, reverse=True):
        text = (
            text[: candidate.start]
            + replacement_text(text, candidate=candidate)
            + text[candidate.end :]
        )
    return text


@dataclass
class _Counts:
    candidates: int = 0
    stayed: int = 0
    replaced: int = 0


def _log_replaced(*, target: Target, counts: _Counts, duration: float) -> None:
    """The replacement's INFO record for one target: counts only, never a phrase or any text."""
    logger.info(
        "Forbidden phrases replaced: target=%s candidates=%d stayed=%d replaced=%d"
        " duration=%.2fs",
        target,
        counts.candidates,
        counts.stayed,
        counts.replaced,
        duration,
    )


def _warn_replacement_failed(*, target: Target, error: Exception) -> None:
    logger.warning(
        "Forbidden-phrase replacement failed, the text goes on as given: target=%s error=%s",
        target,
        type(error).__name__,
    )


def replace_in_texts(
    texts: Sequence[str],
    *,
    phrases: Sequence[ForbiddenPhrase],
    target: Target,
    glossary: bool = False,
) -> list[str]:
    """The texts with every candidate outside markup replaced, logged as one record for `target`.

    `glossary` says whether the channel configures a glossary, which makes `[glossary <term>]` a
    citation marker; only the report carries citation markers. Never raises: on an error every
    text goes on as given.
    """
    if not phrases:
        return list(texts)
    started_at = time.monotonic()
    try:
        counts = _Counts()
        replaced_texts: list[str] = []
        for text in texts:
            stayed, others = _split_candidates(text, phrases=phrases, glossary=glossary)
            counts.candidates += len(stayed) + len(others)
            counts.stayed += len(stayed)
            counts.replaced += len(others)
            replaced_texts.append(apply_replacements(text, candidates=others))
    except Exception as error:
        _warn_replacement_failed(target=target, error=error)
        return list(texts)
    if counts.candidates:
        _log_replaced(target=target, counts=counts, duration=time.monotonic() - started_at)
    return replaced_texts
