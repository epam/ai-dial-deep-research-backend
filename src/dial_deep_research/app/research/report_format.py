"""The report-format rules on tables and the order of values: what the writer does, and what each
review checks.

The rules apply to every section of the report. The blind review judges what the draft itself
shows: a table's title and citations, a table of one or two figures, and a figure repeated next to
its table. The grounded review judges what needs the findings: the place that each figure comes
from, and the order of the values by stated date.
"""

from __future__ import annotations

from dial_deep_research.app_properties import QualityRule

_EVERY_CURRENT_VALUE = "Every current value, with its own source"

REPORT_FORMAT_RULES: tuple[QualityRule, ...] = (
    QualityRule(
        name="Tables of one source",
        report_writer=f"""\
- One place is one page of a publication, or one dataset. An indicator value is the value of an
  indicator for a geography, a period or a scenario. In each section, give three or more indicator
  values from one place in a table. Give one or two indicator values from one place outside a table.
  Give a finding in words outside a table.
- A table holds the figures of one place only:
  - A table of a publication holds the figures of one page, because two pages can give figures of
    different dates or conditions.
  - A table of a dataset holds the figures of that dataset. It can hold the figures of several data
    queries of that dataset, because they share one source and one stated date.
- Figures that a source quotes from another organisation belong to another place. Do not give them
  in a table with the figures of the source itself.
- Do not repeat a figure of a table outside the table in the same section. A sentence next to the
  table can say what the table gives, such as the indicator and the period, without its figures.
- A table has no row, column or cell for a value that another rule omits.
- Give the values for one requested fact in the order of their stated dates, the latest first. Give
  the near matches from the nearest. This order applies to sentences and to tables.
- Exception: a table that combines two or more sources. Only the query or the approved plan can ask
  for such a table. The rule "{_EVERY_CURRENT_VALUE}" says how to present it.""",
        report_review_grounded="""\
One place is one page of a publication, or one dataset. Figures that a source quotes from another
organisation belong to another place. Check the figures of the draft against the findings:
- A table with figures from two or more places is a violation. Exception: the query or the approved
  plan asks for a table that combines sources.
- A row, column or cell for a value that another rule omits is a violation.
- Values for one requested fact that are not in the order of their stated dates, the latest first,
  are a violation. This applies to sentences and to tables.
Do not ask for a table where the draft gives values in sentences.""",
    ),
    QualityRule(
        name="Table titles and citations",
        report_writer="""\
- The title of a table names its source by the dataset name or the publication title. The title
  gives the stated date of the source.
- The title cites the page, or each data query, that gives the figures of the table. The cells
  carry no citation.""",
        report_review_blind="""\
Check each table of the draft that holds figures of one source:
- A title that does not name its source, or that gives no stated date, is a violation.
- A title that does not cite the page or the data queries of the table's figures is a violation.
- A title that cites two or more pages is a violation. Ask for one table or sentence for each page.
- A cell with a citation is a violation.
- A table with one or two figures is a violation. Ask to give the figures in a sentence.
- A sentence of the same section that repeats a figure of the table is a violation.""",
    ),
)
