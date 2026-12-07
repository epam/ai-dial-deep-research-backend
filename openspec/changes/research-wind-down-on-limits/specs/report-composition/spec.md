# Spec Delta

## MODIFIED Requirements

### Requirement: Reports carry no meta-annotations about the research process

The report SHALL NOT contain annotations about the research process or the model's own
certainty: confidence scores or ratings, certainty or reliability labels, complexity or
difficulty ratings, processing or elapsed times, iteration counts, or token usage. This covers
both explicit fields (`Confidence: High`, `Complexity: moderate`, `Processing time: 4m 12s`)
and equivalent prose or table cells.

The report writer SHALL NOT give an account of how research searched, such as which sources it
checked, or that one source does not give a fact that another source gives. Which statements about
missing evidence are required is owned by **source-selection**. The review step SHALL still treat
honest qualification of the evidence in prose as correct, and SHALL NOT report it as a prohibited
annotation. A statement labelled as the report's own inference is not qualification of the
evidence: the report infers nothing (see **faithful-relay**).

Evidence the run could not obtain falls on the permitted side of that line, and important
evidence must be reported. When evidence for an item that the research question or the approved
plan asks for could not be retrieved — a tool failed for it, per the **tool-call-fault-tolerance**
capability, and no other result supplies it — the report SHALL state that it could not be
retrieved and what therefore cannot be concluded, because a reader who is not told would take the
report as complete. It SHALL NOT name the tool, give the error or its status, or say how many
attempts were made: those are facts about the run, which this requirement bans, and the reader can
act on none of them.

Items that research did not reach because it stopped at a limit fall on the permitted side too
(see **research-wind-down**). After such a stop, wherever a rule tells the report to say that the
sources do not give an item, the report SHALL state that it does not cover the item, because
research may not have searched for it. Evidence that a failed tool could not retrieve SHALL still be
stated as not retrieved, as the paragraph above requires. The report SHALL NOT say why research
stopped, or name the limit, the elapsed time or a token count. The note that tells the reader that
research stopped is the app's, outside the draft, and this requirement does not apply to it.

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

#### Scenario: The writer is told not to describe how research searched

- **WHEN** the report writer's system prompt is rendered
- **THEN** its list of what the report never includes SHALL name an account of how research
  searched, such as which sources it checked, or that one source does not give a fact that another
  source gives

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

#### Scenario: An item a stopped research did not reach is stated as not covered

- **WHEN** research stopped at a limit, and the findings give no value for a figure that the
  approved plan asks for
- **THEN** the report SHALL state that it does not cover that figure, SHALL NOT say that the sources
  do not give it, and SHALL NOT state the limit, the elapsed time or a token count

### Requirement: Reports contain no calculations

The report SHALL give every figure as a source states it, and SHALL compute nothing. A calculation
is arithmetic or modelling that produces a number no source gives: a growth rate derived from two
levels, a difference or a gap in percentage points, a ratio, a multiple such as "twice as large", a
share, a sum, an average, an elasticity or a regression estimate. A comparison that produces no new
number, such as which value is larger, a rank, or the direction of a change, is not a calculation
and stays allowed. A change of unit, scale or notation that needs no rate, such as a fraction
written as a percentage, and a rounding are not calculations, but they are not allowed either: the
definition SHALL say that the faithful-relay rule "Each figure with its source's value, unit and
period" forbids them (see **faithful-relay**, "Rule 4 — figures keep their source's value, unit and
period"). The definition SHALL NOT list them as allowed. A conversion that needs a rate, such as
into another currency, SHALL stay a calculation. The
writer's rule section and report review's check SHALL be built from this definition in one wording
(`CALCULATION_DEFINITION`), so the two cannot drift apart.

- **Report writer.** Its prompt SHALL carry this rule as a section of its own, headed "No
  calculation by research or the report". Flagging a computed number as the report's own inference
  SHALL NOT make it allowed. Where the question or the plan asks for a figure that only a
  calculation gives and no source states it, the report SHALL give the figures it is computed
  from, each with its citation, and SHALL say that the sources do not give the computed figure.
  Where the question names only a measure, such as an index, and no source states how to compute
  it, the report SHALL say that the sources give neither the figure nor how to compute it, and
  SHALL give none of the figures that it could be computed from. After research stopped at a
  limit, the report SHALL say instead that it does not cover the computed figure, or the figure and
  how to compute it (see **research-wind-down**).
