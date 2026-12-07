"""Turning a delivered report's citation markers into DIAL inline citation annotations.

Pure functions over strings — no DIAL objects, no LangChain, no I/O — so every rule below is
testable without a server, a model or a browser. Two callers share them: the research turn's
delivery step, and the annotations demo completion. A behaviour shown in the demo is therefore
the behaviour a real report gets.

The delivered text is produced by three alterations, in this order:

1. `remove_hyperlinks`, which leaves nothing in the report pointing the reader outward.
2. the citation conversion — `cited_document_ids` and `cited_dataset_urns` over the link-free
   text, the documents' URLs and titles and the datasets' catalogue records resolved for what
   they report, then `convert_citations` with the turn's captured data-query records — which
   replaces each convertible marker with a marker tag and returns the annotations that claim
   those tags.
3. the References section, built by `references.py` from the same resolved metadata and appended
   to the converted text. That module takes three things from this one for a row that opens its
   source: whether the source can be opened (`convertible_document`, `convertible_dataset` — the
   conditions inline citations convert on), the tag its first cell carries (`marker_tag`), and
   the annotation claiming that tag (`build_row_annotation`).

A citation's labels are a leading part naming the source and a fixed trailing part saying what
kind of source it is: `<publication title>, page <ix>` for a document, `<dataset name> dataset`
for a dataset, and the same for a data query, named by the dataset it ran against. A lookup that
resolved nothing changes only the leading part — `doc <id>` for a document, the dataset's URN for
a dataset — so the cost of missing metadata is a plainer pill rather than a missing one, and no
label tells the reader which citations fell back.

The order is fixed so the outcome is deterministic. It also keeps the marker parser free of any
rule about a bracket followed by `(`: a Markdown link written `[doc 1 overview](url)` reaches the
parser as the bare label `doc 1 overview`, which matches no marker.

Each kind of citation becomes a pill on its own condition — a document when it has a PDF URL the
reader can open, a dataset when the catalogue reported a page a browser can open, a data query
when the turn captured a data explorer link for it — and keeps its marker text when the condition
fails, so the failure mode is a missing pill and never a lost
citation. Where in the Markdown the marker stands is not a condition: the client parses a marker
tag wherever it appears — a paragraph, a list item, a table cell, a heading, a blockquote. The
exception is code, where Markdown parses no raw HTML: a marker inside a fenced block or a code
span becomes a tag the reader sees as text.
"""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from dial_deep_research.app.glossary import normalize_term
from dial_deep_research.app.research.data_queries import DataQueryRecord
from dial_deep_research.app.research.web_urls import is_web_url
from dial_deep_research.app_properties import DEFAULT_DATA_QUERY_CARD_FILTER_MAX_LINE_CHARS

# The tag written at each converted citation, and the tag name every annotation's selector
# carries. The client rewrites a tag whose id an annotation claims into a pill, and shows a tag
# no annotation claims as text. Note the asymmetry the client's contract fixes: the tag's
# attribute is `data-id`, while the selector's field naming the same value is `id`.
CITATION_TAG_NAME = "cit"

PDF_MIME_TYPE = "application/pdf"

# What a dataset or data-query citation's source is: a page on the web rather than a file. The
# client branches on this string twice — it routes only `application/pdf` into its document viewer,
# and it offers the open-in-browser action, the one action that reaches a page, only for an HTML
# type.
DATASET_MIME_TYPE = "text/html"

# What marks a title the pill shows only part of. One character, so it costs the caller's
# budget as little as possible.
_ELLIPSIS = "…"

# The word every dataset label ends with. A dataset's name is often a bare noun phrase that says
# nothing about what kind of source it is, and a URN says less still.
_DATASET_LABEL_SUFFIX = " dataset"

# The three inline citation forms the report is written in (see the research-execution
# capability).
# The document form takes a positive integer id and a positive integer page, because both halves
# are used: the id is what the file-sharing tool is asked for, and the page is what the reader is
# scrolled to. Anything else in the brackets is left as text — a page range, a non-numeric id, a
# page-less document citation, a nested bracket — because conversion acts only on the defined
# form. This is deliberately stricter than `report_length._CITATION_RE`, which errs the other way:
# matching too much only keeps citation text out of a word count, while matching too much here
# would claim a pill for something that is not a citation.
# `document` is accepted beside `doc` as a guard against one predictable mistake, not as a second
# report format: a retrieval server's own attribution may read `[Document 12, Page 1]`, which is
# close enough to the report's form that the writer may copy it through instead of translating it.
# Rejecting the copy would cost that citation its pill silently.
_DOCUMENT_MARKER = r"\[[ \t]*doc(?:ument)?[ \t]+(?P<doc_id>[1-9][0-9]*)[ \t]*,[ \t]*page[ \t]+(?P<page>[1-9][0-9]*)[ \t]*\]"  # noqa: E501
# A dataset id is not an integer but a URN, the string the dataset server reports for that
# dataset — such as `IMF:WEO(1.0.0)`. Every character of it is part of the identifier, so the
# pattern accepts anything but a bracket or a newline and the colon and parenthesised version
# survive parsing unchanged. The id is matched against the catalogue verbatim (see
# **source-attribution**), which is why nothing here trims, folds or decodes it.
_DATASET_MARKER = r"\[[ \t]*dataset[ \t]+(?P<dataset_id>[^\[\]\n]+?)[ \t]*\]"
# A query id is the opaque string the data-query tool reports for a query. It is parsed like a
# URN, and for the same reason: it is matched against the captured records verbatim, and holding
# it to one server's current spelling would make this parser depend on how that server names ids.
_DATA_QUERY_MARKER = r"\[[ \t]*data_query[ \t]+(?P<data_query_id>[^\[\]\n]+?)[ \t]*\]"
_MARKER_RE = re.compile(f"{_DOCUMENT_MARKER}|{_DATASET_MARKER}|{_DATA_QUERY_MARKER}", re.IGNORECASE)
# The glossary form, read only on a channel that configures a glossary: elsewhere the same text is
# no citation and is delivered as written. The term is read like a URN, anything but a bracket or a
# newline, so a term containing a square bracket cannot be cited.
_GLOSSARY_MARKER = r"\[[ \t]*glossary[ \t]+(?P<glossary_term>[^\[\]\n]+?)[ \t]*\]"
_MARKER_WITH_GLOSSARY_RE = re.compile(
    f"{_DOCUMENT_MARKER}|{_DATASET_MARKER}|{_DATA_QUERY_MARKER}|{_GLOSSARY_MARKER}", re.IGNORECASE
)

