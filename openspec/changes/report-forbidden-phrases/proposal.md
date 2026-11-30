# Proposal

## Why

A channel can ask the report writer and the blind review, through a client rule, not to use a
phrase. Both are models, so the phrase can still reach a delivered report. The app has no check
of its own for a phrase, as it has for emojis and hyperlinks.

## What Changes

- **A channel lists its forbidden phrases** in a new optional property, `forbidden_phrases`. Each
  entry gives the phrase and, optionally, the names that may keep it, such as the name of a data
  series.
- **The app checks every reviewed draft for each phrase itself**, in Python, with the other rules
  it checks. A phrase is found in any case and with spaces, line breaks or hyphens between its
  words. An allowed name keeps the phrase, and so does a quotation in double quotation marks.
- **A found phrase is a violation the revision acts on.** It names the phrase, counts its uses and
  quotes the lines it stands in.
- **The report writer is told the list** with the other app-checked rules.

What to write in place of a phrase stays in the channel's client rule. The app replaces nothing.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `report-composition`: the app reports every forbidden phrase in a draft.
- `application-config-schema`: a channel may list its forbidden phrases.

## Impact

- `src/dial_deep_research/app_properties.py`: the `ForbiddenPhrase` model and the
  `forbidden_phrases` property.
- `src/dial_deep_research/app/research/report_rules.py`: the rule, its writer instruction and its
  violation.
- `src/dial_deep_research/app/research/nodes.py`, `graph.py`, `runner.py`: the list reaches the
  report node and the report-review node.
- `docs/generated-app-schema.json`: regenerated.
- Deployment configuration: a channel adds `forbidden_phrases` to use the check. The property is
  optional, so no configuration change is required.
