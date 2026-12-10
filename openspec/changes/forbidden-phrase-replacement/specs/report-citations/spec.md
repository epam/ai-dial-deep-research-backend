## MODIFIED Requirements

### Requirement: A citation step runs on the settled report before delivery

The app SHALL run one citation step per turn, after the report review loop has settled on the draft
to deliver (see **report-composition**) and before that draft's text is appended to the assistant
message content. The step SHALL NOT run at all on a turn that delivers no report.

On a channel whose client rules forbid phrases, the phrase replacement runs first. In this
requirement, the settled draft is the replaced draft (see **forbidden-phrases**): the draft the
review settled on, after that replacement.

The step SHALL be the only thing that alters the settled draft, and it SHALL make exactly three
kinds of alteration, in this order:

1. **Remove everything that points the reader outward** — every hyperlink form the
   **report-composition** capability enumerates, each repaired the way that capability states: the
   label kept where the form has one, the construct deleted whole where it has none. That capability
   owns which forms count and how each is repaired; this step owns only that they go first.
2. **Replace each convertible citation marker** with that citation's marker tag.
3. **Append the References section** the app builds from the cited sources' metadata (see the
   References-section requirement below). It is an addition only: this step removes no text the
   writer wrote, including a references section the writer wrote itself.

The order is fixed so the outcome is deterministic. The first two do not repair each other's input:
link removal runs first, and citation conversion then reads the text it produced, making no
distinction about where a marker came from. The third is ordered last for a stronger reason than
determinism — it writes text the two passes before it would otherwise act on, and the app's own
markup is not the writer's output to be repaired. Nothing else about the draft SHALL be rewritten,
reordered, shortened or reformatted, and the step SHALL NOT call a model.

The text the step produces SHALL be the text appended to the assistant content, and the assistant
content is the one place the delivered report is kept. The research record keeps each draft as the
writer wrote it (**research-resume**), not the delivered text, and no later turn reads a delivered
report back. That text carries the marker tags, which are markup only this feature's reader understands: a renderer
that knows them replaces each tag with a pill, and one that does not either drops the tag or shows
it. This is a property of the delivered report, not an accident, and the failure modes it creates
are covered by the delivery-failure requirement below and by the **research-execution** capability.

#### Scenario: The step runs once on the settled draft

- **WHEN** the report review loop settles on a draft and the turn is about to deliver it
- **THEN** the citation step SHALL run once on that draft, before any of its text reaches the
  assistant message content, and the loop SHALL NOT be re-entered

#### Scenario: An unreviewed draft still gets the deterministic edits

- **WHEN** an instance configures `max_report_versions` as 1, so the first draft is delivered with
  no review call at all, and that draft carries a bare URL beside a convertible citation
- **THEN** the step SHALL still run on it: the URL SHALL be gone from the delivered text, the
  citation SHALL be converted and the References section SHALL be built, because the step is gated
  on a report being delivered and never on a review having judged it

#### Scenario: A turn with no report runs no citation step

- **WHEN** a turn ends without a delivered report — the preparation agent asked a clarifying
  question, or the turn failed
- **THEN** no citation step SHALL run, no annotations SHALL be emitted and no References section
  SHALL be built

#### Scenario: The delivered text is the assistant content

- **WHEN** the citation step converts citations in the settled draft and builds its References
  section
- **THEN** the text appended to the assistant content SHALL carry the marker tags of the converted
  citations and the built section, and SHALL be the post-processed text rather than the draft the
  review judged
- **AND** the turn's research record SHALL hold the draft the review judged, unchanged, as the last
  of its drafts, and SHALL hold no copy of the delivered text

### Requirement: A citation failure costs the citations, never the report

On a channel whose client rules forbid phrases, the phrase replacement runs first. In this
requirement, the settled draft is the replaced draft (see **forbidden-phrases**): the draft the
review settled on, after that replacement.

No failure in the citation step SHALL fail the turn, discard the report, or delay it beyond the
step's own work. On any of the following the app SHALL deliver the report with the affected markers
left as text, and SHALL convert whatever remains:

- no configured file-sharing tool;
- the configured tool is absent from the server's advertised tools;
- the tool call raises, times out, or reports an error;
- the tool returns no structured result;
- the structured result cannot be read as an id-to-URL mapping;
- an id is missing from an otherwise valid response.

