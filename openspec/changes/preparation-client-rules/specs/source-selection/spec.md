# Spec Delta

## MODIFIED Requirements

### Requirement: A quality rule is one bundle of step instructions

A quality rule SHALL be one named bundle of up to six instructions: one for each research step —
the research agent, research review, the report writer, the blind review and the grounded review —
and one for the preparation agent, which restates the query and writes the plan before research
starts (see **clarification-and-plan-alignment**). Only a client rule SHALL set the
preparation-agent part: the generic rules SHALL give the preparation agent no part, and a generic
rule that sets one SHALL fail when the application starts.
The blind review and the grounded review are the two calls that judge each draft (see
**faithful-relay**, "The grounded review checks the draft against the sources"). A rule SHALL set
at most one of its two review parts, because a check is judged by the one review that can decide
it: the blind review for a check that the draft alone decides, the grounded review for a check that
needs the research findings. A generic rule that sets both SHALL fail when the application starts.
The application's generic rules and a channel's client rules (see **application-config-schema**)
SHALL have the same shape.

Each step's system prompt SHALL carry that step's part of every rule, each under its rule's name,
in the order the rules are defined. A rule with no part for a step SHALL add nothing to that
step's prompt, not even its name.

The generic rules SHALL be grouped into policies: source selection, faithful relay (see
**faithful-relay**), terminology (see **terminology**), language and style (see
**language-and-style**), removal (see **prohibited-content**), and report format (see
**report-composition**). Each policy SHALL be rendered as
a block of its own, with a heading and an opening sentence for each step, in that order, and the
client rules SHALL follow the last one. A policy with no part for a step SHALL add no block to that
step's prompt. The two reviews' blocks SHALL present their parts as checks. The statement of the
channel's kinds of source SHALL open the source-selection block, whose parts it governs.

A policy MAY carry **terms**: the definitions its rules use. The terms SHALL NOT be a rule. They
SHALL be rendered at the top of the policy's block, under their own name, in every step whose
prompt carries the block, and they alone SHALL NOT make a block appear. A policy MAY give one step
longer terms than another, as source selection gives the two research steps one more term.

A policy MAY carry rules that apply only on a channel that configures a glossary. They SHALL be
rendered only on such a channel.

