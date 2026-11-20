# Design

## Context

A quality rule is one bundle of parts, one per research step, and each part is rendered into its
step's prompt under the rule's name (see **source-selection**). The preparation agent is not a
research step: its system prompt carries its own instructions and the data sources, and no quality
rule. See proposal.md for why a client rule must reach it.

## Goals / Non-Goals

**Goals:**

- A client rule can give the preparation agent an instruction, kept in the same bundle as the
  rule's other parts, so that one edit changes the rule for every step.

**Non-Goals:**

- Generic rules for the preparation agent. The generic policies are written for the research steps.
- A check in code that the plan or the report avoids a phrase. A replaced term often still names a
  data source, such as a publication title or a data series, so a phrase check either rewrites
  those names or needs exemptions that a string match cannot tell apart from prose.

## Decisions

- **The preparation agent is a value of the rule-step enum, and a part of `QualityRule`.** The
  alternative, a separate list of preparation instructions on `Prompts`, would split one rule
  across two places, which the bundle exists to prevent. The generic policies iterate over the
  research steps only, and a generic rule that sets the preparation part fails at import, so the
  new value adds no block to any research step's prompt.
- **Only the preparation agent receives the parts, not the query check or the plan approval
  check.** The agent writes the restated query, the plan and every message the user reads. The
  query check writes clarifying questions that the agent relays in its own words, and the approval
  check returns a verdict, so neither writes text the rule governs.
- **The block sits after the conversation-style instructions and before the data sources**, so it
  follows every instruction it may refine. Its introduction names the one instruction it never
  overrides: the plan's no-calculation rule, which matches the exception stated around the
  research steps' client rules.
- **The introduction says that the rules apply to the recorded query and plan as well as to the
  agent's messages.** Without it, the agent can follow a wording rule in the plan but copy the
  user's own words into a query restated from a short first message.

## Risks / Trade-offs

- [A client rule can conflict with the instruction to restate the query using only what the user
  said] → The rule's own text says when it takes priority, as a client rule that overrides a
  generic rule says so in its own text.
- [The rule is followed by an LLM, not enforced] → The evaluation needs to cover this behaviour,
  and the report steps' own parts of the same rule apply as well.
