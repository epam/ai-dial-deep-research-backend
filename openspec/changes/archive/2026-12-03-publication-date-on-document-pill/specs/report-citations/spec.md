## MODIFIED Requirements

### Requirement: A cited document's publication date comes from the same metadata read

A document's card and pill show its publication date when one resolved. The publication date is a
publication's stated date (see **source-selection**). The app SHALL take it from the document-metadata read that gives the titles,
and SHALL make no other read for it.

**The key comes from configuration.** A `generic_rag` server MAY name the metadata key holding a
document's publication date (**application-config-schema** owns the field). When the server names no
date key, no document card or pill carries a date. There SHALL be no default key and no discovery by
convention: the app SHALL NOT infer the key from a key's name or from a value's shape.

**The date**: the configured date key's value within a document's metadata object, when present and
a non-empty string. The app SHALL NOT fall back to another key, and SHALL NOT parse, validate or
reformat the value. A document whose metadata carries no usable value costs its card and pill their
date and nothing else.

A date SHALL NOT label a citation that was not converted, for the reason a title does not.

#### Scenario: The configured key decides which value is the date

- **WHEN** a document's metadata object carries several date values and the configuration names
  `publication_date` as the date key
- **THEN** the card and the pill SHALL carry the value under `publication_date`, and no other key
  SHALL be read as the date

#### Scenario: A channel without a date key shows no document date

- **WHEN** the `generic_rag` server names no date key
- **THEN** the metadata read SHALL still be made for the titles, and no document card or pill SHALL
  carry a date

### Requirement: A converted citation is a marker tag in the text and an annotation that names it

Conversion produces two halves that find each other by a shared id.

**In the report text**, one empty citation marker tag, `<cit data-id="…"></cit>`, stands where the
citation's marker stood. An id SHALL be opaque and SHALL appear on exactly one tag in the message:
one tag per converted position, whether that position held a single citation or a run of adjacent
ones. Two citations of the same document and page in **different** positions therefore carry
different ids and render as two pills. The tag SHALL be emitted empty — it anchors a pill at its own
position and does not enclose the cited sentence.

**In `custom_content.annotations`**, one entry per converted citation — so a run of three sources
behind one tag contributes three entries that share that tag's id — carrying the fields below. The
References section adds one entry per row it makes openable, after these; that entry's labels and
page are owned by the References requirement, and every other field is the one below. Each entry
carries:

- **`index`** — the entry's 0-based position in the array, unique across it. The array is an indexed
  list: the DIAL SDK treats a list whose elements carry an `index` as a streaming delta and merges
  by it, and the client uses it both to merge those deltas and to identify the region it scrolls to.
  Uniqueness is load-bearing for a run: the client treats two annotations that share a tag id and
  carry no `index` as one annotation. A caller that asks for a non-streamed response is served by
  the SDK's block path, which strips `index` from every list element of the assembled message, so a
  run's sources may reach such a caller merged into one entry. The field SHALL be emitted regardless
  — the streaming readers this feature is written for keep it — and nothing in the app may depend on
  it surviving to a non-streaming caller.
- **`target.selector`** — type `html_tag`, naming the tag (`cit`) and, in its `id` field, the value
  of that tag's `data-id` attribute. The two SHALL match exactly; an annotation naming a value no tag
  carries renders nothing, and a tag no annotation names is shown to the reader as text. The
  selector's field is `id` while the tag's attribute is `data-id` — an asymmetry of the client's
  contract, not a choice open to this app.
