## ADDED Requirements

### Requirement: The research query keeps exactly what the user asks for

The scope of a request is what to find and what to do with it, such as compare or explain. Where
to look and how to present the answer are not scope.

The preparation agent's prompt SHALL say that the query it records with `update_query` keeps
exactly what the user asks for, because research and the report work from the query:

- the query SHALL keep the whole scope of the request, and every breakdown that the user asks
  for, such as an answer for each of two groups;
- the query SHALL keep every question that the user asks as a question, in the user's words. The
  agent MAY replace a word such as "that" or "it" with what it refers to. It SHALL NOT merge a
  question into another question or request;
- the query SHALL keep every requirement of the user on where to look, such as a data source or a
  type of source;
- the query SHALL add nothing that the user did not ask for: no scope, no source, no formatting
  request, no caveat and no instruction of its own. The years of a period and a default period
  are not additions: the query writes them as "A span of years counted back from today ends with
  the current year" and "A period named by an event or an era is written with its years" say.

The user's formatting requests stay in the query as "update_query sets the working query and runs
an independent clarity check" says, and a request to calculate, round or convert a figure follows
"The plan never asks for a calculation" and "The plan never asks to convert or round a figure".
The restated query SHALL be made of full questions or full instructions, not a noun phrase, and
it MAY have several sentences.

When the user changes the scope or where to look, in any message, also after a plan is presented,
the agent SHALL call `update_query` with the changed query, and then record the plan again with
`update_plan`. The `update_query` tool's description SHALL say to call it again in that case.

When the query limits where to look, the plan SHALL name only the data sources that the query
allows, so that the plan does not contradict the query.

#### Scenario: The restated query is a full question

- **WHEN** the user asks "What was the unemployment rate of Canada in 2023?"
- **THEN** the restated query SHALL be a full question, such as "What was the unemployment rate of
  Canada in 2023?", and SHALL NOT be a noun phrase such as "Unemployment rate of Canada in 2023"

#### Scenario: A question for each of two groups stays a question for each group

- **WHEN** the user asks whether unemployment in Canada fell over 2016–2025 for both men and women
- **THEN** the query SHALL keep the question, in the user's words, with the answer for men and the
  answer for women, and SHALL NOT merge them into one answer for the whole population

#### Scenario: A question next to a request stays a question

- **WHEN** the user asks whether a claim is true and also asks for an overview of the evidence
- **THEN** the query SHALL keep the question as a question, next to the request for the overview,
  and SHALL NOT fold the question into the overview

#### Scenario: A stated detail stays in the query

- **WHEN** the user asks for the real exports of Italy in euros over 2010–2019
- **THEN** the restated query SHALL keep "real", "in euros" and the period

#### Scenario: The query lists no topics of its own

- **WHEN** the user asks for an overview of inflation in Spain over 2020–2024
- **THEN** the query SHALL NOT list topics that the user did not name, such as energy prices or
  wages

#### Scenario: A requirement on where to look stays in the query

- **WHEN** the user asks for the IMF forecasts of GDP growth for Germany from the World Economic
  Outlook only
- **THEN** the query SHALL keep that the forecasts come from the World Economic Outlook only

#### Scenario: A change of scope at the plan stage goes into the query

- **WHEN** a plan is presented and the user asks to add, remove or edit part of the scope, such as
  "also cover France"
- **THEN** the agent SHALL call `update_query` with the changed query before it records the new
  plan, and the presented block SHALL show the changed query

#### Scenario: A restriction of the sources at the plan stage goes into the query

- **WHEN** a plan is presented and the user asks to use only one data source
- **THEN** the agent SHALL call `update_query` with a query that keeps the restriction before it
  records the new plan, and the new plan SHALL name no other data source

### Requirement: The plan breaks down the query and suggests where research starts

The preparation agent's prompt SHALL say that the plan does two things:

- it breaks down the query into the steps that research takes;
- it suggests the data sources where research can start.

The prompt SHALL NOT tell the preparation agent what research does with a suggested data source,
because the agent cannot act on it.

#### Scenario: A suggested data source is where research starts

- **WHEN** the plan names a dataset for the unemployment rate of Canada
- **THEN** the plan SHALL NOT say that research looks only in that dataset

## RENAMED Requirements

- FROM: `### Requirement: The plan covers each part of the query and keeps what the user asked for`
- TO: `### Requirement: The plan covers each part of the query`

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
not a qualifier. The plan MAY add a step for related context that helps to answer the query, and
SHALL add at most one such step.

#### Scenario: A plan step keeps the requested item as the query states it

- **WHEN** the query asks for the unemployment rate of Spain
- **THEN** no plan step SHALL ask for "the youth unemployment rate", "the seasonally adjusted
  unemployment rate" or "the unemployment rate in years with complete data"

#### Scenario: At most one step of related context

- **WHEN** the plan adds a step for the main drivers of the unemployment rate as context
- **THEN** the plan SHALL add no second step of context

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
