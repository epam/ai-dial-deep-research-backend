# Proposal

## Why

A channel's client rules reach the five research steps, but not the preparation agent, which writes
the restated query, the research plan and every message the user reads before research starts. A
client rule such as "write term B wherever you would write term A" therefore holds in the report
and is broken in the plan the user approves. The plan also carries the term into research, because
the research steps read the plan. A channel has no way to give the preparation agent an
instruction of its own.

## What Changes

- **A client rule gets a sixth part, `preparation_agent`.** It is the rule's instruction to the
  preparation agent, and is optional like the other five parts.
- **The preparation agent's system prompt carries the client rules' preparation-agent parts** in a
  `<client_rules>` block, each under its rule's name, after the conversation-style instructions and
  before the data sources. When no client rule sets the part, the prompt carries neither the block
  nor the text that introduces it.
- **The text around that block** says that the rules come from the deployment's configuration,
  that they add to the instructions above them and are followed where they are more specific, and
  that no rule in the block overrides the rule that the plan never asks for a calculation.
- **The generic rules give the preparation agent no part.** The generic policies stay with the
  five research steps. The query clarity check and the plan approval check receive no client rule.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `source-selection`: a quality rule has a part for the preparation agent; client rules reach the
  preparation agent in a tagged block; the generic policies give the preparation agent no part.
- `application-config-schema`: a client rule accepts the optional `preparation_agent` field.
- `clarification-and-plan-alignment`: the preparation agent's system prompt carries the client
  rules' preparation-agent parts.

## Impact

- `src/dial_deep_research/app_properties.py`: `RuleStep` and `QualityRule` get the new part, and the
  `client_rules` field description names it.
- `src/dial_deep_research/app/preparation/prompts.py` and `agent.py`: the preparation agent's
  system prompt renders the client rules.
- `src/dial_deep_research/app/research/prompts.py`: the generic policies are checked against the
  research steps only.
- `docs/generated-app-schema.json`: regenerated.
- Tests that iterate over every rule step.
- Deployment configuration: a channel adds a `preparation_agent` part to the client rules that must
  hold in the plan. No configuration change is required, because the field is optional.
