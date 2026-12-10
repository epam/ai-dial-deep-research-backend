## MODIFIED Requirements

### Requirement: A turn never fails once its report is written

A report costs a whole research run, so once the report loop has settled a draft the turn SHALL
complete without a protocol error, whatever fails after that point. A cancellation is the one
exception, because the connection is gone. Every later step SHALL absorb its own failure, keep what
it already did, and record the failure once (**logging-policy**): the phrase replacement (see
**forbidden-phrases**), the citation step, appending the report, sending its annotations, recording
the citation outcome, and saving the turn's state. Through StatGPT this decides whether the user
gets the report at all, because StatGPT shows a report only when Deep Research's answer ends without
an error and its state says research started.

The final save SHALL still close the conversation. It uploads no image: every image of its research
record is a placeholder (**A research record's images are uploaded only when the run failed**),
and the state SHALL be saved with the research-started flag set, like that of any turn whose report
was delivered. The state SHALL be encoded as JSON before the turn's one state write. When building
or encoding it fails, the turn SHALL save the closing state instead: the turn's `CrossTurnPrepState` with the
research-started flag set, no preparation agent messages, no preparation reviews, no research
record and no failure flag. The closing state closes the conversation as the full state would, so
the same research cannot run again in it, and the turn SHALL still complete without an error.

Two outcomes of a failed step are accepted, because only a bug or a closed choice causes them.
When appending the report itself fails, the report does not reach the user, yet the saved state
closes the conversation. When the choice is closed, it takes no state, so the answer carries none:
through DIAL Chat the conversation stays open, and through StatGPT the report is not shown as a
report, because StatGPT then reads the answer as a clarification. A closed choice also refuses the
report's content, so the report most likely did not reach the user either.

#### Scenario: The final save makes no files call

- **WHEN** research delivered its report and its research-agent messages carry images
- **THEN** the final save SHALL neither resolve the DIAL files bucket nor upload any image, and its
  state SHALL be saved with each image replaced by its placeholder and the research-started flag set

#### Scenario: The full state cannot be saved after the report

- **WHEN** research delivered its report and building or encoding the turn's full state then
  raises
- **THEN** the turn SHALL save the closing state, SHALL end without a protocol error, and SHALL
  record the failed save once (**logging-policy**)
- **AND** the next request in that conversation SHALL be refused as a conversation whose report was
  delivered, so no research runs and no snapshot is resumed
- **AND** through StatGPT, Deep Research's answer SHALL carry a state whose research-started flag is
  set, so StatGPT shows the report to the user

#### Scenario: An unexpected failure in the citation step

- **WHEN** the report loop settled a draft and the citation step raises outside its own passes
- **THEN** the turn SHALL deliver the replaced draft (see **forbidden-phrases**), and SHALL end
  without a protocol error

#### Scenario: A delivered report through StatGPT

- **WHEN** a turn called through StatGPT delivers its report, and the citation step or the encoding
  of the full state then fails
- **THEN** Deep Research's answer SHALL end without an error and carry a state whose
  research-started flag is set, so StatGPT shows the report to the user

#### Scenario: A citation-step failure after a replacement

- **WHEN** a client rule forbids "jobless rate", the settled draft writes "The jobless rate rose.",
  and the citation step raises outside its own passes
- **THEN** the turn SHALL deliver "The unemployment rate rose.", and SHALL end without a protocol
  error
