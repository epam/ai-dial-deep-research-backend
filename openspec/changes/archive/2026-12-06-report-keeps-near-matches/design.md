## Context

The writer, the blind review and the grounded review all read the writer parts of the
source-selection rules and the shared terms. The writer applies each review item as written. So a
term or a rule that contradicts rule 9 "Nearest matches when no exact match exists" reaches the
report twice: once when the writer reads it, and again when a review asks to remove content under
it. See proposal.md for the texts that contradicted rule 9.

## Goals / Non-Goals

**Goals:**
- One reading of each case: a near match or a value for another period that a rule requires or
  allows is never also content that a term or another rule excludes.
- A review asks to correct a required item, never to remove it.

**Non-Goals:**
- How the writer phrases a near match so that the reader cannot take it for the answer. Rule 9
  already asks the writer to say how each near match differs, and this change does not alter it.
- Which near matches research finds.

## Decisions

- **Remove the conflicting texts instead of adding exceptions to them.** The writer part of rule 5
  already had an exception for rule 9, but a review that reads the ban can still apply it to a near
  match. One instruction with an exception is two instructions for a model. Without the writer
  part, the term "Supersede" keeps superseded values out, rule 9 decides near matches, and the
  one-clause test of supporting context decides any other value for another period.
- **Replace the term "Account of the search" with one instruction.** The term needed three
  exemptions: the statements that rules 9 and 10 require, and the Overview statement that names
  the question and the kinds of source that research covered. A review could still read a required
  "the dataset gives X, not Y" as an account of the search. Naming the kinds of source that
  research covered, as a section description can ask, is not a list of the sources or the
  searches, and the blind review's check "No list of sources" says that such prose is correct.
  "Do not list the sources or the searches that research used. Tell the reader what the sources
  say." states the goal in one place, in rule 6, and needs no exemption. The writer's "Never
  include" item and the rule 10 ban on saying that one source lacks a fact repeated or contradicted
  it, so they go.
- **Say plainly that a fact is missing.** "The sources give no exact match" uses a term of the
  rules that the reader does not know. "The sources do not give it" says the same in the reader's
  words.
- **The period applies to a finding in words.** The term "Value" already covers a finding in words,
  but "Give the described period of each value" reads as a rule about figures. The added sentence
  and its reason name the case. The reason states the risk, so that the writer can apply it to
  cases that the sentence does not list.
- **A start value is a requested fact.** A query about a change cannot be answered without the
  value that the change starts from, so the term "Requested fact" names it, and research searches
  for it.

## Risks / Trade-offs

- [Without the writer part of rule 5, the writer can give an earlier value that nobody asked for]
  → The term "Supersede" still keeps superseded values out, and the one-clause test keeps out what
  does not bear on the answer.
- [Without the ban on saying that one source lacks a fact, the report can say "publication A does
  not give it, publication B does"] → Rule 6 forbids listing the sources or the searches, and rule
  10 decides which statements about missing evidence the report makes.
- [A longer period instruction on every turn] → Two short sentences on one rule; every report
  turn reads them.

## Migration Plan

Prompt text only. A rollback reverts the commit. No setting or stored state changes.