- **Precedence.** This rule SHALL have the highest priority of all the rules: neither the research
  question, the plan, a section's description nor a client-specific rule SHALL override it, and both
  the writer and report review SHALL be told so in those words. The writer's list of rules that
  outrank the research question and the plan SHALL include this rule. Saying that the sources do not
  give a figure is a statement about the evidence, and SHALL NOT be read as the commentary on a
  declined instruction that **Protected sections and their rules survive any user instruction**
  forbids.
- **Report review.** The blind review's prompt SHALL carry a "No calculation by research or the
  report" check among its numbered checks: a number the draft presents as computed from other
  figures is a violation, even when the draft flags it as its own inference or a section's
  description or a client-specific rule asked for it. A comparison that produces no new number is
  not a violation. A number that carries its own citation, and that the draft does not present as
  computed, is not report review's to judge, because report review cannot see the sources. A
  figure computed from values for different requested facts, such as the difference between two
  growth rates, falls within this check. The blind part of the source-selection rule "Every current
  value, with its own source" SHALL say that its own check does not cover such a figure. The
  grounded review SHALL receive the writer's section in the same wording, so it also finds a
  computed number the draft presents as stated (see **faithful-relay**, "Rule 3 — the grounded
  review judges the "No calculation by research or the report" rule").

#### Scenario: The question asks for an elasticity no source states

- **WHEN** the question asks for the elasticity of import growth to GDP growth, the findings hold
  both growth series but no source that states the elasticity, and research did not stop at a limit
- **THEN** the report SHALL present both series with their citations, SHALL say that the sources do
  not give the elasticity, and SHALL NOT give an elasticity or a regression estimate of its own

#### Scenario: The question names an index that no source defines

- **WHEN** the question asks for a trade-openness index for Germany, no source states the index or
  how to compute it, the findings hold the exports, the imports and the GDP of Germany, and research
  did not stop at a limit
- **THEN** the report SHALL say that the sources give neither the index nor how to compute it, and
  SHALL NOT give the exports, the imports or the GDP as the figures the index is computed from

#### Scenario: A gap in percentage points between two cited values

- **WHEN** a draft states that one cited growth rate is 1.2 percentage points above another cited
  growth rate, and no source gives that gap
- **THEN** report review SHALL report a "No calculation by research or the report" violation

#### Scenario: A comparison is not a calculation

- **WHEN** a draft states that one cited growth rate is higher than another, without giving a new
  number
- **THEN** report review SHALL NOT report a "No calculation by research or the report" violation

#### Scenario: The definition allows no rounding and no conversion

- **WHEN** the writer's "No calculation by research or the report" section and the blind review's
  check of the same name are rendered
- **THEN** neither SHALL list a rounding or a change of unit, scale or notation as allowed, both
  SHALL say that the rule "Each figure with its source's value, unit and period" forbids them, and
  both SHALL say that a conversion that needs a rate, such as into another currency, is a
  calculation

#### Scenario: A client rule asks for a computed figure

- **WHEN** a channel's client rule asks the writer to give the year-on-year change of each series,
  and no source states those changes
- **THEN** the report SHALL give the cited values for each year, SHALL NOT compute the changes, and
  report review SHALL report a "No calculation by research or the report" violation for a draft
  that computed them

#### Scenario: A computed figure flagged as inference

- **WHEN** a draft gives the average of three cited yearly values and labels it as its own
  estimate
- **THEN** report review SHALL report a "No calculation by research or the report" violation

### Requirement: A review ↔ revise loop enforces the report rules before delivery

A finished draft SHALL be judged by an independent review step before it is delivered. That step's
first call, the **blind review**, SHALL read the draft, the configured report structure, the
protected sections, and the research question and plan — the last two because they are where a
user's formatting instruction lives, and without them the step cannot tell a legitimately-followed
instruction from an override of a protected rule. It SHALL judge the draft against the section
content rules, the protected sections and their rules, the prohibited meta-annotations, well-formed
Markdown, the citation format rules the **research-execution** capability defines, and the
blind-review part of every quality rule: the generic rules of every policy and the channel's client
rules (see **source-selection** and **faithful-relay**). These parts judge only
what the draft shows — how two values for one fact are presented, whether a value states its
described period, whether a near match says how it differs, whether a claim carries a citation —
because the blind review never sees the sources.

The review step SHALL make a second call beside it, the **grounded review**, which sees the
research transcript and judges the draft against the source-selection and faithful-relay rules'
writer parts, the writer's "No calculation by research or the report" rule, and the
grounded-review part of every other
quality rule, generic and client (see **faithful-relay**). The two calls SHALL run concurrently, and
the grounded review's items SHALL be appended to the blind review's violations, so the loop below
treats every item alike.

The section structure, the word ceiling, the absence of hyperlinks and the absence of emojis are not
the review step's to judge — the app checks those itself (see the
requirement above). The citation-format check becomes load-bearing with this change: the app parses
those markers out of the delivered report (see **report-citations**), so a draft that adopted
numbered footnotes would yield no pills at all, and this step is what pushes it back to the defined
form. It SHALL NOT be given the measured word
count or the ceiling: length needs no model — the app measures it and adds the length violation
itself (see the ceiling requirement).

