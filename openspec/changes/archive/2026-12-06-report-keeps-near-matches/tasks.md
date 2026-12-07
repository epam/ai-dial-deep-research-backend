## 1. Source-selection terms

- [x] 1.1 "Requested fact": the values that show a change, the start value included, are requested facts
- [x] 1.2 "Value for another period": remove "It is not a value for the requested fact"
- [x] 1.3 "Supporting context": remove the earlier value, the value for another period and the account of the search from what is never supporting context
- [x] 1.4 Remove the term "Account of the search"

## 2. Source-selection rules

- [x] 2.1 Rule 5 "Other periods and earlier values only when asked": remove the writer part
- [x] 2.2 Rule 6 "Supporting context and omitted content": the writer does not list the sources or the searches, and the blind review counts such a list as a violation
- [x] 2.3 Rule 8 "Stated date and described period": the period of a finding in words about a period, with its reason, in the writer part and the blind review
- [x] 2.4 Rule 9 "Nearest matches when no exact match exists": the writer says plainly that the sources do not give the requested fact
- [x] 2.5 Rule 10 "When to say that evidence is missing": remove the ban on saying that one source lacks a fact that another source gives

## 3. Report composition

- [x] 3.1 Remove the account of how research searched from the writer's "Never include" list
- [x] 3.2 The shared instruction on how to write a violation asks to remove content only when a rule excludes it

## 4. Tests

- [x] 4.1 Tests in `tests/test_source_selection_prompts.py` pin the changed terms and rules in the writer, blind and grounded prompts
- [x] 4.2 `tests/test_output_guardrails.py` pins the changed instruction on how to write a violation
- [x] 4.3 `make lint` and `make test` pass
