## MODIFIED Requirements

### Requirement: The debug stages are the tool, review, revision and snapshot stages

These stages SHALL be debug stages: tool result stages (`[TOOL]`), research-review stages
(`[RESEARCH REVIEW RESULT]`, the exhausted-budget one included), report-review stages
(`[REPORT REVIEW RESULT]`, the delivered-without-review one included), the failed-revision stage
(`[REPORT REVISION FAILED]`), the added-scope stage (`[ADDED SCOPE]`) and the snapshot stages
(`[DEBUG]`). The activity stage SHALL NOT be a
debug stage. Requirements elsewhere that describe these stages describe their content when they are
emitted.

#### Scenario: The activity stage stays when debug stages are hidden

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and research moves from one step to the next
- **THEN** the turn SHALL still emit the activity stage naming the current step

#### Scenario: A budget-exhausted announcement is hidden with the reviews

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and the iteration cap leaves the last iteration unreviewed
- **THEN** the turn SHALL emit no exhausted-budget stage

#### Scenario: The added-scope stage

- **WHEN** `SHOW_DEBUG_STAGES` is `true` and the report node has made the added-scope call
- **THEN** the turn SHALL emit one `[ADDED SCOPE]` stage before the first draft: its title says
  whether the plan adds scope or the call failed, with the call's duration; its body gives the
  answer that the writer and both reviews get, says that no call gets a note, or gives the error

#### Scenario: The added-scope stage is hidden

- **WHEN** `SHOW_DEBUG_STAGES` is `false`
- **THEN** the turn SHALL emit no `[ADDED SCOPE]` stage, and the writer and the reviews SHALL still
  get the added-scope note

#### Scenario: A failed revision is hidden

- **WHEN** `SHOW_DEBUG_STAGES` is `false` and the report call writing a revision fails, so the
  previous draft is delivered
- **THEN** the turn SHALL emit no `[REPORT REVISION FAILED]` stage and SHALL still deliver the
  previous draft
