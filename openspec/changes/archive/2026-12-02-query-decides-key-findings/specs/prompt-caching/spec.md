## MODIFIED Requirements

### Requirement: Prefix-stable report revision assembly

A report revision's request SHALL extend the previous draft's request rather than replace any part
of it: the system prompt, the findings transcript, the report request and, when there is one, the
added-scope note stay byte-identical, and the revision inputs — the draft being revised, the review's instructions, and the measured word
count with the ceiling — are **appended after** them. Successive report calls within one research
run therefore share a byte prefix covering everything the first draft was written from, which is
the bulk of the request.

This is the same shape as research-review's prompt assembly, applied to a different call: content
that grows across calls goes after content that does not.

**report-review's user message SHALL follow the same rule**: the configured structure, the protected
sections, the ceiling, the research question and the approved plan first — all constant across the
review calls of one run — then the draft and its measured word count last.

**The added-scope note SHALL come after every message that the call has without it**: after the
report request in the writer's call, and after the review request in both reviews' calls. It is
fixed for the run, so each call keeps the prefix it has without the note, and every draft of a run
gets the same note at the same place.

#### Scenario: A revision extends the draft's prefix

- **WHEN** the report node writes revision N+1 after draft N in the same research run
- **THEN** revision N+1's request SHALL start with the same bytes as draft N's request up through
  the end of the report request section, with the draft, the instructions, and the counts following
  after that common prefix

#### Scenario: The note keeps the prefix

- **WHEN** the added-scope call named scope, and the report node writes draft 2
- **THEN** draft 2's request SHALL start with the same bytes as draft 1's request, the note
  included, with the revision request after it

#### Scenario: Revision inputs are never inserted before the transcript

- **WHEN** a revision's inputs are assembled
- **THEN** neither the review instructions nor the previous draft SHALL be placed ahead of the
  findings transcript or the system prompt, since doing so would invalidate the cached prefix for
  every subsequent call in the run