The blind review's structured output SHALL be the violations alone, one entry per rule the draft
breaks and naming what to change; the grounded review answers with a numbered list of the same
kind. There SHALL be no separate approval field: an empty list SHALL
mean the draft is approved, so a remark that is not meant to block delivery cannot be expressed —
every returned violation forces a revision.

The blind review SHALL NOT receive the research findings: every criterion it judges is decidable
from the draft, the configuration, and the query and plan. Only the grounded review receives them.

**A failing review SHALL NOT cost the report.** If the blind review fails — an unparseable
structured response, a provider error, exhausted transient-drop retries — the turn SHALL NOT fail
and the failure SHALL be logged as a warning. The same holds for the grounded review: a failed
grounded review adds no item, and the blind review's violations still stand, as the grounded
review's items still stand when the blind review fails. This departs deliberately from
research-review, which is fail-loud because a broken verdict there means research of unknown
completeness; here the report already exists, and discarding a finished multi-minute run over a
formatting check is the worse outcome.

When both calls fail, the app has no verdict, so the two rules compose in one order, which SHALL
be: the measured count still applies. An over-ceiling draft whose review failed SHALL be revised on
the app-rendered length instruction alone; a draft within the ceiling SHALL be delivered as the
answer. A reviewed draft always has a rewrite in budget — the review is gated on the budget below —
so a failed review never has to reason about an exhausted budget.

**A swallowed revision failure ends the loop, overriding the count gate.** It is the third delivery
case beside "within the ceiling" and "budget exhausted": an over-ceiling draft MAY therefore ship
with
version budget still remaining, and that unresolved length SHALL be recorded in the logs exactly as
an exhausted budget is. The count gate above applies while revisions are still being written
successfully, not after one has failed.

**A failed revision SHALL NOT cost the report either.** Once a draft exists, no later failure in the
loop may discard it: if a revision's own model call fails — after its transient-drop retries, or on
a
non-retryable error such as an exceeded context length, which a revision is likelier to hit than the
first draft was because its request is strictly larger — the **previous** draft SHALL be delivered
and the failure logged as a warning. The turn SHALL NOT fail. Before this loop existed the report
was
written once and a failure had nothing to discard; adding revisions must not turn a finished report
into a failed turn.

When the review returns revision instructions, the report SHALL be rewritten against them and
judged again. The loop SHALL be bounded by a configured version budget (`max_report_versions`,
default 3, counting the first draft and every rewrite as one version each): a draft SHALL be
reviewed only while another version may still be written, so the last permitted version is
delivered as the answer without a further review. That final review is deliberately not run
because its verdict would be non-actionable — no rewrite may follow it — so the review would spend
a review's time and cost only to log problems the loop can no longer fix. An imperfect report is
delivered, the turn is never failed and the work is never discarded over a formatting verdict,
and the unreviewed delivery SHALL be announced (see the stage requirement above). A budget of one
SHALL mean the first draft is delivered with no review at all.

The review step SHALL judge the report as written. It SHALL NOT re-open evidence coverage or
request further research — that judgement belongs to research-review — and it SHALL NOT be able to
route control back to research-agent. The blind review's prompt SHALL still list, among what it does
not judge, whether a claim is true and whether the research was thorough, and SHALL NOT list whether
a source was the right one to use: how the draft presents the values of several sources is a
source-selection check it does judge. The grounded review's instructions SHALL list whether
the research was thorough among what it does not judge, and SHALL NOT list whether a claim is true
to its source, which is what it judges.

