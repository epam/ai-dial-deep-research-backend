## Context

The writer already reads "do not name the source in the text" (Source selection, "Every current
value, with its own source") and "do not write the stated date in a sentence, unless the answer
needs it" (Source selection, "Stated date and described period"). Reports still name sources and
give dates, for three reasons:

- the naming exception sits in two rules ("Every current value, with its own source" and "Datasets
  by name, cited once"), and each gives a different case;
- several examples show the unwanted form, such as "The World Economic Outlook dataset reports
  inflation …" and "the publication forecasts";
- the rule "Tables of one source" asks every table title to name its source and give its stated
  date, so the writer sees a named, dated source in every table.

Three more problems have other causes:

- The Key Findings description asked for an opening of one to three sentences and then `###`
  sub-headings for the details of each topic. A multi-topic answer then gave the answer twice, once
  in the opening and once in the sub-sections, or answered its first topic only in the opening.
- No rule said that the report avoids saying the same thing twice. "Tables of one source" only
  forbade repeating a table value next to the table, with an exception for the opening.
- The term "Requested fact" made the start value of a change a requested fact, but the research
  agent queries the period that the plan names. Without the start period in the query, and without a
  review gap for it, research found only the end value.

A client rule can also ask for names, dates or an order in Key Findings. Client rules live in the
client's application properties and are outside this change.

## Goals / Non-Goals

**Goals:**
- One rule owns when the report names a source, and it leaves room for cases that nobody foresaw:
  it says that the citation is usually enough, gives examples of when the reader needs a name, and
  says how to name a source.
- No example in the prompts shows a source name or a stated date where the reader does not need it.

**Non-Goals:**
- How the citation pill shows a source. The pill and its card are unchanged.
- The order of the sections.
- Client rules. A client whose rules ask for source names, stated dates or an order in Key Findings
  changes them in its own application properties.

## Decisions

- **A new Language and style rule for names, not a longer source-selection rule.** Naming is a
  matter of wording, like the other Language and style rules, and the writer and the blind review
  already receive that policy. The grounded review does not need it: it judges what the findings
  support, and a name is not a claim. Alternative: keep the exception in "Every current value, with
  its own source". It would stay a ban with its exception in another rule's examples, which the
  backend `CLAUDE.md` ("Writing prompts") warns against.
- **Guidance and examples, not a closed list of cases.** "Avoid naming the source when the
  citation is enough" with examples of when the reader needs a name keeps room for judgment
  (constitution, principle 5). A closed list would forbid a name that an unforeseen case needs.
- **The blind review does not report an unnecessary name.** A check that reports a name as
  unnecessary could make the writer remove a name that the reader needs, for example in an
  attributed view such as "the publication expects". The blind review reports only a name by id
  and differing values that the reader cannot tell apart.
- **A table title says what the table shows.** A title that names the source and its date repeats
  what the citation at the end of the title shows. The title says what the reader reads in the
  table, such as the indicator, the geography and the period.
- **A combined table cites its headers.** A sentence before the table that lists which source gives
  which values makes the reader match the sentence with the columns. A citation in the header of
  the column or the row puts the source where its values are. A cell is cited only when its column
  and its row hold values of different sources.
- **A near-match statement names the nearest parts only.** A list of every country that a dataset
  gives does not help the reader. The nearest parts, such as the member countries of a requested
  region, show what the dataset can give for the query.
- **Each Key Findings topic leads with its own answer.** A sub-section per topic, the first one
  too, each starting with its answer, gives the reader the answer where its details are. An answer
  across topics before the sub-sections is allowed only when it says what no single sub-section
  says, so it does not repeat them. A required opening would repeat the sub-sections.
- **One broad rule against repetition.** "Each statement said once" states the goal for the whole
  report, not a list of the forms a repeat takes (constitution, principle 4 "Broad rules first"). A
  table that gives the values behind a sentence is the one exception, because a reader needs the
  values and the statement that they support.
- **The start value at three places, each owned by its rule.** The term "Requested fact" says that
  a change needs at least two values. "Searching the datasets" makes the research agent query the
  period at the start, because the agent queries the period it is given. The research review keeps
  the gap open until the series itself is queried for that period, so that the start value and the
  later values come from one series. "Other periods and earlier values only when asked" says that
  the start value is asked for, so its limit does not forbid it.
- **The date test stays out of the report.** The date test decides how the writer names a value.
  Writing the test ("the period ends after the last update") gives the reader a stated date that the
  citation already shows.
- **The sentence for an empty section speaks to the reader.** "The findings hold no such context"
  speaks about the research. The structure instruction asks for a sentence that tells the reader
  that the section has nothing to say for this answer, with an example. The Additional context
  description loses its own sentence on this case, because the structure instruction owns it for
  every section.

## Risks / Trade-offs

- [The writer can drop a name that the reader needs] → The rule names the main case, two values for
  the same requested fact that differ, and the blind review reports it when the reader cannot tell
  which source gives which value.
- [A table title without the stated date can hide that two tables have different dates] → Each
  title ends with its citation, whose pill shows the date, and the rule asks for the date when the
  answer needs it, such as a revision.
- [A client rule that asks for names or dates keeps them] → The client's rules change in its own
  application properties.

- [Research makes more data queries for a change or a trend] → One more period in the same query, or
  one more query of a series that research already found. The rule "Other periods and earlier
  values only when asked" still keeps other periods out.
- [The writer drops a restatement that the reader needs] → The rule names a table behind a sentence
  as not a repeat, and the blind review reports only a statement said again in words.
- [A multi-topic answer loses its answer across topics] → The description allows it before the
  sub-sections when it helps the reader.

## Migration Plan

Prompt text only. Deploy with the application; roll back by reverting the commit.
