## Context

See proposal.md, "Why". The writer and both report reviews receive the query and the approved plan,
and the section descriptions place what only the plan asks for. Each call had to work out on its
own which part of the plan the query does not ask for, while also writing or judging a long report.

## Goals / Non-Goals

**Goals:**

- Decide once per turn which scope only the approved plan asks for, and give that decision to every
  call that places content.
- Keep every call's cached prefix, and keep the report working when the decision fails.

**Non-Goals:**

- Deciding where each finding goes. The section descriptions keep that decision.
- Changing what research searches for: the query and the approved plan both still define it.

## Decisions

**One small call over the query and the plan, not over the findings.** The call sees only the two
texts that define the scope, so its answer depends on what the user asked and approved, not on what
research happened to find. Alternatives:

- *A placement call over the findings*, which lists what each section holds. It decides from the
  findings, so it can move requested data that research found under the plan's wording out of the
  answer, and its answer is long enough to carry conditions of its own.
- *A full placement given to the writer.* It needs the findings too, and has the same risk.
- *Narrower tasks, such as listing only new topics and new indicators.* A name-based test lists an
  indicator that the query asks for in other words, which is the worse error.
- *A marker in the plan,* such as "and additionally look for …", written by preparation. It could
  bias preparation towards adding scope. It stays an option if the call proves not good enough.

**Bias towards "None".** A missed item can leave context in Key Findings; a requested item named as
added scope moves part of the answer out of Key Findings. The instruction lists what adds no scope,
lists only the added part of a step, and leaves out an item when it is not sure.

**Reasoning effort `high`.** The call is short, so the effort costs little time, and telling a
reworded requested item from added scope needs the call to weigh each step against the query.

**The note after each call's request, naming no section.** Appending keeps the prefix that each
call has without the note, so the cache serves it (see **prompt-caching**); in the grounded review
the note is one more trailing system message, which does not move the cache point. The note points
to the section descriptions, because a deployment can configure sections of its own (constitution
principle 7, "Generic core").

**The table rule names Key Findings.** "Tables of one source" says that a table in Key Findings holds
only values for what the query asks for. This is the second rule that names a default section, after
the source-selection rules that name the Overview: the generic rules assume the default Key Findings
and Additional context sections, and the spec records both as exceptions to the rule that a
section's description holds its rules. The app does not check that a configured structure has these
sections.

**Every call that places content gets the note.** The writer of every draft, the blind review and
the grounded review all judge or decide placement; a review without the note could ask to move
added scope back into Key Findings.

**Failure is contained.** The call never raises. An error or a 30-second timeout gives no added
scope, one WARNING and a debug stage with the error, and the report is written as without the call
(constitution principle 9, "Failures stay contained").

**The answer is state, not recomputed.** It is written with the first draft and kept in the research
record, so revisions and a resumed run use the same answer, and a replay or a debug session can
read it.

## Risks / Trade-offs

- **A wrong answer moves requested content.** When the call names a requested item, the writer can
  move it to Additional context, and the reviews, which get the same answer, do not catch it. The
  instruction's bias is the mitigation; the eval needs to cover this error.
- **A plan step that mixes requested and added scope.** The call must list only the added part; a
  quote of the whole step names a requested item.
- **One more call before the first draft.** It adds a few seconds and a few hundred tokens to a
  turn.