Once the loop has settled on the draft to deliver, that draft's wording is final: no later step may
rewrite, shorten, reorder, or reformat it. The one permitted exception is the citation step, which
replaces each citation marker it converts into an inline citation annotation with that citation's
marker tag and changes nothing else (see the **report-citations** capability). After research
stopped at a limit, the app also puts the channel's `research_stopped_note` before the delivered text
(see **research-wind-down**). The note is not part of the draft and changes none of its wording.
The review step judges the draft with its markers in place, which is the form the citation rules
are written against.

#### Scenario: Approved first draft is delivered as judged

- **WHEN** the review step approves the first draft, and research did not stop at a limit
- **THEN** that draft SHALL be delivered as the answer with no revision written and no rewording,
  its only permitted difference from the judged text being the citation markers the citation step
  replaced with marker tags

#### Scenario: Rejected draft is revised and judged again

- **WHEN** the review step returns revision instructions for the first draft and the version
  budget is 3
- **THEN** a revision SHALL be written against those instructions and SHALL itself be judged by
  the review step before delivery

#### Scenario: A violation always forces a revision, with no way to leave it merely informative

- **WHEN** the review step returns one violation on a draft it would otherwise consider fine to
  ship
- **THEN** the draft SHALL still be treated as not approved and a revision SHALL be written
  against that violation, because the schema has no field to mark a violation non-actionable

#### Scenario: Exhausted budget delivers the latest draft

- **WHEN** every review demanded a rewrite and the last permitted version has been written
- **THEN** the latest draft SHALL be delivered as the answer without a further review, the
  turn SHALL complete successfully, and the unreviewed delivery SHALL be recorded in the logs

#### Scenario: A failed blind review delivers a draft that is within the ceiling

- **WHEN** the blind review raises, or returns output that cannot be parsed into its verdict schema,
  after its transient-drop retries are exhausted, the draft is within the word ceiling, and the
  grounded review reports no item or fails too
- **THEN** the current draft SHALL be delivered as the answer, the turn SHALL complete
  successfully, and the failure SHALL be logged as a warning

#### Scenario: A failed blind review still shortens an over-long draft

- **WHEN** the blind review fails on a draft measuring 3,900 words against a ceiling of 2,750 and
  the version budget is not exhausted
- **THEN** a revision SHALL be written against the app-rendered length instruction, together with
  any item the grounded review reports, and the failure SHALL be logged as a warning

#### Scenario: A failed revision call delivers the previous draft

- **WHEN** a revision's model call fails — its transient-drop retries exhausted, or a non-retryable
  error such as an exceeded context length — after a first draft was already written
- **THEN** the previous draft SHALL be delivered as the answer, the turn SHALL complete
  successfully,
  and the failure SHALL be logged as a warning

#### Scenario: An over-long draft ships when the budget runs out

- **WHEN** the version budget is exhausted and the latest draft still measures above the ceiling
- **THEN** that draft SHALL be delivered as the answer, the turn SHALL complete successfully, and
  the
  unresolved length SHALL be recorded in the logs

#### Scenario: A forced revision carries an instruction even with nothing from the model

- **WHEN** the review step approves an over-long draft, so Python forces the revision
- **THEN** the report node SHALL receive the previous draft, its measured count, the ceiling, and a
  direction to shorten by rewriting, and SHALL NOT be invoked as if writing a first draft

#### Scenario: Version budget of one skips the review

- **WHEN** an instance configures a version budget of one
- **THEN** the first draft SHALL be delivered as the answer and no review SHALL be made

#### Scenario: Review cannot reopen research

- **WHEN** the review step judges a draft whose Key Findings rest on thin evidence
- **THEN** it SHALL confine its instructions to the report text and SHALL NOT cause another
  research iteration

#### Scenario: Review reports two differing values merged into a range

- **WHEN** a draft states "global GDP is forecast to grow by 3.3% to 3.5% in 2026" and cites two
  sources, each of which gives one end of the range
- **THEN** the review step SHALL report a violation asking for each value to be stated on its own,
  with its own citation, and SHALL NOT ask for the reason for the difference unless the query or
  the approved plan asks for it

#### Scenario: A failed blind review leaves the grounded review's items standing

- **WHEN** the blind review fails and the grounded review reports two violations
- **THEN** the draft SHALL be revised against those two violations, and the blind review's failure
  SHALL be logged as a warning

#### Scenario: The grounded review's item forces a revision the blind review would not

- **WHEN** the blind review approves a draft and the grounded review reports that a figure is
  not on the page cited for it
- **THEN** the draft SHALL be revised against that item