**Three policies are judged by both reviews.** The source-selection, faithful-relay and
report-format rules set no grounded part. The grounded review SHALL judge the draft against their
report-writer parts, rendered in its prompt as its part of those three policies, and a rule of these
policies that sets a grounded part SHALL fail when the application starts. Every other policy's
rules reach the grounded review only through their grounded parts. The reasons both reviews check
the source-selection and faithful-relay policies are given in **faithful-relay**, "The grounded
review checks the draft against the sources"; the report-format rule needs the findings because the
place that each value comes from shows only there (see **report-composition**, "A table in the
report gives the values of one source").

The parts of one rule SHALL fit together: a step SHALL NOT be asked to check or to present what
the earlier steps were not asked to produce, and no step SHALL be asked for what it cannot do.
Three constraints follow from what the steps can do:

- **A part about one kind of source applies only where the channel has it.** A channel may
  configure datasets only, or documents only. Each step's generic block SHALL state which kinds of
  source the channel has, taken from its configured servers: a document server gives it
  publications, and a dataset server gives it datasets. When the channel lacks one kind, the
  statement SHALL say that the parts about that kind do not apply. A part that concerns datasets,
  or publications, SHALL apply only where the channel has that kind, and no part SHALL require a
  retrieval from a kind of source the channel does not have. The model is told the kinds rather
  than left to infer them from the data-sources text, whose descriptions an admin writes.

- **The research agent's part only ever asks for retrievals.** The research agent can only call
  tools; it writes no notes, summaries or comparisons. A part SHALL NOT ask it to record, note,
  summarise, compare or calculate anything. Where a rule needs a fact to be on record, the part
  asks the agent to make sure a tool result in the findings carries it.
- **Research review asks only for steps the research agent can take.** Research review's prompt
  SHALL say that every next step it writes is a retrieval — which source to search, list, query or
  read, and for what — and never a summary, a comparison or a note, which the report writer does
  from the findings, nor a calculation, which nobody does (see **research-execution**, "Research
  looks for a stated figure rather than planning to compute one").

#### Scenario: A rule's part reaches only its step

- **WHEN** a client rule defines a research-agent part and a report-writer part only
- **THEN** the research agent's and the report writer's system prompts SHALL each carry their
  part under the rule's name, and the research review, blind review, grounded review and
  preparation agent prompts SHALL carry neither the rule's name nor any of its text

#### Scenario: One edit changes the rule for every step

- **WHEN** the generic rule "Stated date and described period" is changed
- **THEN** the change SHALL be made in one definition, from which every step's prompt that carries
  the rule is rendered

#### Scenario: Research review asks for a retrieval, not a summary

- **WHEN** research review finds that a retrieved page refers to a methodology section for a
  value, and the findings show no read of that section
- **THEN** its next step SHALL ask to read that section, and SHALL NOT ask the research agent to
  compare or summarise values

#### Scenario: A channel with documents only

- **WHEN** a channel configures a document server and no dataset server
- **THEN** no step's part SHALL require a dataset query, and research review SHALL NOT report a
  missing dataset query or a missing dataset release as a gap

#### Scenario: Each step is told the channel's kinds of source

- **WHEN** a channel configures a dataset server and no document server
- **THEN** each step's generic block SHALL say that the channel has datasets and no publications,
  and that the parts about publications do not apply

#### Scenario: The policies render in order, each under its own heading

- **WHEN** any research step's system prompt is rendered
- **THEN** it SHALL carry, of the source-selection, faithful-relay, terminology, language-and-style,
  removal and report-format blocks, those that have a part for that step, in that order, then the
  client rules,
  each block under its own heading, and only the source-selection block SHALL open with the
  statement of the channel's kinds of source

#### Scenario: A rule that sets both review parts is rejected

- **WHEN** a quality rule sets both a blind-review part and a grounded-review part
- **THEN** validation SHALL reject it, naming the rule

#### Scenario: The terms make no block on their own

- **WHEN** a policy carries terms and none of its rules has a part for some step
- **THEN** that step's prompt SHALL carry neither the policy's heading nor its terms

#### Scenario: The grounded review receives the source-selection writer parts

- **WHEN** the grounded review's instructions are rendered
- **THEN** they SHALL carry a source-selection block with the source-selection terms and every
  source-selection rule's report-writer part, and no source-selection rule's blind part

#### Scenario: A policy with no part for a step adds no block

- **WHEN** a policy has no rule with a part for some step
- **THEN** that step's prompt SHALL carry neither the policy's heading nor its opening sentence


#### Scenario: A generic rule with a preparation-agent part is rejected

- **WHEN** a generic rule sets a preparation-agent part
- **THEN** the application SHALL fail when it starts, naming the rule

## ADDED Requirements

### Requirement: Client rules reach the preparation agent in a tagged block

The preparation agent's system prompt SHALL carry each client rule's preparation-agent part, under
the rule's name, in a `<client_rules>` block after the conversation-style instructions and before
the data sources. When no client rule sets a preparation-agent part, the prompt SHALL carry neither
the block nor the text that introduces it.

#### Scenario: A client rule with a preparation-agent part

- **WHEN** a channel configures a client rule "Preferred term" with a preparation-agent part and a
  report-writer part
- **THEN** the preparation agent's system prompt SHALL carry a `<client_rules>` block with the
  preparation-agent part under "Preferred term", and SHALL NOT carry the report-writer part

#### Scenario: No client rule sets a preparation-agent part

- **WHEN** a channel's client rules set research-step parts only
- **THEN** the preparation agent's system prompt SHALL carry no `<client_rules>` block and no text
  introducing one

### Requirement: The text around the preparation agent's client rules

The text before the preparation agent's `<client_rules>` block SHALL say that the rules come from
the channel's configuration, that they add to the instructions above and are followed where more
specific, that no rule in the block overrides the rule that the plan never asks for a calculation,
and that the rules apply to the query and plan the agent records as well as to its messages.

#### Scenario: A client rule asks the plan for a calculation

- **WHEN** a client rule's preparation-agent part asks the plan to compute a growth rate
- **THEN** the text around the `<client_rules>` block SHALL say that no rule in it overrides the
  rule that the plan never asks for a calculation

#### Scenario: A wording rule and a short first message

- **WHEN** a client rule asks the preparation agent to write one term in place of another, and the
  user's first message is a short request that uses the replaced term
- **THEN** the text around the block SHALL tell the agent to apply the rule to the query it
  records, not only to its plan and messages
