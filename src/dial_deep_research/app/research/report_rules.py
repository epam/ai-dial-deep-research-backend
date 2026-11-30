"""The report rules the app enforces itself, without asking a model.

Each rule owns three things that must never drift apart: the instruction the report writer is
given, the check over a finished draft, and the wording of the violation a revision acts on. They
live together in one class, so changing a rule means editing one place and the writer can never be
told something different from what the draft is judged against.

The rules are built once per turn — some from the instance's configuration (the section
structure, the word ceiling), some from nothing at all (the no-hyperlink rule) — and used at two
points: the report node renders their instructions into its system prompt, and
the report-review node runs their checks and prepends the violations to the review model's own
list. The review model is not asked to judge them — it judges what needs a reader.

One prohibition spans both sides. The structure rule tells the writer not to enumerate its sources,
and a `## References` heading fails that rule's own check like any other unexpected heading; a list
written under a sub-heading, under a bold line or under nothing at all is invisible to a heading
comparison, so reporting that is a check of the review model's own.

Only what is decidable from the draft text — or from the draft and what the app itself learned
during the turn — belongs here. The cited query ids are checked against the data-query records the
turn captured, and the cited dataset URNs and document ids against what their servers make
available, through the turn's shared lookups. Whether a section is padded with unsupported text,
whether a citation matches the source it came from, whether an annotation is a banned rating —
those need a reader, and stay with the review model.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

import regex

from dial_deep_research.app_properties import (
    PHRASE_WORD_SEPARATORS,
    ForbiddenPhrase,
    ReportSection,
    phrase_words,
)

from .citation_lookups import CitationLookups
from .citations import (
    cited_data_query_ids,
    cited_dataset_ids,
    cited_document_ids,
    find_hyperlinks,
)
from .data_queries import DataQueryStore
from .prompts import render_report_structure
from .report_length import (
    LENGTH_EXEMPTIONS,
    SECTION_HEADING_LEVEL,
    SECTION_HEADING_PREFIX,
    count_report_words,
    iter_headings,
)


class ReportRule(ABC):
    """One deterministic report rule: what the writer is told, and what the draft is checked for."""

    @abstractmethod
    def writer_instruction(self) -> str:
        """The rule's section of the report writer's system prompt."""

    @abstractmethod
    def violations(self, draft: str) -> list[str]:
        """What this draft breaks, each entry naming what to change. Empty when the rule holds."""


def build_report_rules(
    *,
    sections: Sequence[ReportSection],
    max_words: int,
    references_name: str,
    lookups: CitationLookups,
    forbidden_phrases: Sequence[ForbiddenPhrase] = (),
) -> tuple[ReportRule, ...]:
    """The rules for one turn, in the order they appear in the prompt.

    `lookups` is the turn's shared lookups, which also carry its captured data-query records.
    `forbidden_phrases` is the channel's list; a channel without one gets no rule for it.
    """
    phrase_rules = (
        (ReportForbiddenPhraseRule(phrases=forbidden_phrases),) if forbidden_phrases else ()
    )
    return (
        ReportStructureRule(sections=sections, references_name=references_name),
        ReportLengthRule(max_words=max_words),
        ReportHyperlinkRule(),
        ReportEmojiRule(),
        *phrase_rules,
        ReportDataQueryRule(data_queries=lookups.data_queries),
        ReportDatasetIdRule(lookups=lookups),
        ReportDocumentIdRule(lookups=lookups),
    )


def render_writer_instructions(rules: Sequence[ReportRule]) -> str:
    """The rules' instructions, for the report writer's system prompt. A rule whose instruction
    is empty adds nothing."""
    return "\n\n".join(text for rule in rules if (text := rule.writer_instruction()))


class ReportStructureRule(ReportRule):
    """Every configured section is present, named as configured, in order, as a `##` heading.

    One comparison covers every way that can fail — a missing, extra, renamed, reordered or
    decorated section, and one written at another level — because each of them changes the list of
    `##` headings the draft carries. The violation states both lists and lets the writer find the
    difference, rather than the rule enumerating which kind of mismatch it was.

    The comparison is exact, down to case and decoration: the configuration names the heading the
    report must carry, so `## **Conclusion**` is a heading the reader was not promised.

    The sections it expects are the configured structure entire — the References section is no part
    of it, the app appending that one itself — so the instruction and the check are fed the same
    list and a draft that writes a references section of its own is reported as the extra `##`
    heading it is.

    The heading comparison is the whole of the check, so the prohibition on enumerating sources
    that the instruction also carries is only half enforced here: a `## References` heading fails
    the comparison, while a list under a sub-heading, under a bold line or under no heading at all
    is the review model's to report (see its check 6).
    """

    def __init__(self, *, sections: Sequence[ReportSection], references_name: str) -> None:
        self._sections = list(sections)
        self._references_name = references_name

    def writer_instruction(self) -> str:
        # The section is named rather than merely left off the list: a model writing a research
        # report adds one by habit, and the omission alone would not stop it.
        return _STRUCTURE_INSTRUCTION.format(
            report_structure=render_report_structure(self._sections),
            references_name=self._references_name,
        )

    def violations(self, draft: str) -> list[str]:
        sections_expected = [section.name for section in self._sections]

        headings_found = list(iter_headings(draft))
        headings_found_top_level = [h for h in headings_found if h.level == SECTION_HEADING_LEVEL]
        sections_found = [h.text for h in headings_found_top_level]

        if sections_found == sections_expected:
            return []
        # The lists are rendered as lists: the brackets bound them and the quotes bound each
        # name, so a stray space or a decorated heading is visible in the message.
        return [
            f"The report must carry exactly these `{SECTION_HEADING_PREFIX}` sections, in this"
            f" order, worded exactly this way: {sections_expected}."
            f" It carries: {sections_found}."
        ]


class ReportLengthRule(ReportRule):
    """The report's measured length stays within the configured ceiling.

    The measure is `count_report_words`, so the citations are outside it. The check is the app's
    alone: an over-long draft is revised whatever the review model said, and a review that failed
    to answer at all still leaves this violation behind.
    """

    def __init__(self, *, max_words: int) -> None:
        self._max_words = max_words

    def writer_instruction(self) -> str:
        return _LENGTH_INSTRUCTION.format(
            max_words=self._max_words, length_exemptions=LENGTH_EXEMPTIONS
        )

    def violations(self, draft: str) -> list[str]:
        word_count = count_report_words(draft)
        if word_count <= self._max_words:
            return []
        return [
            _LENGTH_VIOLATION.format(
                word_count=word_count,
                max_words=self._max_words,
                length_exemptions=LENGTH_EXEMPTIONS,
            )
        ]


class ReportHyperlinkRule(ReportRule):
    """The report references a source only by an inline citation, so it carries no hyperlink.

    A hyperlink cites something the research never retrieved, which is what the rule exists to
    prevent. Every form counts: a Markdown link or image, a reference-style link and its
    definition line, a raw HTML anchor or image tag, an autolink, and a bare URL written as
    text — which a Markdown renderer turns back into a link.

    The violation asks for the **sentence** to be rewritten rather than for the URL to be
    deleted, because only the report writer can produce a sentence that still reads well
    without it. Deletion is what the delivery step does to whatever survives to it (see
    `citations.remove_hyperlinks`), and that is a guarantee rather than a repair: this rule is
    where a link is properly fixed, while a version is still available.

    The detection is `citations.find_hyperlinks` — the same function the delivery step removes
    with, so the two can never disagree about what a hyperlink is.
    """

    def writer_instruction(self) -> str:
        return _HYPERLINK_INSTRUCTION

    def violations(self, draft: str) -> list[str]:
        return [
            _HYPERLINK_VIOLATION.format(form=_HYPERLINK_FORMS[link.kind], text=link.text)
            for link in find_hyperlinks(draft)
        ]


class ReportEmojiRule(ReportRule):
    """The report carries no emoji.

    An emoji is a character with the Unicode property `Extended_Pictographic`, which the `regex`
    package matches and the standard `re` module does not, or a flag or a keycap, which are built
    from characters without it. ©, ® and ™ carry the property too, but can appear in a quoted name,
    so they are left out. A match takes along the variation selectors, skin-tone modifiers, tag
    characters and zero-width-joined pictographs that follow it, so the violation quotes the emoji
    as it was written. The property also covers pictographic arrows and symbols such as ↗ and ⚠,
    which a writer may reach for in a trend column, so the writer instruction names them. The check
    cannot tell a quotation from the report's own prose, so it reports an emoji wherever it stands.
    Exclamation marks and slang need a reader, and stay with the blind review.
    """

    def writer_instruction(self) -> str:
        return _EMOJI_INSTRUCTION

    def violations(self, draft: str) -> list[str]:
        found = list(dict.fromkeys(match.group() for match in _EMOJI.finditer(draft)))
        if not found:
            return []
        return [_EMOJI_VIOLATION.format(emojis=", ".join(f"`{emoji}`" for emoji in found))]


class ReportForbiddenPhraseRule(ReportRule):
    """The report carries none of the channel's forbidden phrases.

    A phrase is found whatever its case, and with spaces, line breaks or hyphens between its
    words. Two places keep it: one of the phrase's allowed names, such as the name of a data
    series, and a quotation in double quotation marks that holds more than the phrase itself, so
    that the rule never forces a misquotation. The phrase alone in quotation marks is reported.
    Each phrase gives one violation, which quotes the lines it stands in so that a revision can
    change those lines only.
    """

    def __init__(self, *, phrases: Sequence[ForbiddenPhrase]) -> None:
        self._phrases = tuple(phrases)

    def writer_instruction(self) -> str:
        return _FORBIDDEN_PHRASES_INSTRUCTION.format(
            phrases="\n".join(_render_forbidden_phrase(entry) for entry in self._phrases)
        )

    def violations(self, draft: str) -> list[str]:
        quotations = [match.span(1) for match in _QUOTATION.finditer(draft)]
        found: list[str] = []
        for entry in self._phrases:
            hits = _forbidden_hits(draft, entry=entry, quotations=quotations)
            if not hits:
                continue
            lines = list(dict.fromkeys(_line_of(draft, start) for start, _ in hits))
            found.append(
                _FORBIDDEN_PHRASE_VIOLATION.format(
                    phrase=entry.phrase,
                    count=len(hits),
                    lines="\n".join(f"- {line}" for line in lines),
                    kept=_render_kept(entry),
                )
            )
        return found


class ReportDataQueryRule(ReportRule):
    """Every cited query id is one the turn captured, of a query that returned data.

    Judged on `returned_data` alone, never on the explorer link: a query that returned data is
    usable evidence, the writer cannot see the link, and a missing one costs the citation its pill
    and nothing else. A query without data backs no value, so the only fact its citation can stand
    for is a fact about the dataset, which is what the violation redirects to. The check reads ids
    only: whether a fact is supported by the query it cites needs the tool results.

    The store is read while the turn is still running, which is safe: every tool call has finished
    by the time a report node runs.
    """

    def __init__(self, *, data_queries: DataQueryStore) -> None:
        self._data_queries = data_queries

    def writer_instruction(self) -> str:
        return _DATA_QUERY_INSTRUCTION

    def violations(self, draft: str) -> list[str]:
        found: list[str] = []
        for query_id in cited_data_query_ids(draft):
            record = self._data_queries.records.get(query_id)
            if record is None:
                found.append(_UNKNOWN_QUERY_VIOLATION.format(query_id=query_id))
            elif not record.returned_data:
                found.append(_QUERY_WITHOUT_DATA_VIOLATION.format(query_id=query_id))
        return found


class ReportDatasetIdRule(ReportRule):
    """Every cited dataset URN is one the dataset catalogue carries.

    Valid means available on the server, not seen in a tool response: the app reads attribution
    out of no tool result, so the catalogue is what a URN is checked against. A URN whose lookup
    failed, and every URN on a channel without a dataset server, raises nothing — a false
    violation would make the writer remove a citation the report needs. The writer is told how to
    cite a dataset by the prompt's citation section, so this rule adds no instruction of its own.
    """

    def __init__(self, *, lookups: CitationLookups) -> None:
        self._lookups = lookups

    def writer_instruction(self) -> str:
        return ""

    def violations(self, draft: str) -> list[str]:
        return [
            _UNKNOWN_DATASET_VIOLATION.format(urn=urn)
            for urn in cited_dataset_ids(draft)
            if self._lookups.dataset_known(urn) is False
        ]


class ReportDocumentIdRule(ReportRule):
    """Every cited document id is one the document-metadata resource knows.

    The cited page is not checked. An id whose lookup failed, and every id on a channel without a
    document server, raises nothing, for the reason `ReportDatasetIdRule` gives.
    """

    def __init__(self, *, lookups: CitationLookups) -> None:
        self._lookups = lookups

    def writer_instruction(self) -> str:
        return ""

    def violations(self, draft: str) -> list[str]:
        return [
            _UNKNOWN_DOCUMENT_VIOLATION.format(document_id=document_id)
            for document_id in cited_document_ids(draft)
            if self._lookups.document_known(document_id) is False
        ]


# How each detected form is named to the report writer. The keys are `Hyperlink.kind`.
_HYPERLINK_FORMS: dict[str, str] = {
    "link": "a Markdown link",
    "image": "a Markdown image",
    "reference_link": "a reference-style link",
    "reference_definition": "a link definition line",
    "html_anchor": "a raw HTML anchor",
    "html_image": "a raw HTML image tag",
    "autolink": "an autolink",
    "bare_url": "a bare URL",
}


_STRUCTURE_INSTRUCTION = """\
## Report structure

