# Design

## Context

See proposal.md, "Why". Three facts shape the approach:

- The report loop delivers its last permitted version without a review, and it delivers the
  previous draft after a failed revision. A check that lives in the review reaches neither.
- A revision re-sends the whole research transcript to the writer, and two reviews follow it. A
  phrase found in review therefore costs a whole report call, and the rewrite can change text the
  reviews already passed.
- A channel's sources can use a forbidden phrase themselves: in dataset and series names, in
  publication titles, and in the publications' own text. Substitution in code would break the names,
  and a fixed list of names goes stale as the sources change (constitution principle 6, "Sources
  change").

## Goals / Non-Goals

**Goals:**

- No forbidden phrase in the delivered report, the recorded query or the recorded plan, outside a
  source name or a real quotation.
- A source name keeps the exact wording and case the source gives it.
- The rest of the text comes back byte for byte.

**Non-Goals:**

- The preparation agent's streamed messages. The text reaches the client while the model writes
  it. A check would have to hold the stream back to each sentence end, and then fix the stored
  message as well.
- Research. The research agent must still search the sources under the phrase they use.

## Decisions

### The guard runs once, on the delivered draft

The guard runs in the delivery step, before the citation step, on whichever draft the loop settled
on. The drafts in the research record stay as the writer wrote them, and the reviews judge the
writer's text.

Alternatives: a code check in the review, whose violation drives a revision (it misses the
unreviewed last version and costs a whole revision per finding); and a guard on every draft in the
report node, so that the reviews judge the guarded text (one guard call per draft, and the stored
drafts are no longer the writer's).

### Code decides where to look, the model decides how to reword

Code finds every use, so a use is never missed, and sends only the parts that hold one. Rewording a
sentence and telling a name from a running-text use need judgement, which the model gives. It sees
one sentence and its context, so a small model with no reasoning is enough.

### The model's claims are checked against the sources

The model lists the source names and the quotations it keeps a phrase in. Code accepts a source
name only when the sources write it word for word, in the same case, and a quotation only when it
also stands in quotation marks in the part. A claim that cannot be checked is not accepted. The
model therefore cannot keep a made-up quotation, or a sentence the writer copied from a
publication without quotation marks, which the guard does not accept.

### What the model is shown about the sources

Each part goes with the names the sources give that the part uses in any case, and the excerpts of
the sources that use the phrase. A name the sources give is a whole quoted value of a tool result,
such as a series' `"name"`, or a list item's label in the data-sources string, of at most 12 words.
Longer values are sentences, and listing them as names would invite the model to keep running text.

When the model keeps a source name that the part writes in another case, code writes it as the
sources do. A model asked to "keep" a lowercase series name tends to keep the part unchanged, and
asked again, to replace the phrase in the name. Code can make the fix exactly, because the name was
already checked against the sources.

### The phrases live in the client rule

`forbidden_phrases` and `allowed_names` are fields of the `QualityRule` whose `report_writer` or
`preparation_agent` part says what to write instead. The guard's model reads that part. A
separate channel-level list would be a second place to keep in step with the rule.

## Risks / Trade-offs

- [A source name that no tool result writes as a whole value, such as a name inside running text]
  → The model still sees the excerpts. When it keeps the name, code accepts it as long as the
  sources write it word for word.
- [The guard's model is not deployed on an environment] → Every guard call fails, the text is
  delivered as written, and each failure logs a WARNING with the exception kind.
- [A delivered rewording no review has seen] → The rewording changes one sentence, under the
  checks on numbers, markers and table bars. The reviews still judge everything else.
- [The plan's guard call adds a few seconds to `update_plan`] → It runs only when a step uses a
  phrase. A part settled once in a turn is not asked about again.

## Migration Plan

Deploy `gpt-5.6-luna` on each environment before a channel sets `forbidden_phrases`. A channel
without the field runs as before. To roll back, remove the field from the rule.