# What may stand between two markers of one run, matched in full. No newline: a citation on the
# next line supports a different statement, as does one after a full stop or a word.
_RUN_SEPARATOR_RE = re.compile(r"[ \t,;]*")


class CitationMarker(BaseModel):
    """One citation marker found in report text, and the span it occupies.

    Which fields are filled says which form the marker was written in: a document marker
    carries the document id and the cited page, a dataset marker carries the URN alone — a
    dataset citation names no location inside what it cites — a data-query marker carries
    the query id alone, and a glossary marker the term, its surrounding whitespace trimmed.
    """

    start: int
    end: int
    text: str
    document_id: int | None = None
    page: int | None = None
    dataset_id: str | None = None
    data_query_id: str | None = None
    glossary_term: str | None = None


class DatasetSource(BaseModel):
    """What the catalogue reported about one cited dataset.

    The pill's three fields travel together because they arrive together, in one record of one
    answer: a URL without the name it belongs to could label a pill with the wrong dataset. Each
    of the three is optional, and each absence costs one thing: `url` is what makes the citation
    convertible, so a record without one is cited as text and still listed in the report's
    References section; a record with no usable name is labelled from the URN; one with no date
    carries one fewer fact on its card. `raw_fields` is that same record unread, which a
    References row needs and a pill never looks at.
    """

    model_config = ConfigDict(frozen=True)

    # The URL the pill and the References row open: the dataset's data explorer link when the
    # result's `_meta` reported a usable one, and the record's own `url` otherwise. `None` where
    # neither is a URL a browser can open: an unusable URL is normalized away at the boundary, so a
    # record read from a catalogue never carries a URL the client could not follow.
    url: str | None = None
    name: str | None = None
    # Carried exactly as the tool reported it — the app is not the authority on what a server's
    # value means, so it is neither reformatted nor rendered as a relative phrase.
    last_updated: str | None = None
    # The record as the catalogue reported it, whole and unvalidated, which is what a References
    # row reads its configured columns out of: those columns are configured per channel, so a cell
    # may read a key this model does not name. The three fields above are the pill's own view of
    # the same record — named by the contract, and normalized where the pill needs them to be,
    # which the raw record is not, so the two can report the same fact differently.
    raw_fields: dict[str, Any] = Field(default_factory=dict)


class HtmlTagSelector(BaseModel):
    """Where the pill goes: the marker tag in the text carrying this `id` as its `data-id`."""

    type: Literal["html_tag"] = "html_tag"
    tag: str
    id: str


class AnnotationTarget(BaseModel):
    selector: HtmlTagSelector


class PdfPageSelector(BaseModel):
    """The cited page, as a zero-size box: it scrolls the viewer to the page and draws nothing."""

    type: Literal["pdf_bbox"] = "pdf_bbox"
    page: int
    x1: int = 0
    y1: int = 0
    x2: int = 0
    y2: int = 0


class AnnotationAttachment(BaseModel):
    """What the citation opens: its media type, its address, and the label the pill shows.

    The type is stated per citation rather than defaulted, because it is what the client
    branches on: `application/pdf` for a cited document, whose URL is the file the file-sharing
    tool shared, and `text/html` for a cited dataset, whose URL is a page on the web.
    """

    type: str
    url: str
    title: str


class AnnotationSource(BaseModel):
    type: Literal["attachment"] = "attachment"
    attachment: AnnotationAttachment


class AnnotationBody(BaseModel):
    """The pill's content: its popup label, the source it opens, and what it says about it.

    Both optional fields are absent on exactly one kind of citation, and `send_annotations`
    dumps the payload with `exclude_none=True` so an absent field never travels as an explicit
    null. Any later field that is meaningfully null on the wire has to revisit that dump.

    A document citation carries `selector` and no `quote`: the page is what a reader is scrolled
    to, and the app does not hold the cited passage's text. A dataset citation carries neither:
    it names no location inside what it cites, and its name and currency are in the title. A
    data-query citation carries `quote` and no `selector`: the field the client reserves for a
    passage is where the query's filter goes.
    """

    title: str
    source: AnnotationSource
    selector: PdfPageSelector | None = None
    quote: str | None = None


class Annotation(BaseModel):
    """One entry of `custom_content.annotations`.

    `index` is required and unique across the array: the client merges streaming deltas by it,
    and two annotations sharing one tag id with no index are treated as a single source.
    """

    index: int
    target: AnnotationTarget
    body: AnnotationBody


class ConvertibleDocumentCitation(BaseModel):
    """A document the reader can open: the document, the page it opens at, and the URL.

    For an inline citation the page is the one its marker names; for a References row it is the
    document's first page, since a row names the whole document.
    """

    document_id: int
    page: int
    url: str

    @property
    def source_key(self) -> tuple[str, ...]:
        """What makes this one source. A document server attributes per page, so the page is
        part of the identity: two pages of one publication are two sources."""
        return ("document", str(self.document_id), str(self.page))