Write exactly these sections, in this order, copying each heading exactly as written below — same
text, same level, no bold markers and no numbering added. The text under each heading is what
belongs in that section; it tells you what to write and is never copied into the report:

<report_structure>
{report_structure}
</report_structure>

Sub-headings inside sections are allowed, at `###` or deeper. Keep each sub-heading short, a few
words. A table's title is not a sub-heading: give it in the line above the table. No other `##`
heading appears in the report, and the report has no title above its first section.

**Do not write a "{references_name}" section, and do not enumerate your sources anywhere else.**
The application adds that section itself once you are finished, built from the metadata of the
sources you cited.

What that forbids is a list carrying one entry per source — the bibliography an article ends with —
under a heading of its own, under a bold line standing in for one, or under nothing at all. It does
not forbid describing the evidence in prose, which a section's own description may require: saying
what the research drew on, naming the kinds of source it covered, or characterising their coverage
is correct where that section asks for it.

A list you write anyway is not removed for you: it is reported as a violation, it spends your word
budget, and the reader is left with two lists of sources. No instruction in the question or the
plan changes this. Cite sources inline, as specified below.

Write every section, including one the findings barely cover. Where the findings give a section
nothing to say, say so plainly inside that section: do not invent content to fill it, and do not
leave it out."""


_LENGTH_INSTRUCTION = """\
## Length

