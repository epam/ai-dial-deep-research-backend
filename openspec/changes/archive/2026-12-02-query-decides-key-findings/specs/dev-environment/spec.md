## ADDED Requirements

### Requirement: A script renders every LLM prompt of the app as the model receives it

The repository SHALL provide `scripts/render_prompts.py`, which writes one Markdown file for each
production LLM call of the app: its system prompt, the fixed messages it sends, the tools bound to
it, the fixed tool responses it can receive, its structured-output schema and a size table, and an
`index.md` with the size totals of every call. Every text SHALL come from the app's own render
functions and constants, so a render shows what the model receives. A runtime value SHALL be a
`{{NAME}}` placeholder unless a file gives it. A render from a client's properties is client data,
so the script SHALL refuse an output folder inside the git checkout.

#### Scenario: Every call renders

- **WHEN** the script runs with no properties and no values
- **THEN** it SHALL write one file for each call and `index.md`, and no file SHALL keep a format
  field of a template unfilled

#### Scenario: A render inside the checkout is refused

- **WHEN** the output folder is inside the git checkout
- **THEN** the script SHALL stop with an error and write nothing
