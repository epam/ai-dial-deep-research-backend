## MODIFIED Requirements

### Requirement: Reports carry no meta-annotations about the research process

The report SHALL NOT contain annotations about the research process or the model's own
certainty: confidence scores or ratings, certainty or reliability labels, complexity or
difficulty ratings, processing or elapsed times, iteration counts, or token usage. This covers
both explicit fields (`Confidence: High`, `Complexity: moderate`, `Processing time: 4m 12s`)
and equivalent prose or table cells.

The report SHALL NOT list the sources or the searches that research used. The **source-selection**
rule "Supporting context and omitted content" owns this instruction, and the rules of
**source-selection** own which statements about missing evidence are required. The review step
SHALL still treat honest qualification of the evidence in prose as correct, and SHALL NOT report
it as a prohibited annotation. A statement labelled as the report's own inference is not
qualification of the evidence: the report infers nothing (see **faithful-relay**).

Evidence the run could not obtain falls on the permitted side of that line, and important
evidence must be reported. When evidence for an item that the research question or the approved
plan asks for could not be retrieved — a tool failed for it, per the **tool-call-fault-tolerance**
capability, and no other result supplies it — the report SHALL state that it could not be
retrieved and what therefore cannot be concluded, because a reader who is not told would take the
report as complete. It SHALL NOT name the tool, give the error or its status, or say how many
attempts were made: those are facts about the run, which this requirement bans, and the reader can
act on none of them.

The review step SHALL enforce this boundary as it enforces the rest of this requirement. Its
checklist is closed — it reports only the violations it is given — so a draft naming the failed
tool or counting the attempts is caught only if the list says so. The blind review cannot enforce
the obligation to state evidence lost to a failed tool, because it does not receive the findings.
The grounded review receives the findings but not this obligation: it judges only the
source-selection rule "When to say that evidence is missing". So this obligation rests on the
report writer, which sees the failed results among its findings.

#### Scenario: A draft naming the failed tool is sent back

- **WHEN** a draft states that a tool failed, names it, or says how many attempts were made
- **THEN** the review step SHALL require its removal, as it does for any other annotation about the research process

#### Scenario: Confidence annotation forces a revision

- **WHEN** a draft ends a section with `Confidence: High (3 sources)`
- **THEN** the review step SHALL require its removal, and the delivered report SHALL NOT
  contain it

#### Scenario: Prose qualification of evidence is kept

- **WHEN** a draft gives two differing values for one figure, each with its own citation, and
  says that the sources give different values
- **THEN** the review step SHALL NOT treat that as a prohibited annotation and SHALL NOT
  require its removal

#### Scenario: The writer is told once not to list the searches

- **WHEN** the report writer's system prompt is rendered
- **THEN** the writer part of the source-selection rule "Supporting context and omitted content"
  SHALL tell it not to list the sources or the searches that research used, and its "Never
  include" list SHALL NOT repeat that instruction

#### Scenario: No processing time in the report

- **WHEN** a research run takes several minutes across many iterations
- **THEN** the report SHALL state neither the elapsed time nor the number of iterations or tool
  calls it took

#### Scenario: Important evidence that could not be retrieved is stated

- **WHEN** a tool the run needed failed and the evidence it would have produced is absent from the
  findings
- **THEN** the report SHALL state, when the research question or the approved plan asks for that
  evidence, that it could not be retrieved and what cannot be concluded from its absence, and
  SHALL NOT state which tool failed, how it failed, or how many attempts were made

### Requirement: Both report reviews judge by the writer's rules and write a violation the same way

The blind review and the grounded review SHALL judge a draft only against the writer's rules, with
their terms and exceptions: the writer applies each item as written, so an item that a writer rule
does not back asks for what the writer was never told to do. The blind review, which does not see
the sources, judges these rules as far as the draft shows them. A sentence that settles what a rule
means SHALL be in that policy's terms or its writer part, which the writer and both reviews read,
never in a blind part alone.

Both reviews SHALL receive the same instruction on how to write a violation:

- one item for each violation, which gives the name of the rule that the passage breaks, the passage
  quoted exactly, what is wrong, and the one change that makes the passage meet the rule;
- the smallest change that keeps the values and the answer, and no choice of changes;
- a request to remove content only when a rule excludes it, never a request to move content that
  a rule requires, and never a request for content that a rule excludes;
- for an item that asks to add values, the section and the form that the rules require.

The blind review's output field and the grounded review's answer format SHALL NOT repeat that
instruction: the output field says to write each entry as the instructions say, and the answer
format sets only the shape of the numbered list. The revision request makes the writer follow a rule over an item
that conflicts with it (see "A revision applies the listed changes and keeps the rest of the
draft").

#### Scenario: Both reviews carry the same item format

- **WHEN** the blind review's and the grounded review's prompts are rendered
- **THEN** both SHALL carry the same "How to write a violation" instruction

#### Scenario: A review item offers no choice

- **WHEN** a draft gives three values of one data query in sentences
- **THEN** the review item SHALL ask for one change, a table of that data query in the section that
  the values belong to, and SHALL NOT offer to put them in a table or to remove them

#### Scenario: A faulty near match is corrected, not removed

- **WHEN** a draft gives a near match that rule 9 requires, and the near match lacks the statement
  of how it differs from the requested fact
- **THEN** the review item SHALL ask to add that statement, and SHALL NOT ask to remove the near
  match