- **`body.title`** — the label of this citation's entry inside the pill's popup. It SHALL read
  **`<title>, page <ix>`**, naming the cited document's publication title and the cited page, when a
  title resolved for that document through the document-metadata resource; and **`doc <id>, page
  <ix>`**, the text the marker carried, when none did. In a run's popup these labels are what tells
  the sources apart, and the page belongs in the label because a document server attributes at page
  level: two pages of one publication are two sources and must read as two entries. When a
  publication date resolved for the document through the document-metadata resource, the card's
  label SHALL go on to **` - published <date>`**, as in
  `Market Outlook 2025, page 13 - published 2025-11-20`; without a date it SHALL end at
  `, page <ix>`. The date goes on whether or not a title resolved, so an untitled document reads
  `doc 12, page 13 - published 2025-11-20`. The publication date is a publication's stated date,
  which the reader needs to judge the cited value, and the title is where the card shows it. A **dataset**
  citation's label SHALL read **`<name> dataset`** when the list-datasets tool reported a usable
  name, and **`<urn> dataset`** — the URN the marker carried — when it did not. When the tool
  reported a last-update date for the dataset, the card's label SHALL go on to
  **` - last update <date>`**, as in `World Economic Outlook dataset - last update 2025-04-30`;
  without a date it SHALL end at ` dataset`. The date is the one fact about a dataset's currency the
  reader needs to judge it, and the title is where the card shows it.

  The trailing word is not decoration: a dataset's name is often a bare noun phrase such as
  `World Economic Outlook`, which says nothing about what kind of source it is, and a URN alone says less
  still. It is present in **both** cases on purpose, so that a pill and a card read the same way
  whether or not a name resolved — the two differ in what fills the leading slot and in nothing else.
  A reader meeting one of each in the same report should not be able to tell that one of them fell
  back.

  The label SHALL carry **no URL**; the address the citation opens lives in
  `body.source.attachment.url`, which is the field the client follows, and showing it again would
  spend the card's most prominent line on a string the reader does not have to read. A dataset cited
  twice in one run is one source cited once, a dataset server attributing to the dataset rather than
  to a location inside it.
- **`body.source.attachment`** — `{type, url, title}`, nested under `source`: the URL this citation
  opens, carried verbatim, and the label the pill itself shows.

  **The type SHALL be stated explicitly and SHALL say what is cited**: `application/pdf` for a
  document citation, whose URL is the DIAL file URL the file-sharing tool returned, and `text/html`
  for a dataset citation, whose URL is the page the list-datasets tool returned. The type is
  load-bearing rather than decorative, because the client branches on it twice: it opens a citation
  into its document viewer only for `application/pdf`, and it offers the reader an open-in-browser
  action — the one action that reaches a page on the web — only for an HTML type. A dataset citation
  labelled `application/pdf` would therefore offer a download of a page that is not a file.

  **This field is the only place a dataset's address exists in the payload, and the only way a reader
  reaches it.** The reader's path is two clicks and both belong to the client: clicking the pill
  opens the citation card, and the card's open-in-browser action opens `url` in a new browser tab.
  The pill's own click does **not** follow the URL — it opens the card — and the app cannot change
  that, because what a pill does on click is the client's behaviour and no field of the annotation
  selects it. Where a run of citations shares one pill, that action applies to whichever source the
  card's switcher is showing, so a dataset cited beside a document is reached by stepping to its
  entry first.

  The app SHALL carry the URL into this field exactly as the list-datasets tool reported it,
  decoding nothing and re-encoding nothing, for the reason the file-sharing URL is carried verbatim:
  the client resolves it, and any rewriting risks an address that no longer names the page.

  **This label is what the pill itself shows, and it is not `body.title`.** For a **document**
  citation it carries the same two parts as `body.title` — the publication title and the cited page —
  differing only in that **the title is shortened to a configured budget**, the ellipsis counted
  within it, or carried whole where the channel names no budget (**application-config-schema** owns
  the field, its default and its null case); the cited page SHALL be appended **after** the
  shortening, so a long title never costs the reader the page. When a publication date resolved for
  the document, ` - published <date>` SHALL follow the page, also after the shortening, so no budget
  cuts the date: the client titles the document preview with this label, and the preview is where the
  reader reads the cited publication. A DIAL Chat client adds its own page marker to a pill only when
  the label mentions no page; the page before the date keeps it from adding a second one. For a
  **dataset** citation it carries the
  same two parts its `body.title` carries — the name, or the URN when no name resolved, followed by
  `dataset` — with **`dataset` appended after the shortening**, exactly as a document's cited page is
  appended after its title's. So the pill reads **`<shortened name> dataset`** or
  **`<shortened urn> dataset`**, and never loses the word that says what the leading string names.

  Appending after the shortening is what makes the two cases the same shape. A URN has no bounded
  length — `IMF:DIRECTION_OF_TRADE_STATISTICS(1.0.0)` is forty characters against a budget of
  twenty — so a fallback label must be shortened or it overflows, and shortening it without
  re-appending the word would leave a truncated string with nothing saying what it is. Applying the
  same rule to the resolved case costs one word of width and buys a pill whose structure does not
  betray whether the lookup succeeded.

  A **document** citation that resolved no title is the one label that is not shortened at all: its
  `doc <id>, page <ix>` is short by construction, and cutting it would lose the id or the page.

  No label SHALL carry a URL. A dataset's address reaches the reader only as the link the pill
  follows.

  The app shortens, where a channel sets a budget, because the client does not: a pill is a narrow
  inline element carrying the client's own count marker when it stands for a run, and a label that
  overflows is not trimmed for it. A channel that sets no budget gets every label whole, which is
  the default. The popup card has the room, which is why `body.title` keeps the title whole — a reader who
  needs the full name opens the pill. The app SHALL derive no label from the URL and SHALL decode no
  part of one: the file name inside a shared URL is a storage path segment rather than a title, the
  trailing segment of a portal URL is a slug rather than a name, and the contracted metadata surfaces
  are the only source of a real one. No URL SHALL appear in any label, in whole or in part, on either
  the pill or the card. A pill behind a run takes its
  label from the run's first citation and marks how many further sources it carries, which the
  client does on its own. A flat source without the nested attachment is not a valid entry in this
  container and is discarded by the client before rendering.