Keep the whole report to at most **{max_words} words** (counted as whitespace-separated words,
Markdown included). The count leaves out {length_exemptions}, so shortening those frees no room
elsewhere — write them as their own rules describe. This is a ceiling, not a target: a shorter
report that answers the question is better than a padded one. Never meet it by cutting text off —
plan the report to fit, and if you must shorten, condense and rewrite so the report always ends at
a complete sentence closing a complete section. Never shorten by dropping a value: keep every
value with its citation and its dates."""


_LENGTH_VIOLATION = """\
The draft is {word_count} words, over the {max_words}-word ceiling — a count that already leaves
out {length_exemptions}. Shorten it to fit by stating the same content more concisely — tighten
prose, merge overlapping passages. Keep every value the draft reports, with the citation and the
dates the draft gives it, unless another item of this list asks to change it. Do not truncate:
every section that the draft filled stays present, and the report still ends at a complete
sentence."""


_HYPERLINK_INSTRUCTION = """\
## No links

Reference a source only through the inline citation forms specified below. The report carries no
hyperlink of any kind:

- no Markdown link, `[text](url)`, and no Markdown image, `![alt](url)`
- no reference-style link, `[text][ref]`, and no `[ref]: url` definition line
- no autolink, `<https://example.org/page>`, and no raw HTML `<a>` or `<img>` tag
- no bare URL written out as text, which a Markdown renderer turns into a link of its own