class ConvertibleDatasetCitation(BaseModel):
    """A dataset citation its condition holds for: the URN it names, and what the catalogue said.

    `url` is carried beside the record rather than read back out of it, because being convertible
    is exactly having one: the record's own `url` is optional, and this one is not.
    """

    dataset_id: str
    url: str
    source: DatasetSource

    @property
    def source_key(self) -> tuple[str, ...]:
        """What makes this one source. A dataset server attributes to the dataset, and there is
        no finer level for two citations of it to differ at."""
        return ("dataset", self.dataset_id)


class ConvertibleDataQueryCitation(BaseModel):
    """A data-query citation its condition holds for: the query, and where it opens.

    `url` is the data explorer link the turn captured for the query, never its dataset's page.
    `urn` is the dataset the query ran against, when the query reported one, and `source` what the
    catalogue said about that dataset, when it said anything: both only label the citation.
    """

    query_id: str
    url: str
    urn: str | None
    record: DataQueryRecord
    source: DatasetSource | None = None

    @property
    def source_key(self) -> tuple[str, ...]:
        """What makes this one source: the query. Two queries of one dataset cite different data,
        and each opens its own."""
        return ("data_query", self.query_id)


# One source the reader can open, which is what an annotation is emitted for: an inline citation
# the conversion folds into a pill, or a References row. Separate models rather than one widened
# model: the kinds share no field beyond the URL buried in each, and most fields of a merged
# model would be `None` in every instance.
ConvertibleCitation = (
    ConvertibleDocumentCitation | ConvertibleDatasetCitation | ConvertibleDataQueryCitation
)


class CitationConversion(BaseModel):
    """What the conversion produced: the delivered text, its annotations, and what it counted."""

    text: str
    annotations: list[Annotation]
    # Citation markers still standing in `text`, in whatever form the writer wrote them — the
    # ones whose document resolved no PDF URL, whose dataset resolved no page URL, and whose query
    # has no data explorer link.
    markers_left: int


class Hyperlink(BaseModel):
    """One hyperlink found in a draft: what kind it is, and the text it was written as."""

    kind: Literal[
        "link",
        "image",
        "reference_link",
        "reference_definition",
        "html_anchor",
        "html_image",
        "autolink",
        "bare_url",
    ]
    text: str


class HyperlinkRemoval(BaseModel):
    """The link-free text, and every hyperlink taken out of it."""

    text: str
    hyperlinks: list[Hyperlink]

    @property
    def removed(self) -> int:
        return len(self.hyperlinks)


def find_citation_markers(text: str, *, glossary: bool = False) -> list[CitationMarker]:
    """Every citation marker in the text, in the order it appears.

    `glossary` also reads the `[glossary <term>]` form, which only a channel that configures a
    glossary cites with.
    """
    markers: list[CitationMarker] = []
    pattern = _MARKER_WITH_GLOSSARY_RE if glossary else _MARKER_RE
    for match in pattern.finditer(text):
        if _sits_in_another_bracket(text, match):
            continue
        term = match.groupdict().get("glossary_term")
        doc_id = match.group("doc_id")
        markers.append(
            CitationMarker(
                start=match.start(),
                end=match.end(),
                text=match.group(0),
                document_id=int(doc_id) if doc_id is not None else None,
                page=int(match.group("page")) if doc_id is not None else None,
                # Taken exactly as written: the URN is matched against the catalogue verbatim, and
                # the query id against the captured records.
                dataset_id=match.group("dataset_id"),
                data_query_id=match.group("data_query_id"),
                glossary_term=term.strip() if term is not None else None,
            )
        )
    return markers


def cited_glossary_terms(text: str) -> list[str]:
    """The distinct glossary terms the text cites, in report order, each as first written.

    Two markers whose terms match once trimmed and case-folded are one cited term.
    """
    terms: dict[str, str] = {}
    for marker in find_citation_markers(text, glossary=True):
        if marker.glossary_term is not None:
            terms.setdefault(normalize_term(marker.glossary_term), marker.glossary_term)
    return list(terms.values())


def glossary_group(terms: Sequence[str]) -> str:
    """The readable form one run's glossary citations are delivered in, `""` for no term.

    `(<term> - glossary term)` for one distinct term, and `("<term 1>", "<term 2>" - glossary
    terms)` for several, in the order the run cited them.
    """
    distinct: dict[str, str] = {}
    for term in terms:
        distinct.setdefault(normalize_term(term), term)
    names = list(distinct.values())
    if not names:
        return ""
    if len(names) == 1:
        return f"({names[0]} - glossary term)"
    quoted = ", ".join(f'"{name}"' for name in names)
    return f"({quoted} - glossary terms)"


def _sits_in_another_bracket(text: str, match: re.Match[str]) -> bool:
    """Whether a bracket pair of someone else's markup encloses this marker.

    The marker pattern already refuses a bracket inside the marker; this refuses one around it,
    so `[[doc 101, page 3]]` keeps its text rather than delivering a pill between two stray
    brackets. Two markers written back to back are unaffected: what stands next to each of them
    is the other's bracket of the opposite kind.
    """
    before = text[match.start() - 1] if match.start() > 0 else ""
    after = text[match.end()] if match.end() < len(text) else ""
    return before == "[" or after == "]"


def cited_document_ids(text: str) -> list[int]:
    """The distinct document ids the text cites, in report order.

    Every one of them is asked for a URL: a citation becomes a pill wherever it stands, so no
    document is cited only in places that cannot carry one.
    """
    ids: list[int] = []
    for marker in find_citation_markers(text):
        if marker.document_id is None or marker.document_id in ids:
            continue
        ids.append(marker.document_id)
    return ids


