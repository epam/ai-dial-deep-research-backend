## MODIFIED Requirements

### Requirement: The plan covers each part of the query

The preparation agent's prompt SHALL tell it to find each separate part of the query and to make
sure that the plan covers each one. A part is what makes two requested values different, such as a
country, a period or a forecaster. One plan step MAY cover several parts, for example the same
indicator for several countries. When the user asks to compare two values, the plan SHALL NOT
assume that they come from one source, unless the user says so.

The plan SHALL say what research looks for, and never how the report looks. It SHALL carry no
step and no phrase about the form of the report: no table, chart or list, and no sections, order
or length. The one exception is a form that the user asked for, in the query or in a later
message. Then exactly one plan step SHALL ask for that form, as the user described it, and the
plan SHALL add no other form. That step is written as a plan step, such as "Present the forecasts
in a table", and never as a copy of the user's message. A rounding or a conversion is not a form:
when the requested form carries one, such as "a table with one decimal", the step asks for the
form without it.

Each plan step SHALL keep each requested item as the query states it: it SHALL NOT narrow the
item, and it SHALL NOT add a qualifier or a condition to it. A data source that the step names is
not a qualifier. When the description of a data source uses a qualifier, such as "baseline", a
plan step SHALL NOT add it to a requested item. When related context helps to answer a topic of the
query, the plan MAY ask for it, and SHALL ask for at most one item of related context for each
topic.

A step that narrows or qualifies a requested item makes research look for less than the query
asks for, so Key Findings can miss the requested answer. Each item of related context adds content
to Additional context and costs research time, so the plan keeps it to one item for each topic.

#### Scenario: A plan step keeps the requested item as the query states it

- **WHEN** the query asks for the unemployment rate of Spain
- **THEN** no plan step SHALL ask for "the youth unemployment rate", "the seasonally adjusted
  unemployment rate" or "the unemployment rate in years with complete data"

#### Scenario: At most one item of related context for each topic

- **WHEN** the query asks about one topic, the unemployment rate of Spain, and the plan adds the
  main drivers of the unemployment rate as context
- **THEN** the plan SHALL add no second item of context for that topic

#### Scenario: A qualifier from a data source description is not added

- **WHEN** the query asks for the IMF forecast of euro-area GDP growth for 2026, and the description
  of a dataset calls its forecasts "baseline"
- **THEN** no plan step SHALL ask for "the baseline forecast" of euro-area GDP growth

#### Scenario: Two forecasts to compare are two parts

- **WHEN** the user asks to compare the IMF forecast of euro-area GDP growth for 2026 with the
  consensus forecast
- **THEN** the plan SHALL cover both forecasts, and SHALL NOT add that they come from the same
  publication

#### Scenario: No form of the report unless the user asks for one

- **WHEN** the user asks for the IMF forecasts of GDP growth for Germany and France and asks for no
  form of the report
- **THEN** no plan step SHALL ask for a table, a chart, a list, sections, an order or a length

#### Scenario: A requested form becomes one plan step

- **WHEN** the user asks for the same forecasts and adds, in a later message, that they want them
  in a table
- **THEN** exactly one plan step SHALL ask to present the forecasts in a table, and no plan step
  SHALL ask for any other form

#### Scenario: A requested form that carries a rounding

- **WHEN** the user asks for the same forecasts "in a table with one decimal"
- **THEN** exactly one plan step SHALL ask to present the forecasts in a table, and no plan step
  SHALL ask for one decimal