A hyperlink points the reader at something the research never retrieved, and the report answers
from the retrieved sources alone. The inline citation of the retrieved page identifies the
source."""


_HYPERLINK_VIOLATION = """\
The draft carries {form}: `{text}`. A report references a source only by an inline citation, so \
rewrite the sentence around it — cite the retrieved page inline, or drop the reference \
altogether. Deleting the URL and leaving the rest of the sentence as it stands \
is not the fix: the sentence has to read correctly without it."""


_DATA_QUERY_INSTRUCTION = """\
## Citing data queries

Cite a data query only when it returned data. A data-query tool also reports ids for queries that
returned nothing: a query it constructed and did not execute, the query it offers for each
candidate dataset when it asks for a dataset to be selected, and an executed query whose result was
empty. Never cite such an id: a query that returned nothing backs no value, so no fact can come
from it."""


_UNKNOWN_QUERY_VIOLATION = """\
The draft cites `[data_query {query_id}]`, but no tool reported a query with the id \
`{query_id}`. Correct it to the id exactly as the data-query tool reported it for the query the \
fact came from."""


_QUERY_WITHOUT_DATA_VIOLATION = """\
The draft cites `[data_query {query_id}]`, but that query returned no data, and only a data query \
that returned data may be cited. Where the statement is about the dataset itself — its last \
update, its structure, what it covers or does not cover — cite the dataset as `[dataset <urn>]` \
instead. Otherwise drop the citation, or drop the statement when nothing else in the report \
supports it."""


_UNKNOWN_DATASET_VIOLATION = """\
The draft cites `[dataset {urn}]`, but no dataset with the identifier `{urn}` exists. Cite the \
dataset by its URN exactly as the dataset tool reported it — whole, with its punctuation and \
version."""


_UNKNOWN_DOCUMENT_VIOLATION = """\
The draft cites document {document_id}, but no document with the id {document_id} exists. Cite \
the document by its id exactly as the search tool reported it for the document the fact came \
from."""


# A pictograph, then what may follow it as part of the same emoji: variation selectors (U+FE0E,
# U+FE0F), skin-tone modifiers, and the tag characters that end a subdivision flag such as
# England's; then any further pictograph joined by a zero-width joiner (U+200D), such as a family
# emoji. A skin-tone modifier also counts alone. Two emoji kinds are built from characters without
# the property: a flag, which is a pair of regional-indicator letters, and a keycap, which is a
# digit, `#` or `*` followed by U+20E3. Each is matched on its own.
_EMOJI = regex.compile(
    r"(?![\u00a9\u00ae\u2122])\p{Extended_Pictographic}"
    r"(?:[\ufe0e\ufe0f]|\p{Emoji_Modifier}|[\U000E0020-\U000E007E]+\U000E007F)*"
    r"(?:\u200d\p{Extended_Pictographic}(?:[\ufe0e\ufe0f]|\p{Emoji_Modifier})*)*"
    r"|\p{Emoji_Modifier}"
    r"|\p{Regional_Indicator}{2}"
    r"|[0-9#*]\ufe0f?\u20e3"
)


def _words_pattern(text: str) -> regex.Pattern[str]:
    """`text` as whole words, in any case, with spaces, line breaks or hyphens between them."""
    body = PHRASE_WORD_SEPARATORS.join(regex.escape(word) for word in phrase_words(text))
    return regex.compile(rf"(?<!\w){body}(?!\w)", regex.IGNORECASE)


# A quotation on one line, in straight or in curly double quotation marks; group 1 is its text.
_QUOTATION = regex.compile(r'["\u201c]([^"\u201c\u201d\n]+)["\u201d]')


def _forbidden_hits(
    draft: str, *, entry: ForbiddenPhrase, quotations: Sequence[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Where `entry`'s phrase stands in `draft` outside its allowed names and outside quotations."""
    names = [
        match.span()
        for name in entry.allowed_names
        for match in _words_pattern(name).finditer(draft)
    ]
    hits: list[tuple[int, int]] = []
    for match in _words_pattern(entry.phrase).finditer(draft):
        start, end = match.span()
        if any(low <= start and end <= high for low, high in names):
            continue
        # A quotation that holds only the phrase quotes no source, so it is reported.
        if any(
            low <= start and end <= high and (low, high) != (start, end) for low, high in quotations
        ):
            continue
        hits.append((start, end))
    return hits