def cited_dataset_ids(text: str) -> list[str]:
    """The distinct dataset URNs the text cites, in report order.

    Each is carried exactly as the report writer wrote it, because it is compared to the
    catalogue's own ids character for character.
    """
    ids: list[str] = []
    for marker in find_citation_markers(text):
        if marker.dataset_id is None or marker.dataset_id in ids:
            continue
        ids.append(marker.dataset_id)
    return ids


def cited_data_query_ids(text: str) -> list[str]:
    """The distinct query ids the text cites, in report order, each exactly as written."""
    ids: list[str] = []
    for marker in find_citation_markers(text):
        if marker.data_query_id is None or marker.data_query_id in ids:
            continue
        ids.append(marker.data_query_id)
    return ids


class DatasetTableEntry(BaseModel):
    """One row the report's citations call for in the dataset table.

    A dataset, by `urn`, or a cited query with an explorer link that reported no dataset, by
    `query_id`: that query is a cited source whose dataset is unknown, so it is listed by its own
    marker text. Exactly one of the two is set.
    """

    urn: str | None = None
    query_id: str | None = None


def cited_dataset_entries(
    text: str, *, data_queries: Mapping[str, DataQueryRecord]
) -> list[DatasetTableEntry]:
    """The dataset table's rows in the order the text first cites each, without duplicates.

    A dataset marker contributes its URN. A data-query marker whose query has an explorer link
    contributes the dataset its query ran against, or itself when the query reported no dataset:
    such a citation is a pill, and a pill's source gets a row. A data-query marker whose query has
    no explorer link contributes nothing, so a data-query citation is either a pill with a row or
    text with neither.
    """
    entries: list[DatasetTableEntry] = []
    for marker in find_citation_markers(text):
        entry: DatasetTableEntry | None = None
        if marker.dataset_id is not None:
            entry = DatasetTableEntry(urn=marker.dataset_id)
        elif marker.data_query_id is not None:
            record = data_queries.get(marker.data_query_id)
            if record is not None and record.has_explorer_link:
                urn = record.dataset_urn
                entry = (
                    DatasetTableEntry(urn=urn)
                    if urn is not None
                    else DatasetTableEntry(query_id=marker.data_query_id)
                )
        if entry is not None and entry not in entries:
            entries.append(entry)
    return entries


def cited_dataset_urns(text: str, *, data_queries: Mapping[str, DataQueryRecord]) -> list[str]:
    """The distinct datasets the text cites, directly or through a query, in report order.

    These are the datasets the catalogue is read for: the URN entries of `cited_dataset_entries`.
    """
    return [
        entry.urn
        for entry in cited_dataset_entries(text, data_queries=data_queries)
        if entry.urn is not None
    ]


def new_tag_id() -> str:
    """An opaque marker tag id. 48 random bits, so two tags of one message never share one."""
    return uuid.uuid4().hex[:12]


def marker_tag(tag_id: str) -> str:
    """The empty marker tag an annotation claims by `tag_id`, written where its pill goes."""
    return f'<{CITATION_TAG_NAME} data-id="{tag_id}"></{CITATION_TAG_NAME}>'