Each of these SHALL be logged once, naming the failure kind, at the level the **logging-policy**
capability's level semantics give it. **No configured file-sharing tool is not a failure**: only a
deployment with no document server can be configured that way, so it has no document citations to
convert, and this is a routine expected outcome of every turn it serves — recorded at DEBUG rather
than warning on each report. The other
five SHALL each be a WARNING — an id missing from an otherwise valid response included, since it
costs the reader a pill the report was written to offer.

**A failure of the list-datasets call costs the dataset citations their pills**, and is graded
exactly as the file-sharing failures are, for the same reason: it is the one resolution that makes a
dataset citation convertible. On any of the following the app SHALL deliver the report with every
dataset marker left as text, and SHALL convert whatever document citations it otherwise would:

- no dataset server configured, and so no list-datasets tool;
- the configured tool is absent from the server's advertised tools;
- the tool call raises, times out, or reports an error;
- the tool returns no structured result;
- the structured result cannot be read as a list of dataset records;
- a cited dataset id is missing from an otherwise valid answer, or its record carries no usable URL.

**No configured list-datasets tool is not a failure** and SHALL be recorded at DEBUG, for the
reason the absent file-sharing tool is: a dataset server must name the tool, so only a deployment
with no dataset server can be configured that way, and such a channel cites no dataset — warning on
every report it delivers would report its configuration as a fault. The other five SHALL each be a
WARNING. A dataset whose record carries **no URL** is the one member of that list which is **not** a
fault of the server: whether a dataset has a portal page is the channel's own data, so it SHALL be
recorded at DEBUG and read from the gap between the requested and resolved dataset counts on the
step's own event (see **logging-policy**).

**A failure of the document-metadata read costs a label and a row's cells, never a pill**, so it is
graded one step lower throughout. On any of the following the app SHALL convert every citation it
otherwise would, labelling from the marker whatever it could not label from a title, and building
each affected References row from what is known about its source:

- no document server configured, and so no document-metadata resource;
- the read raises, times out, or reports an error;
- the answer cannot be read as an id-to-metadata object;
- a requested id is absent from the answer, or carries no usable value under a configured key.

**No configured resource is not a failure** and SHALL be recorded at DEBUG, for the same reason the
absent file-sharing tool is: a document server must name the resource, so only a deployment with no
document server can be configured that way, and it has no document citations to label. The read raising and an unreadable answer SHALL each be a
WARNING, both being misconfiguration or a server in breach of its contract. **A document that simply
has no title SHALL NOT warn**: a channel's metadata is its own, a missing key there is data variance
rather than a fault, and it costs a plainer label and an emptier row rather than anything the reader
loses. How many titles resolved is carried by the step's own event instead (see **logging-policy**).

**Every record the citation step emits carries counts and the failure kind, and nothing drawn from
a document.** The service's own call sites SHALL NOT log, at any level: a returned URL, any part of
one, a file name taken from one, a document title, or a cited document's id. The mapping is a tool
response body and the metadata object is a resource body, which the content allowlist keeps out of
log records, and the allowlist's permission for DIAL relative `files/...` paths covers URLs the
service handles itself elsewhere — a failed image download it reports — and does not reach into
either. What a record may carry about documents is therefore how many: how many were cited, how many
resolved, how many ids the response omitted, how many titles were found. The same holds of
datasets, and of everything a dataset record carries: a dataset's name, its portal URL and any part
of one, and a cited dataset's id SHALL NOT be logged at any level. A References row's cell values are
the same server-reported content and SHALL NOT be logged either. The one name a record may
carry is the configured tool's, which the allowlist allows as a tool name and which is what makes a
misconfiguration warning actionable.

The step SHALL NOT emit a marker tag it has no annotation for. A tag whose annotation never reaches
the reader — because the step could not emit the array, or because something downstream dropped it —
costs that citation entirely rather than degrading to a visible marker, which is why the two halves
are always produced together.

**A failure in the step's own work is not in the list above, and is handled by stage.** The three
alterations fail independently, and each keeps whatever the earlier ones finished:

- The **link pass** raising SHALL deliver the settled draft untouched, with no tag, no annotation and
  no References section. Such a delivery may still carry a hyperlink, which the
  **report-composition** capability's guarantee otherwise forbids. The two rules are ordered here
  rather than left to an implementer's judgement: a finished report reaches its reader, and the
  breach is in the logs.