- **`body.selector`** — for a **document** citation, a `pdf_bbox` carrying the cited page, with a
  zero-size box
  (`x1 = y1 = x2 = y2 = 0`). The page is carried here and nowhere else: the tag in the text carries
  no page, and the page SHALL NOT be appended to the URL as a `#page=N` fragment, which the client's
  citation preview does not strip and which therefore breaks opening the file. For a **dataset**
  citation the field SHALL be **omitted** entirely: a dataset citation names no location inside what
  it cites, and a page selector on a source that is not a PDF would name a page of a file that does
  not exist.

**A citation's labels have the same shape whether or not its metadata resolved.** This holds for
documents and datasets alike, and it is a requirement rather than a consequence.

Every label is a **leading part** naming the source, followed by a **fixed trailing part** saying
what kind of source it is and, for a document, which page of it:

| Citation | Resolved | Not resolved |
|---|---|---|
| document | `<title>, page <ix>` | `doc <id>, page <ix>` |
| dataset | `<name> dataset` | `<urn> dataset` |

A **card** label adds its source's stated date after the trailing part when one was reported, and
nothing when none was: ` - published <date>` for a document, and ` - last update <date>` for a
dataset. A **document's pill** label adds the same ` - published <date>`, because the client titles
the document preview with the pill's label. A dataset's and a data query's pill carry no date: they
open no preview, and the pill is the narrowest label.

What a failed lookup changes is **only what fills the leading slot** — the server's name for the
source, or the identifier the report's marker carried. It SHALL NOT change the shape, SHALL NOT drop
the trailing part, and SHALL NOT mark the citation as degraded in any way a reader can see: no
"unknown", no "untitled", no bracket, no icon. A reader meeting a resolved and an unresolved citation
in the same report SHALL NOT be able to tell which is which from the label's structure. Whether the
app reached a metadata surface is the app's problem, and a reader who is shown it learns nothing they
can act on while being invited to trust one citation less than another that is equally real.

The trailing part is **appended after any shortening**, so it survives a leading part of any length.
The one label that is not shortened at all is an **unresolved document's**: `doc <id>, page <ix>` is
short by construction, and at the minimum configurable budget shortening it could eat the id. An
unresolved dataset's is shortened, because a URN has no bounded length.

**A document citation SHALL send no `body.quote`**: the app does not have the cited passage's source
text, and an empty quote reserves blank space in the popup. A missing publication date SHALL NOT
produce an empty title part, a `null`, or a placeholder, for the reason given for a dataset below.

**A dataset citation SHALL send no `body.quote` either.** Its name is in the title, and so is its
last-update date, the one fact about its currency; the URN is not shown on the card, because a
reader cannot act on it and the dataset's References row names the dataset already. An empty quote
would reserve blank space in the popup, as it would for a document. A missing date SHALL NOT produce
an empty title part, a `null`, or a placeholder such as "unknown": the reader learns nothing from a
title that says the app knows nothing, and an absent date is ordinary rather than a fault.

