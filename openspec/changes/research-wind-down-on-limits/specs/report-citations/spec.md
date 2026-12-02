# Spec Delta

## MODIFIED Requirements

### Requirement: A citation step runs on the settled report before delivery

The app SHALL run one citation step per turn, after the report review loop has settled on the draft
to deliver (see **report-composition**) and before that draft's text is appended to the assistant
message content. The step SHALL NOT run at all on a turn that delivers no report.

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

After a run whose research stopped at a limit, the app SHALL put the channel's
`research_stopped_note` before the text the step produces, as a paragraph of its own (see
**research-wind-down**). The note is the one other addition to the delivered text. It is not part of
the draft, so the step does not process it and it alters no part of the draft.

The text the step produces SHALL be the text appended to the assistant content, after the note on a
stopped run, and the assistant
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
  section, and research did not stop at a limit
- **THEN** the text appended to the assistant content SHALL carry the marker tags of the converted
  citations and the built section, and SHALL be the post-processed text rather than the draft the
  review judged
- **AND** the turn's research record SHALL hold the draft the review judged, unchanged, as the last
  of its drafts, and SHALL hold no copy of the delivered text
