# Spec Delta

## MODIFIED Requirements

### Requirement: The research record holds the research graph's state and every model output

A research record SHALL hold a header and the research graph's state. The header is the format
version, the plan id that was current when research started, whether the record may be resumed,
the reason when it may not, and the resume point, which a completed run's record leaves absent
because it names no node to re-enter. The resume point is named in the app's own terms
(research, research review, report, report review), not by graph node. The research graph's state
SHALL be:

| Field | What it holds |
|---|---|
| `research_query` | The query as preparation finalized it. |
| `approved_plan` | The plan the user approved. |
| `research_agent_messages` | Research-agent's conversation: the first instruction, its model replies and tool results, and the instruction for each further iteration. |
| `research_iteration` | How many research iterations have finished. |
| `research_reviews` | Each research-review response, whole, assessment included, in order. |
| `reports` | Each draft, in order. |
| `report_reviews` | One entry per report-review round: the draft number, the violations the app's own report rules found, the blind review's response and the grounded review's response. A review call that failed leaves its response absent, and a grounded review that answered with no text counts as failed. |
| `report_revision_failed` | Whether the latest revision failed. |
| `research_stopped_by` | The limit that stopped research, `time` or `context` (see **research-wind-down**); absent while research has not stopped. A record without the field reads as one whose research did not stop. |
| The data-query records | The turn's data-query records, as one JSON-encoded string. |

Values a node needs and the state does not hold SHALL be derived by that node on every run, so a
fresh run and a resumed run derive them the same way: the plans research-review and the writer
list are the approved plan followed by each research review's next steps; the number of plans that
routes research-review is one plus the reviews that returned next steps; the draft number is the
number of drafts; and the writer's revision instruction joins, from the latest `report_reviews`
entry only, the rule violations, then the blind review's violations, then the grounded review's
items. Only responses that are present are read: an absent review contributes nothing, so it is
never read as an approval and never parsed into an error. Resuming SHALL only load the state and
enter the graph at the resume point.

The record's fields SHALL be read back as the same types a fresh run holds: a research review or a
report review is restored as its model, never left as a plain dict, so a node reads the same
object on a resumed run as on a fresh one.

#### Scenario: Reviews written and read in the same run

- **WHEN** research runs two iterations and research-review returns next steps after the first
- **THEN** the routing SHALL count two plans, and the writer's request SHALL list the approved plan
  and those next steps as plans 1 and 2

#### Scenario: Reviews read back from a snapshot

- **WHEN** a run fails after one research review and one report-review round, and a later turn
  resumes it
- **THEN** the resumed state SHALL hold the research review and the report review as models equal
  to those saved, and the resumed nodes SHALL list the same plans and build the same revision
  instruction as the failed run would have

#### Scenario: A resumed run that fails again

- **WHEN** a resumed run adds a research review and then fails again
- **THEN** the new snapshot SHALL hold the restored reviews followed by the new one, in order, with
  none repeated

#### Scenario: A failed review call leaves no violations

- **WHEN** the blind review call fails in a report-review round
- **THEN** that round's entry SHALL hold no blind review response, and the next revision
  instruction SHALL carry the rule violations and the grounded review's items only

#### Scenario: A grounded review that answers with no text

- **WHEN** the grounded review's model call returns no text in a report-review round
- **THEN** that round's entry SHALL hold no grounded review response, as for a failed call, and the
  writer and the router after report-review SHALL read the round's other parts without raising

#### Scenario: A stop survives a resume

- **WHEN** research stopped at the context limit, the report call then failed, and a later turn
  resumes the run
- **THEN** the snapshot SHALL hold `research_stopped_by` as `context`, and the resumed state SHALL
  hold the same value

#### Scenario: A record from before the stop field

- **WHEN** a resumable snapshot written without `research_stopped_by` is read
- **THEN** it SHALL read as a snapshot whose research did not stop, and SHALL NOT be discarded for
  the missing field

#### Scenario: Data-query records survive a client's chunk merge

- **WHEN** the turn captured data-query records, one of whose server elements holds a list of
  objects that carry an `index` key, and the client rebuilds the streamed failed answer with the
  DIAL SDK's chunk merge before sending it back
- **THEN** the snapshot SHALL hold the records as one JSON-encoded string, and the records SHALL
  read back unchanged. The SDK's chunk merge re-slots any list of objects that carry an `index` key
  and deletes the key, but it does not reach inside a string