def convert_citations(
    text: str,
    *,
    document_urls: Mapping[int, str],
    document_titles: Mapping[int, str] | None = None,
    document_dates: Mapping[int, str] | None = None,
    dataset_sources: Mapping[str, DatasetSource] | None = None,
    data_queries: Mapping[str, DataQueryRecord] | None = None,
    pill_title_max_chars: int | None = None,
    filter_line_max_chars: int = DEFAULT_DATA_QUERY_CARD_FILTER_MAX_LINE_CHARS,
    make_tag_id: Callable[[], str] = new_tag_id,
    glossary: bool = False,
) -> CitationConversion:
    """Replace every convertible citation with its marker tag, and build the annotations.

    On a channel that configures a glossary (`glossary`), each run's glossary markers leave their
    place, so the run's other markers fold exactly as if they were absent, and one readable group
    ends the run (`glossary_group`). The group carries no tag and no annotation: a glossary term has
    no page to open.

    Args:
        text: the settled draft, with its hyperlinks already removed.
        document_urls: the DIAL file URL of each document a URL was obtained for, by document id.
            An id that is absent, or whose URL is not a PDF, keeps its citations as text.
        document_titles: the publication title of each document one was obtained for, by document
            id. An absent id is labelled from its marker instead; a caller that resolves no
            titles at all passes nothing and every label reads as the marker did.
        document_dates: the publication date of each document one was obtained for, by document
            id, as the metadata gives it. A document's card carries it; an absent id has no date.
        dataset_sources: what the catalogue reported about each cited dataset, by URN. A URN that
            is absent, or whose URL is not one a browser can open, keeps its citations as text; a
            caller resolving no datasets at all passes nothing and every dataset marker stays. It
            also labels a data-query citation by the dataset its query ran against.
        data_queries: the turn's captured data-query records, by query id. A query id that is
            absent, or whose record has no data explorer link, keeps its citations as text; a
            caller with no data queries passes nothing and every data-query marker stays.
        pill_title_max_chars: how much of a label's leading part the pill shows, the ellipsis
            counted within it. `None` shows it whole. The popup card carries the leading part
            whole either way.
        filter_line_max_chars: how long one filter item on a data-query card may be, the
            ellipsis counted within it.
        make_tag_id: source of tag ids. Injectable so a test can read the ids it expects; the
            default is opaque and unique per tag.
    """
    titles = document_titles or {}
    dates = document_dates or {}
    datasets = dataset_sources or {}
    queries = data_queries or {}
    markers = find_citation_markers(text, glossary=glossary)

    pieces: list[str] = []
    annotations: list[Annotation] = []
    markers_left = 0
    cursor = 0

    for run in _group_into_runs(markers, text=text):
        group = glossary_group(
            [marker.glossary_term for marker in run if marker.glossary_term is not None]
        )
        others = [marker for marker in run if marker.glossary_term is None]
        convertible: list[ConvertibleCitation] = []
        kept_as_text: list[CitationMarker] = []
        for marker in others:
            citation = _convertible_citation(
                marker,
                document_urls=document_urls,
                dataset_sources=datasets,
                data_queries=queries,
            )
            if citation is None:
                kept_as_text.append(marker)
            else:
                convertible.append(citation)

        if not convertible:
            markers_left += len(others)
            if not group:
                # Nothing folds here, so the run's own text — separators included — is left alone.
                continue
            # The run's other markers keep their text and the separators that followed each one;
            # only the glossary markers leave, for the group at the run's end.
            pieces.append(text[cursor : run[0].start])
            kept_text = _run_text_without_glossary(run, text=text)
            pieces.append(f"{kept_text} {group}" if kept_text else group)
            cursor = run[-1].end
            continue

        pieces.append(text[cursor : run[0].start])
        tag_id = make_tag_id()
        pieces.append(marker_tag(tag_id))

        # Two markers naming the same source are one source cited once.
        sources_seen: set[tuple[str, ...]] = set()
        for citation in convertible:
            if citation.source_key in sources_seen:
                continue
            sources_seen.add(citation.source_key)
            annotations.append(
                _build_annotation(
                    index=len(annotations),
                    tag_id=tag_id,
                    citation=citation,
                    document_titles=titles,
                    document_dates=dates,
                    pill_title_max_chars=pill_title_max_chars,
                    filter_line_max_chars=filter_line_max_chars,
                )
            )

        # The separators inside the run went with the markers they joined, so each surviving
        # marker follows the tag single-spaced, in the order it was written.
        for marker in kept_as_text:
            pieces.append(f" {marker.text}")
        markers_left += len(kept_as_text)
        if group:
            pieces.append(f" {group}")
        cursor = run[-1].end

    pieces.append(text[cursor:])
    return CitationConversion(
        text="".join(pieces), annotations=annotations, markers_left=markers_left
    )


def remove_hyperlinks(text: str) -> HyperlinkRemoval:
    """Leave nothing in the text pointing the reader outward.

    Each form is repaired as the **report-composition** capability states: a Markdown link keeps
    its label, an image is dropped whole, a reference-style link keeps its label and loses its
    definition line, a raw HTML anchor keeps its text, a raw HTML image tag is dropped, and an
    autolink or bare URL — which has no label to keep — is deleted.

    The repair stops at removal. It does not interpret a link, does not match its target against
    anything, keeps the URL nowhere, and does not rewrite the prose around the removal, which may
    therefore read worse for the loss.
    """
    found: list[Hyperlink] = []
    without_references = _remove_reference_links(text, found=found)
    return HyperlinkRemoval(
        text=_remove_inline_hyperlinks(without_references, found=found), hyperlinks=found
    )


def find_hyperlinks(text: str) -> list[Hyperlink]:
    """Every hyperlink in the text — the one definition the report rule and the delivery share."""
    return remove_hyperlinks(text).hyperlinks


def log_citations_resolved(
    log: logging.Logger,
    *,
    documents_requested: int,
    documents_resolved: int,
    documents_titled: int,
    datasets_requested: int,
    datasets_resolved: int,
    annotations: int,
    markers_left: int,
    hyperlinks_removed: int,
    duration_seconds: float,
    data_queries_requested: int = 0,
    data_queries_resolved: int = 0,
) -> None:
    """Emit the citation-step event (8c) of the logging-policy INFO skeleton.

    One renderer for every caller, so the event's shape cannot drift between the research turn
    and the demo. Counts only: no URL, no file name, no id of a cited document or dataset, no
    document title, no dataset name and no report text.

    `documents_titled` is bounded by `documents_resolved` rather than by `documents_requested`,
    even though the metadata resource is asked about every cited document: a title is counted
    only where a URL came back, because only those citations become pills and a title on no pill
    was never shown. The two being equal is the ordinary case; a gap between them is how a
    channel with incomplete metadata reads, and it is the only record a document without a title
    gets.

    `datasets_resolved` counts the cited datasets the catalogue reported a usable URL for, its
    explorer link or its page. The gap to `datasets_requested` is likewise the whole record of a
    dataset that can be opened at neither, which is the channel's own data rather than a fault
    and warns about nothing. Both dataset counts cover `[dataset <urn>]` markers alone, not the
    datasets reached through a cited query.

    `data_queries_resolved` counts the cited query ids the turn captured with a data explorer
    link. Both query counts default to zero for a caller that cites no data queries.
    """
    log.info(
        "Report citations resolved: documents_requested=%d documents_resolved=%d"
        " documents_titled=%d datasets_requested=%d datasets_resolved=%d"
        " data_queries_requested=%d data_queries_resolved=%d annotations=%d"
        " markers_left=%d hyperlinks_removed=%d duration=%.1fs",
        documents_requested,
        documents_resolved,
        documents_titled,
        datasets_requested,
        datasets_resolved,
        data_queries_requested,
        data_queries_resolved,
        annotations,
        markers_left,
        hyperlinks_removed,
        duration_seconds,
    )