- The **conversion** raising — marker parsing, block classification, tag replacement, payload
  building — SHALL deliver the text the link pass produced, so the hyperlink guarantee still holds,
  with no tag, no annotation and no References section.
- The **References build** raising SHALL deliver the converted text with every pill it earned, no
  References section and no row annotation, since the section and its row annotations are the only
  things that pass produces. It SHALL NOT cost a citation its pill, the conversion having already
  finished.
- The **emission** failing after the text was appended leaves that text's tags unclaimed, and the
  client shows an unclaimed tag to the reader as text. An openable References row then shows its
  tag and no name, because the tag stands in place of the name; the cost is accepted, since the
  same failure already costs every inline pill. The step SHALL NOT re-send the
  array and SHALL NOT edit the appended content, which DIAL's append-only content makes impossible.

Each of these SHALL be logged once as a WARNING naming the failure kind, and none SHALL fail the
turn.

#### Scenario: A failing tool call delivers the report unconverted

- **WHEN** the file-sharing tool call raises
- **THEN** the report SHALL be delivered with every marker as text, no marker tag and no annotation
  SHALL be emitted, the turn SHALL complete successfully, and one warning SHALL name the failure

#### Scenario: An unreadable response delivers the report unconverted

- **WHEN** the tool responds with something that is not an id-to-URL mapping
- **THEN** the report SHALL be delivered with every marker as text, the turn SHALL complete
  successfully, and one warning SHALL name the failure

#### Scenario: A configured tool the server does not advertise

- **WHEN** a server's configured file-sharing tool name is absent from the tools it advertises
- **THEN** the turn SHALL run normally, the report SHALL be delivered with every marker as text, and
  one warning SHALL name the missing tool

#### Scenario: A failing metadata read still delivers every pill

- **WHEN** the file-sharing tool resolved three documents and the document-metadata read then raises
- **THEN** every citation of those three documents SHALL still become a pill, every label SHALL read
  as the marker did, the References section SHALL still carry a row per cited document reading
  `doc <id>`, the turn SHALL complete successfully, and one WARNING SHALL name the failure

#### Scenario: An unreadable metadata answer still delivers every pill

- **WHEN** the metadata read answers with something that is not an id-to-metadata object
- **THEN** every convertible citation SHALL still become a pill labelled from its marker, and one
  WARNING SHALL name the failure

#### Scenario: A document without a title does not warn

- **WHEN** the metadata answer carries two of the three requested documents with a usable title and
  the third without one
- **THEN** two documents' citations SHALL be labelled with their titles, the third's with its marker
  text, and no WARNING SHALL be emitted for the missing title

#### Scenario: An exception in the link pass delivers the settled draft

- **WHEN** the link removal raises on the settled draft
- **THEN** that draft SHALL be delivered exactly as the phrase replacement left it, no annotation
  and no References section SHALL be emitted, the turn SHALL complete successfully, and one WARNING SHALL
  name the failure

#### Scenario: An exception in the conversion keeps the link removal

- **WHEN** the link pass completed and the marker parsing then raises
- **THEN** the link-free text SHALL be delivered with every citation marker in place, no annotation
  and no References section SHALL be emitted, and one WARNING SHALL name the failure

#### Scenario: An exception in the References build keeps the pills

- **WHEN** the conversion completed and the References build then raises
- **THEN** the converted text SHALL be delivered with every marker tag and every annotation it
  earned, no References section and no row annotation SHALL be emitted, the turn SHALL complete
  successfully, and one WARNING SHALL name the failure

#### Scenario: A failed emission leaves its tags unclaimed

- **WHEN** the report text carrying marker tags has been appended and sending the annotations array
  then fails
- **THEN** the turn SHALL complete successfully, one WARNING SHALL name the failure, and the step
  SHALL NOT attempt to re-send the array or to alter the appended content

#### Scenario: A report with no citations gets no tag and no annotation

- **WHEN** the settled draft cites no document at all
- **THEN** no file-sharing call SHALL be made, no metadata read SHALL be made, no annotations SHALL
  be emitted, and the delivered text SHALL carry no marker tag — differing from the settled draft
  only where the link pass removed something and where the References section says that nothing was
  cited