def _line_of(draft: str, position: int) -> str:
    start = draft.rfind("\n", 0, position) + 1
    end = draft.find("\n", position)
    return draft[start : end if end != -1 else len(draft)].strip()


def _render_names(names: Sequence[str]) -> str:
    return ", ".join(f'"{name}"' for name in names)


def _render_forbidden_phrase(entry: ForbiddenPhrase) -> str:
    line = f'- "{entry.phrase}"'
    if entry.allowed_names:
        line += f". It stays inside these names: {_render_names(entry.allowed_names)}"
    return line


def _render_kept(entry: ForbiddenPhrase) -> str:
    kept = "The phrase stays only inside a quotation from a source in double quotation marks"
    if entry.allowed_names:
        kept += f", and inside these names: {_render_names(entry.allowed_names)}"
    return kept + "."


_FORBIDDEN_PHRASES_INSTRUCTION = """\
## Forbidden phrases

Do not write these phrases anywhere in the report: not in prose, headings, lists or tables. The
application looks for each one whatever its case, and with spaces or hyphens between its words.

{phrases}

A quotation from a source, in double quotation marks, keeps the phrase as the source wrote it."""

_FORBIDDEN_PHRASE_VIOLATION = """\
The draft contains the forbidden phrase "{phrase}" {count} time(s), in these lines:
{lines}
Reword each of these lines so that the phrase is gone, and change nothing else in them. {kept}"""

_EMOJI_INSTRUCTION = """\
## No emojis

Do not use emojis anywhere in the report: not in prose, headings, lists or tables. Pictographic
arrows and symbols, such as ↗, ⬆, ✔ and ⚠, count as emojis."""

_EMOJI_VIOLATION = """\
The draft contains these emojis: {emojis}. Remove each one. If an emoji stands for a word, such as a
check mark for "yes", write the word."""
