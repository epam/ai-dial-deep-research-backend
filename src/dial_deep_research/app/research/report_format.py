"""The report-format rule on tables and the order of values: what the writer does, and what the
blind review checks.

The rule applies to every section of the report. It is the one place that says when values go in a
table, what a table holds and how it is cited, so the other rules point here for tables. The blind
review judges what the draft itself shows, and sees each value's citation, so it can count the
values of one page or one data query. The grounded review judges the draft against the writer part,
because the place that each value comes from shows only in the findings.
"""

from __future__ import annotations

from dial_deep_research.app_properties import QualityRule

REPORT_FORMAT_RULES: tuple[QualityRule, ...] = (
    QualityRule(
        name="Tables of one source",
        report_writer="""\
- One place is one page of a publication, or one dataset. An indicator value is the value of an
  indicator for a geography, a period or a scenario.
- When a section gives three or more indicator values of one place, give them in a table of that
  place. Give one or two indicator values of one place in a sentence. Give a finding in words in a
  sentence.
- A table holds the values of one place only, because two pages can give values of different dates
  or conditions. A table of a dataset can hold the values of several data queries of that dataset.
- Each value stands in the section that its fact belongs to, also in a table. A table in Key
  Findings holds only values for what the query asks for. When the values of one place belong to
  two sections, give each section its own table or sentence.
- Values that a source quotes from another organisation belong to another place.
- The title of a table names its source by the dataset name or the publication title. The title
  gives the stated date of the source. The title cites the page, or each data query, that gives the
  values of the table. The cells carry no citation.
- Do not repeat a value of a table outside the table in the same section. Exception: the opening
  sentences that give the answer to the query. A sentence next to the table can say what the table
  gives, such as the indicator and the period, without its values.
- A table has no row, column or cell for a value that another rule omits.
- Give the values for one requested fact in the order of their stated dates, the latest first. Give
  the near matches from the nearest. This order applies to sentences and to tables.
- Exception: a table that combines two or more places. Only the query or the approved plan can ask
  for such a table. Then a sentence right before or right after the table says which source gives
  which values, and cites each source. The cells carry no citation.""",
        report_review_blind="""\
These are violations:
- three or more indicator values in one section, outside a table, that cite the same page or the
  same data query;
- a value in a Key Findings table for something that the query does not ask for;
- a table with one or two indicator values;
- a table title that does not name its source, or that gives no stated date;
- a table title that does not cite the page or the data queries of the table's values;
- a table title that cites two or more pages;
- a table cell with a citation;
- a sentence that repeats a value of a table in the same section. Exception: the opening sentences
  that give the answer to the query.""",
    ),
)