Either date SHALL be carried **exactly as the server reported it** — a dataset's by the
list-datasets tool, a document's by the document-metadata resource — with no reformatting, no locale
rendering and no relative phrasing ("3 months ago"), for the reason **source-attribution** gives for
identifiers: the app is not the authority on what the server's value means.

A **data-query** citation is the one kind that sends a `body.quote`, carrying its filter; its fields
are owned by the data-query annotation requirement. The field is Markdown rather than plain text
because the client renders it through its Markdown renderer, unlike `body.title`.

The array SHALL be emitted **once**, after the report text has been appended to the choice, as a
single streamed delta on the same choice while it is still open. Annotations SHALL NOT be emitted
through the attachment API, which assigns its own indices and would renumber them.

Emitting after the content costs no pill. The client hides a supported marker tag while the message
is still streaming and resolves no annotations until the message completes, so every pill appears
when the message finishes rather than as the report streams.

#### Scenario: A converted citation's two halves agree

- **WHEN** the step converts a lone citation of document 442, page 3
- **THEN** the delivered text SHALL carry `<cit data-id="X"></cit>` where the marker stood, and the
  annotations array SHALL carry exactly one entry whose `target.selector` names tag `cit` and id `X`

#### Scenario: A titled document labels both halves with its publication title

- **WHEN** the step converts a citation of document 12, page 13, and the document-metadata resource
  reported that document's title as `Market Outlook 2025` and no publication date
- **THEN** the annotation's `body.title` and its `body.source.attachment.title` SHALL both read
  `Market Outlook 2025, page 13`, and no part of the shared URL SHALL appear in
  either

#### Scenario: An untitled document falls back to the marker's own text

- **WHEN** the step converts a citation of document 12, page 13, and no title and no publication
  date resolved for that document
- **THEN** both labels SHALL read `doc 12, page 13`, and the citation SHALL still become a pill

#### Scenario: A titled and an untitled document produce the same label shape

- **WHEN** one report converts a document citation whose title resolved and another whose title did
  not
- **THEN** both labels SHALL end `, page <ix>` and both SHALL differ only in whether the leading part
  is the publication title or `doc <id>`, and neither SHALL carry any marker of having fallen back

#### Scenario: A long title is shortened on the pill and whole on the card

- **WHEN** a resolved publication title is longer than the configured pill budget
- **THEN** `body.source.attachment.title` SHALL carry the title shortened to that budget with an
  ellipsis, followed by the cited page, and `body.title` SHALL carry the whole title with the page

#### Scenario: A title within the budget is untouched

- **WHEN** a resolved title is no longer than the configured budget, and no publication date
  resolved
- **THEN** both labels SHALL read identically, with no ellipsis

#### Scenario: The pill keeps the page however long the title

- **WHEN** a resolved title is many times the budget
- **THEN** the pill's label SHALL still end with the cited page, because the page is appended after
  the shortening

#### Scenario: Two pages of one publication are two entries

- **WHEN** two adjacent citations name pages 4 and 9 of one titled document and fold into one pill
- **THEN** the pill's popup SHALL carry two entries, their labels differing only in the page, so the
  reader can tell the two cited pages apart

#### Scenario: A run's annotations share one tag id and keep separate indices

- **WHEN** the step converts a run of two citations behind one tag
- **THEN** both annotations SHALL name that tag's id, and they SHALL carry different `index` values,
  so the client keeps them as two sources behind one pill rather than merging them into one

#### Scenario: The same page cited in two places gets two pills

- **WHEN** the same document and page are cited in two different paragraphs
- **THEN** the two positions SHALL carry different tag ids and SHALL produce two annotations, so the
  reader sees a pill at each position rather than one shared between them

#### Scenario: Indices are sequential and unique

- **WHEN** the step emits seven annotations, however many tags they are spread across
- **THEN** the emitted array SHALL carry indices 0 through 6, each used once, in report order

#### Scenario: The page travels in the selector, not the URL

- **WHEN** two citations name page 3 and page 9 of the same document
- **THEN** both annotations SHALL carry the same attachment URL with no fragment, and SHALL differ
  only in the page their `pdf_bbox` selector names

#### Scenario: Annotations follow the content

- **WHEN** the citation step has annotations to emit
- **THEN** the report text SHALL be appended to the assistant content first and the annotations
  SHALL be emitted after it, on the same open choice

