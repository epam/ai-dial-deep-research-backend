"""The report-format rules: tables and the order of values, and how the report avoids saying the
same thing twice. Each rule says what the writer does and what the blind review checks.

"Tables of one source" applies to every section of the report. It is the one place that says when
values go in a table, what a table holds and how it is cited, so the other rules point here for
tables. The blind review judges what the draft itself shows, and sees each value's citation, so it
can count the values of one page or one data query. The grounded review judges the draft against
the writer parts, because the place that each value comes from shows only in the findings.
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
- Give each table a short title that says what the table shows. Example: the indicator, the
  geography and the period. End the title with the citation of the page, or of each data query,
  that gives the values of the table. Put the title in the line right above the table.
- Keep the title to what the table shows. When the reader needs more, such as how the table bears
  on the answer, write it in a sentence before the title.
- Do not name the publication or the dataset in the title. Give the stated date in the title only
  when the answer needs it, for example when the query asks how a value was revised.
- The cells carry no citation.
- A table has no row, column or cell for a value that another rule omits.
- Give the values for one requested fact in the order of their stated dates, the latest first. Give
  the near matches from the nearest. This order applies to sentences and to tables.
- Exception: a table that combines two or more places. Only the query or the approved plan can ask
  for such a table. Cite each source in the header of the column or the row that holds its values.
  Cite a cell only when its column and its row hold values of different sources. The title of such
  a table carries no citation.""",
        report_review_blind="""\
These are violations:
- three or more indicator values in one section, outside a table, that cite the same page or the
  same data query;
- a value in a Key Findings table for something that the query does not ask for;
- a table with one or two indicator values;
- a table title that does not say what the table shows;
- a table title that names the publication or the dataset;
- a table title that does not cite the page or the data queries of the table's values;
- a table title that cites two or more pages;
- a table cell with a citation.

A table that combines values of two or more pages or datasets has its citations in the headers of
its columns or rows. For such a table, a title without a citation is not a violation, and neither is
a cell whose column and row hold values of different pages or datasets and that cites them.""",
    ),
    QualityRule(
        name="Each statement said once",
        report_writer="""\
In the whole report, avoid saying the same thing twice. A table that gives the values behind a
sentence is not a repeat.""",
        report_review_blind="""\
A statement that the report already makes, said again in words, is a violation. A table that gives
the values behind a sentence is not a repeat.""",
    ),
)
