# Spec Delta

## MODIFIED Requirements

### Requirement: The plan asks for the latest actual value of an indicator

When the query asks for the newest value of an indicator, in any words, the plan item SHALL ask
for its latest actual value, not the last observation of the series, because a dataset series can
run past today with forecasts. The word "actual" in that plan item is not an added qualifier. The
plan SHALL name no year for that value: which period is the latest actual one depends on the
series. A query for a forecast, or for a stated period, SHALL be planned as asked.

#### Scenario: The most recent value is planned as the latest actual value

- **WHEN** the user asks for the most recent real GDP growth rate of Canada from the World Economic
  Outlook dataset, whose series run several years past today with forecasts
- **THEN** the plan SHALL ask for Canada's latest actual real GDP growth rate, and SHALL NOT ask
  only for the latest observation of the series

#### Scenario: Other words for the newest value are planned as the latest actual value

- **WHEN** the user asks for the last published real GDP growth rate of Canada
- **THEN** the plan SHALL ask for Canada's latest actual real GDP growth rate, and SHALL NOT ask
  only for the last published real GDP growth rate

#### Scenario: The plan names no year for the latest actual value

- **WHEN** the user asks for the current inflation rate of Canada
- **THEN** the plan SHALL ask for the latest actual value without fixing it to one calendar year

#### Scenario: A forecast query is planned as a forecast

- **WHEN** the user asks for the furthest-ahead forecast of Canada's real GDP growth
- **THEN** the plan SHALL ask for that forecast, and SHALL NOT ask for the latest actual value

#### Scenario: The newest forecast is planned as a forecast

- **WHEN** the user asks for the newest forecast of Canada's real GDP growth
- **THEN** the plan SHALL ask for that forecast, and SHALL NOT ask for the latest actual value

#### Scenario: A stated period is planned as asked

- **WHEN** in March 2031 the user asks for Canada's real GDP growth rate last year
- **THEN** the plan SHALL ask for the value for 2030