#### Scenario: A dataset citation carries a web source and no page

- **WHEN** the step converts `[dataset IMF:WEO(1.0.0)]`, the list-datasets tool reported the
  name `World Economic Outlook`, the URL `https://portal.example.org/datasets/imf-weo` and no
  last-update date
- **THEN** the annotation's `body.source.attachment.type` SHALL be `text/html`, its `url` SHALL be
  that portal URL unchanged, `body.title` SHALL read `World Economic Outlook dataset`,
  `body.source.attachment.title` SHALL read `World Economic Outlook` shortened to the channel's budget
  followed by ` dataset`, `body.quote` SHALL be absent, `body.selector` SHALL be absent, and no label SHALL carry the URL

#### Scenario: An unnamed dataset falls back to the marker's own text

- **WHEN** the step converts a citation of dataset `IMF:WEO(1.0.0)`, a portal URL resolved for
  it and the catalogue reported no usable name
- **THEN** `body.title` SHALL read `IMF:WEO(1.0.0) dataset`,
  `body.source.attachment.title` SHALL read the URN shortened to the channel's budget with `dataset`
  appended after the shortening, and the citation SHALL still become a pill

#### Scenario: A named and an unnamed dataset produce the same label shape

- **WHEN** one report converts a dataset citation whose name resolved and another whose name did not
- **THEN** both pills SHALL read `<leading string, shortened> dataset` and both cards SHALL read
  `<leading string> dataset`, the two differing only in whether the leading string is the name or the
  URN

#### Scenario: The pill and the card say different things about one dataset

- **WHEN** a dataset citation resolves the name `Primary Commodity Prices` and a portal URL, and the
  channel's pill budget is 20 characters
- **THEN** the pill SHALL read that name shortened to 20 characters followed by ` dataset`, the word
  appended after the shortening, and the card SHALL read `Primary Commodity Prices dataset`, the whole
  name with the same trailing word

#### Scenario: A dataset whose last-update date is unknown has no date in its title

- **WHEN** the list-datasets tool reports the cited dataset with an id, a name and a URL but no
  last-update date
- **THEN** `body.title` SHALL read `<name> dataset` and end there, with no dash, no empty date and no
  placeholder text, and `body.quote` SHALL be absent

#### Scenario: The last-update date is carried as the tool reported it

- **WHEN** the tool reports the cited dataset `World Economic Outlook` with the last-update date
  `2025-04-30`
- **THEN** `body.title` SHALL read `World Economic Outlook dataset - last update 2025-04-30`, that
  date unchanged, the pill SHALL carry no date, and the app SHALL NOT reformat the date into another
  format or into a relative phrase

#### Scenario: A document's publication date is on the card and on the pill

- **WHEN** the step converts a citation of document 12, page 13, and the document-metadata resource
  reported the title `Market Outlook 2025` and the publication date `2025-11-20` under the
  configured date key
- **THEN** `body.title` and `body.source.attachment.title` SHALL both read
  `Market Outlook 2025, page 13 - published 2025-11-20`

#### Scenario: The pill budget never cuts the publication date

- **WHEN** the channel sets a pill budget shorter than the document's title, and a publication date
  resolved
- **THEN** `body.source.attachment.title` SHALL read the shortened title with its ellipsis, then
  `, page <ix> - published <date>` in full

#### Scenario: An untitled document with a publication date keeps the marker label and the date

- **WHEN** the step converts a citation of document 12, page 13, no title resolved for that
  document, and the publication date `2025-11-20` resolved
- **THEN** `body.title` and `body.source.attachment.title` SHALL both read
  `doc 12, page 13 - published 2025-11-20`

#### Scenario: A document without a usable publication date has no date in its title

- **WHEN** the channel names no date key, or the cited document's metadata carries nothing under it,
  or carries an empty string or a value that is not a string
- **THEN** `body.title` and `body.source.attachment.title` SHALL end at `, page <ix>`, with no dash,
  no empty date and no placeholder text

#### Scenario: The publication date is carried as the metadata gives it

- **WHEN** the document-metadata resource gives the publication date `2025-11-20T00:00:00`
- **THEN** the card SHALL read `<title>, page <ix> - published 2025-11-20T00:00:00`, and the app
  SHALL NOT reformat the date
