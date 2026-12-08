# Tasks

## 1. Configuration model

- [x] 1.1 Add the `preparation_agent` value to `RuleStep`, the `RESEARCH_STEPS` tuple of the other
  five, and the optional `preparation_agent` field to `QualityRule` with its description; update
  the `client_rules` description. Verify with tests that a rule with only this part validates and
  a blank part is rejected.
- [x] 1.2 Regenerate `docs/generated-app-schema.json` with `make format` and verify `make lint`
  reports no drift.

## 2. Generic policies

- [x] 2.1 Make `GenericPolicy` check its rules against the research steps only, and reject a
  generic rule that sets a preparation-agent part. Verify with a test that such a rule raises, and
  that the tests looping over every step's generic block loop over the research steps.

## 3. Preparation agent prompt

- [x] 3.1 Render the client rules' preparation-agent parts into the preparation agent's system
  prompt, in a `<client_rules>` block after the conversation-style instructions and before the data
  sources, with the introduction that names the plan's no-calculation rule as the exception and
  says the rules apply to the recorded query and plan. Pass `prompts.client_rules` from
  `build_prep_agent`. Verify with tests that the block holds only preparation parts, sits in that
  place, and is absent when no rule sets a part.
- [x] 3.2 Add the preparation agent's client rules to `docs/architecture.md` and verify the link
  resolves.

## 4. Integration

- [x] 4.1 Run `make format`, `make lint` and the full test suite, and verify all pass.
- [ ] 4.2 Make sure the evaluation covers a client rule that replaces a term, in the restated
  query, the plan and the agent's messages.

## Workflow follow-up

- Add a `preparation_agent` part to each deployed client rule that must hold in the plan.
- Sync the delta specs and archive the change after review.
