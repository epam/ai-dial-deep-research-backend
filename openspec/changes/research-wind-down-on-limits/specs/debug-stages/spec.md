# Spec Delta

## MODIFIED Requirements

### Requirement: The debug stages are the tool, review, revision and snapshot stages

These stages SHALL be debug stages: tool result stages (`[TOOL]`), research-review stages
(`[RESEARCH REVIEW RESULT]`, the exhausted-budget one included), report-review stages
(`[REPORT REVIEW RESULT]`, the delivered-without-review one included), the failed-revision stage
(`[REPORT REVISION FAILED]`), the research-stopped stage (`[RESEARCH STOPPED]`, see
**research-wind-down**) and the snapshot stages (`[DEBUG]`). The activity stage SHALL NOT be a
debug stage. The note at the top of a stopped run's report is assistant content, not a stage, so
hiding the debug stages does not hide it. Requirements elsewhere that describe these stages describe their content when they are
emitted.

#### Scenario: The activity stage stays when debug stages are hidden

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and research moves from one step to the next
- **THEN** the turn SHALL still emit the activity stage naming the current step

#### Scenario: A budget-exhausted announcement is hidden with the reviews

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and the iteration cap leaves the last iteration unreviewed
- **THEN** the turn SHALL emit no exhausted-budget stage

#### Scenario: A stop at a limit is hidden, and its note is not

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and research stops at a limit
- **THEN** the turn SHALL emit no `[RESEARCH STOPPED]` stage, and the delivered report SHALL still
  start with the channel's `research_stopped_note`

#### Scenario: A failed revision is hidden

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and the report call writing a revision fails, so the
  previous draft is delivered
- **THEN** the turn SHALL emit no `[REPORT REVISION FAILED]` stage and SHALL still deliver the
  previous draft