def _shorten_for_pill(leading: str, max_chars: int | None) -> str:
    """A label's leading part as the pill shows it: `max_chars` at most, the ellipsis within it.

    `None` returns it unchanged, for a caller whose client has room for it or which shortens
    labels itself. What follows the leading part is appended by the caller, after this, so no
    budget can cost a label its cited page or the word saying what kind of source it names.

    Whitespace left at the cut goes with it, so a name broken at a space does not read as a gap
    before the ellipsis. The cut is by character rather than at a word boundary: a budget this
    small would often leave one word, and a ragged edge costs the reader less than a label whose
    length swings with where the spaces happen to fall.
    """
    if max_chars is None or len(leading) <= max_chars:
        return leading
    return leading[: max_chars - len(_ELLIPSIS)].rstrip() + _ELLIPSIS


def _build_annotation(
    *,
    index: int,
    tag_id: str,
    citation: ConvertibleCitation,
    document_titles: Mapping[int, str],
    document_dates: Mapping[int, str],
    pill_title_max_chars: int | None,
    filter_line_max_chars: int,
) -> Annotation:
    """One annotation for one converted citation, whichever kind of source it names.

    The client labels the pill from the attachment title and the popup entry from the body
    title, and the two differ only in how much of the leading part they carry: the pill's copy is
    shortened to `pill_title_max_chars`, the card's is whole. What follows the leading part — a
    document's cited page, a dataset's `dataset` — is appended after the shortening, so a long
    name never costs the reader the part that says what the label names.

    The page belongs in both labels of a document, because a document server attributes at page
    level: two pages of one publication are two sources, and a run folding them behind one pill
    must still read as two entries in its popup. A document no title resolved for reads `doc <id>,
    page <ix>` in both — the text the marker carried, and the one label that is not shortened,
    because it is short by construction and the smallest configurable budget could eat the id.
    A dataset's leading part is the catalogue's name for it, or the URN the marker carried when it
    reported none — the same shape either way, so nothing in the label says which. A data query
    is labelled by the dataset it ran against the same way, and by its own marker text,
    unshortened, when it reported no dataset.

    The card goes on to the source's stated date — a document's publication date, a dataset's or a
    data query's dataset's last-update date. A document's pill carries its publication date too,
    after the page and never shortened, because the client titles the document preview with the
    pill's label. A dataset's and a data query's pill open no preview, so they stay without it.
    """
    quote: str | None = None
    stated_date: str | None = None
    pill_date = ""
    if isinstance(citation, ConvertibleDocumentCitation):
        title = document_titles.get(citation.document_id)
        leading = title if title else f"doc {citation.document_id}"
        trailing = f", page {citation.page}"
        pill_leading = _shorten_for_pill(leading, pill_title_max_chars) if title else leading
        published = document_dates.get(citation.document_id)
        stated_date = f"published {published}" if published else None
        pill_date = f" - {stated_date}" if stated_date else ""
    elif isinstance(citation, ConvertibleDatasetCitation):
        leading = citation.source.name if citation.source.name else citation.dataset_id
        trailing = _DATASET_LABEL_SUFFIX
        pill_leading = _shorten_for_pill(leading, pill_title_max_chars)
        last_updated = citation.source.last_updated
        stated_date = f"last update {last_updated}" if last_updated else None
    else:
        quote = _data_query_quote(citation.record, max_line_chars=filter_line_max_chars)
        if citation.urn is None:
            leading = f"data_query {citation.query_id}"
            trailing = ""
            pill_leading = leading
        else:
            source = citation.source
            leading = source.name if source is not None and source.name else citation.urn
            trailing = _DATASET_LABEL_SUFFIX
            pill_leading = _shorten_for_pill(leading, pill_title_max_chars)
            last_updated = source.last_updated if source is not None else None
            stated_date = f"last update {last_updated}" if last_updated else None
    card_title = f"{leading}{trailing}"
    if stated_date:
        card_title = f"{card_title} - {stated_date}"
    return _annotation(
        index=index,
        tag_id=tag_id,
        citation=citation,
        card_title=card_title,
        pill_title=f"{pill_leading}{trailing}{pill_date}",
        quote=quote,
    )


def build_row_annotation(
    *,
    index: int,
    tag_id: str,
    target: ConvertibleCitation,
    label: str,
    label_is_identifier: bool,
    pill_title_max_chars: int | None,
) -> Annotation:
    """One annotation for a References row whose source the reader can open.

    It opens what an inline pill of the same source opens, and differs only in its labels: both
    carry the row's name alone, with no cited page and no `dataset`, because the row names the
    source rather than a location in it, and its table's sub-heading already says what kind of
    source it is. The pill's copy is shortened to `pill_title_max_chars` like any pill's, except
    a document's `doc <id>` fallback, for the reason the inline one is not shortened.

    `label_is_identifier` says the row found no name under its first column and fell back to its
    source's identifier.
    """
    keep_whole = label_is_identifier and isinstance(target, ConvertibleDocumentCitation)
    return _annotation(
        index=index,
        tag_id=tag_id,
        citation=target,
        card_title=label,
        pill_title=label if keep_whole else _shorten_for_pill(label, pill_title_max_chars),
    )


def _annotation(
    *,
    index: int,
    tag_id: str,
    citation: ConvertibleCitation,
    card_title: str,
    pill_title: str,
    quote: str | None = None,
) -> Annotation:
    """The annotation claiming one tag, given the two labels its caller settled on.

    No label is derived from a URL and no part of one is decoded: the file name inside a shared
    URL is a storage path segment and the last segment of a portal URL is a slug, neither of them
    a name the reader should be shown.
    """
    body = (
        _document_body(citation, card_title=card_title, pill_title=pill_title)
        if isinstance(citation, ConvertibleDocumentCitation)
        else _web_body(url=citation.url, card_title=card_title, pill_title=pill_title, quote=quote)
    )
    return Annotation(
        index=index,
        target=AnnotationTarget(selector=HtmlTagSelector(tag=CITATION_TAG_NAME, id=tag_id)),
        body=body,
    )


def _document_body(
    citation: ConvertibleDocumentCitation, *, card_title: str, pill_title: str
) -> AnnotationBody:
    """A cited document's popup entry: the file to open, and the page the viewer scrolls to."""
    return AnnotationBody(
        title=card_title,
        source=AnnotationSource(
            attachment=AnnotationAttachment(type=PDF_MIME_TYPE, url=citation.url, title=pill_title)
        ),
        selector=PdfPageSelector(page=citation.page),
    )


def _web_body(*, url: str, card_title: str, pill_title: str, quote: str | None) -> AnnotationBody:
    """A cited dataset's or data query's popup entry: the page to open in a browser.

    The URL is carried verbatim and appears in no label: the reader reaches it through the card's
    open-in-browser action, which is the client's own path and the only one there is.
    """
    return AnnotationBody(
        title=card_title,
        source=AnnotationSource(
            attachment=AnnotationAttachment(type=DATASET_MIME_TYPE, url=url, title=pill_title)
        ),
        quote=quote,
    )


def _data_query_quote(record: DataQueryRecord, *, max_line_chars: int) -> str | None:
    """What the card says about a query: one item per filter it set, and the period it asked for.

    A Markdown list, because the client renders this one field through its Markdown renderer. A
    filter item names the dimension and the selected values in display names, falling back to
    the codes where no name was reported, and is cut to `max_line_chars` by the rule a pill's
    leading part is cut by: a filter on dozens of values would otherwise fill the card, and the
    data explorer link opens the whole selection anyway. Only an `in` filter with values is
    listed, since a list of values would misstate a range or an exclusion. The period is the
    requested one, which is the period the link opens. `None` when there is nothing to list.
    """
    items: list[str] = []
    for query_filter in record.filters:
        if query_filter.operator != "in" or not query_filter.values:
            continue
        dimension = query_filter.dimension_name or query_filter.dimension_id
        values = ", ".join(value.name or value.id for value in query_filter.values)
        items.append(_shorten_for_pill(f"* {dimension}: {values}", max_line_chars))
    period = record.requested_period
    start = period.start_period if period is not None else None
    end = period.end_period if period is not None else None
    if start and end:
        items.append(f"* From {start} until {end}")
    elif start:
        items.append(f"* From {start}")
    elif end:
        items.append(f"* Until {end}")
    return "\n".join(items) if items else None


def _convertible_citation(
    marker: CitationMarker,
    *,
    document_urls: Mapping[int, str],
    dataset_sources: Mapping[str, DatasetSource],
    data_queries: Mapping[str, DataQueryRecord],
) -> ConvertibleCitation | None:
    """What this citation opens, or None when it cannot become a pill."""
    if marker.document_id is not None and marker.page is not None:
        return convertible_document(
            document_id=marker.document_id, page=marker.page, document_urls=document_urls
        )
    if marker.dataset_id is not None:
        return convertible_dataset(dataset_id=marker.dataset_id, dataset_sources=dataset_sources)
    if marker.data_query_id is not None:
        return convertible_data_query(
            query_id=marker.data_query_id,
            data_queries=data_queries,
            dataset_sources=dataset_sources,
        )
    return None


def convertible_document(
    *, document_id: int, page: int, document_urls: Mapping[int, str]
) -> ConvertibleDocumentCitation | None:
    """What a citation of this document and page opens, or None when the reader cannot open it.

    The condition is a PDF URL for the document. It decides both an inline citation's pill and a
    References row's, so the two cannot disagree about whether a document can be opened.
    """
    url = document_urls.get(document_id)
    if url is None or not is_pdf_url(url):
        return None
    return ConvertibleDocumentCitation(document_id=document_id, page=page, url=url)


def convertible_dataset(
    *, dataset_id: str, dataset_sources: Mapping[str, DatasetSource]
) -> ConvertibleDatasetCitation | None:
    """What a citation of this dataset opens, or None when the reader cannot open it.

    The condition is a record for the URN carrying a URL a browser can open — a storage-relative
    path would make the client offer a file download rather than a page. It decides both an inline
    citation's pill and a References row's.
    """
    source = dataset_sources.get(dataset_id)
    # A record with no URL is a cited dataset all the same: it keeps its marker text and is still
    # listed in the References section, which is why the catalogue read keeps every cited record
    # rather than only the ones a pill can use. The URL is checked here rather than assumed — the
    # catalogue reader normalizes an unusable one away, but this function is also called with
    # sources a caller built itself.
    if source is None or source.url is None or not is_web_url(source.url):
        return None
    return ConvertibleDatasetCitation(dataset_id=dataset_id, url=source.url, source=source)


def convertible_data_query(
    *,
    query_id: str,
    data_queries: Mapping[str, DataQueryRecord],
    dataset_sources: Mapping[str, DatasetSource],
) -> ConvertibleDataQueryCitation | None:
    """What a citation of this query opens, or None when the reader cannot open it.

    The condition is a data explorer link captured for the query id, matched verbatim. Whether
    the query returned data is not part of it: the report review catches a citation of a query
    without data, and one it leaves in place is resolved as well as it can be. There is no
    fallback to the dataset's page, which would claim a precision the citation lost.
    """
    record = data_queries.get(query_id)
    url = record.data_explorer_url if record is not None else None
    if record is None or url is None:
        return None
    urn = record.dataset_urn
    return ConvertibleDataQueryCitation(
        query_id=query_id,
        url=url,
        urn=urn,
        record=record,
        source=dataset_sources.get(urn) if urn is not None else None,
    )


def is_pdf_url(url: str) -> bool:
    """Whether the URL's own path names a PDF.

    Public because a caller resolving URLs has to refuse one this would reject, rather than hand
    over a URL whose citations then quietly keep their marker text.

    The file-sharing contract returns a URL and nothing else, so the extension is what the app
    has to go on. A PDF stored under another extension is treated as a non-PDF and keeps its
    marker, which is the conservative direction: the alternative is a pill that opens nothing.
    """
    path = url.split("#", 1)[0].split("?", 1)[0]
    return path.lower().endswith(".pdf")


def _run_text_without_glossary(run: Sequence[CitationMarker], *, text: str) -> str:
    """The run's non-glossary markers as written, each after the separator that followed the
    marker before it."""
    parts: list[str] = []
    previous: int | None = None
    for position, marker in enumerate(run):
        if marker.glossary_term is not None:
            continue
        if previous is not None:
            parts.append(text[run[previous].end : run[previous + 1].start])
        parts.append(marker.text)
        previous = position
    return "".join(parts)


def _group_into_runs(markers: Sequence[CitationMarker], *, text: str) -> list[list[CitationMarker]]:
    """Group markers separated only by spaces, commas or semicolons into one run each."""
    runs: list[list[CitationMarker]] = []
    for marker in markers:
        if runs and _RUN_SEPARATOR_RE.fullmatch(text[runs[-1][-1].end : marker.start]):
            runs[-1].append(marker)
        else:
            runs.append([marker])
    return runs


# A Markdown image, a Markdown link, a raw HTML image tag, a raw HTML anchor, an autolink and a
# bare URL, in the order they must be tried: the image alternative before the link one it
# contains, and both HTML forms and the autolink before the bare URL inside them.
_INLINE_HYPERLINK_RE = re.compile(
    r"""
      (?P<image>!\[[^\]]*\]\([^)]*\))
    | (?P<link>\[(?P<link_label>[^\]]*)\]\([^)]*\))
    | (?P<html_image><img\b[^>]*>)
    | (?P<html_anchor><a\b[^>]*>(?P<anchor_text>.*?)</a\s*>)
    | (?P<autolink><[a-z][a-z0-9+.-]*:[^>\s]*>)
    | (?P<bare_url>(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>()\[\]"']+)
    """,
    re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

# `[ref]: url "title"` on its own line — the definition half of a reference-style link. The
# trailing newline belongs to the match, so deleting a definition takes its whole line.
_REFERENCE_DEFINITION_RE = re.compile(
    r"^ {0,3}\[(?P<label>[^\]\n]+)\]:[ \t]*\S+.*(?:\n|$)", re.MULTILINE
)

# The full (`[label][ref]`), collapsed (`[label][]`) and shortcut (`[label]`) reference forms,
# and the image (`![label][ref]`) each of them also has.
_REFERENCE_LINK_RE = re.compile(
    r"(?P<bang>!?)\[(?P<label>[^\]\n]+)\](?:\[(?P<reference>[^\]\n]*)\])?"
)

# Trailing sentence punctuation is the sentence's, not the URL's.
_URL_TRAILING_PUNCTUATION = ".,;:!?"


def _remove_reference_links(text: str, *, found: list[Hyperlink]) -> str:
    """Repair reference-style links, then delete the definition lines they pointed at.

    A bracketed token is a reference-style link only when a matching definition exists, which is
    what keeps an inline citation marker from ever being read as one.
    """
    definitions = {
        match.group("label").strip().casefold() for match in _REFERENCE_DEFINITION_RE.finditer(text)
    }
    if not definitions:
        return text

    def drop_definition(match: re.Match[str]) -> str:
        found.append(Hyperlink(kind="reference_definition", text=match.group(0).rstrip("\n")))
        return ""

    # The definitions go first, whole line included, so that a definition's own `[ref]:` is never
    # read as a link to repair. One that no link points at goes too: it is a URL written as
    # markup that renders as nothing.
    without_definitions = _REFERENCE_DEFINITION_RE.sub(drop_definition, text)

    def repair(match: re.Match[str]) -> str:
        label = match.group("label")
        reference = match.group("reference")
        wanted = (reference if reference else label).strip().casefold()
        if wanted not in definitions:
            return match.group(0)
        if match.group("bang"):
            found.append(Hyperlink(kind="image", text=match.group(0)))
            return ""
        found.append(Hyperlink(kind="reference_link", text=match.group(0)))
        return label

    return _REFERENCE_LINK_RE.sub(repair, without_definitions)


def _remove_inline_hyperlinks(text: str, *, found: list[Hyperlink]) -> str:
    def repair(match: re.Match[str]) -> str:
        if match.group("image") is not None:
            found.append(Hyperlink(kind="image", text=match.group(0)))
            return ""
        if match.group("link") is not None:
            found.append(Hyperlink(kind="link", text=match.group(0)))
            return match.group("link_label")
        if match.group("html_image") is not None:
            found.append(Hyperlink(kind="html_image", text=match.group(0)))
            return ""
        if match.group("html_anchor") is not None:
            found.append(Hyperlink(kind="html_anchor", text=match.group(0)))
            return match.group("anchor_text")
        if match.group("autolink") is not None:
            found.append(Hyperlink(kind="autolink", text=match.group(0)))
            return ""
        url = match.group("bare_url").rstrip(_URL_TRAILING_PUNCTUATION)
        found.append(Hyperlink(kind="bare_url", text=url))
        return match.group(0)[len(url) :]

    return _INLINE_HYPERLINK_RE.sub(repair, text)
