"""The language-and-style rules: a neutral register, no exclamation marks or slang, names, and
when the text names a source.

Only the report steps take part, because the rules govern the report's wording and nothing that
research retrieves. Emojis are checked by the app itself (`ReportEmojiRule`), so no part here asks a
review to judge them. "Codelist values by name" is judged by the grounded review, because only the
findings hold the name behind a code; its grounded part also flags a dataset id outside a citation
marker, which no app check catches yet. A channel's language, spelling and abbreviations are its
client rules.

The rules name no client, dataset, publication or tool.
"""

from __future__ import annotations

from dial_deep_research.app_properties import QualityRule

# The policy's terms, which open its block in every step that has a part of it. They are terms
# rather than a rule so that the grounded review receives them too: a rule with a blind part may
# not also set a grounded part.
LANGUAGE_AND_STYLE_TERMS = """\
- **Verbatim name**: a publication title, a dataset or series name, the name of an organisation,
  or a quotation from a source. The report writes it as its source does, so no rule
  of this policy applies inside it.

One exception: emojis. The application rejects an emoji everywhere, also inside a quotation."""

LANGUAGE_AND_STYLE_RULES: tuple[QualityRule, ...] = (
    QualityRule(
        name="Neutral register",
        report_writer="""\
Describe what the sources say in precise, neutral terms. Do not use informal wording. Do not use
wording that sells, persuades or dramatises, such as "remarkable", "game-changing" or "a must". Do
not speculate. A forecast that you name as a forecast, and a source's own hedging, such as "the
publication expects", are correct wording, not speculation.""",
        report_review_blind="""\
Informal, persuasive, promotional, dramatising or speculative wording is a violation. Name the
passage. These are correct wording, not speculation:
- a forecast that the draft names as a forecast;
- a source's own hedging, such as "the publication expects".""",
    ),
    QualityRule(
        name="No exclamation marks, emojis or slang",
        report_writer="""\
Do not write exclamation marks. Do not use slang. A verbatim name keeps its own punctuation.""",
        report_review_blind="""\
An exclamation mark outside a verbatim name is a violation. Slang is a violation.""",
    ),
    QualityRule(
        name="Codelist values by name",
        report_writer="""\
Refer to a codelist value, such as a country or an indicator, by its name, not by its
code: "United States", not `USA`; "Gross domestic product, constant prices, percent change", not
`NGDP_RPCH`. Do not write a code next to its name.""",
        report_review_grounded="""\
A codelist code in the draft is a violation. Name the code, and give its name
from the findings or the data sources.
A dataset id outside a citation marker is a violation too. Name the id, and give the dataset's name
from the data sources.""",
    ),
    QualityRule(
        name="Datasets by name, cited once",
        report_writer="""\
- Refer to a dataset by its name, not by its id: "World Economic Outlook", not `IMF:WEO(1.0.0)`.
  Use a dataset id only inside a citation marker.
- Cite a value from a dataset only with the `[data_query <id>]` marker of its query. The pill of
  that marker names the dataset. Do not add a `[dataset <urn>]` marker to the same statement.
- Use `[dataset <urn>]` only to cite a general statement about the dataset, or about its series,
  that no data query supports. Examples: when the dataset was last updated, which periods the
  dataset as a whole covers, or what the dataset gives for each part in which its series differs
  from a requested fact.
- Cite the periods that one series covers with the `[data_query <id>]` marker of the query that
  gave them. When no data query gave them, for example when an availability query showed
  them, cite the dataset.
- To name the dataset that a statement comes from, write its name in plain text, without a
  marker. Right: "The World Economic Outlook dataset gives the inflation rate of 190 countries
  [dataset IMF:WEO(1.0.0)]". Wrong: "[dataset IMF:WEO(1.0.0)] gives the inflation rate of 190
  countries".
- Put each citation marker after the statement that it supports.""",
        report_review_blind="""\
a figure that has no citation to a publication or a `[data_query <id>]` marker
is a violation. A `[dataset <urn>]` marker alone does not cite a figure.""",
    ),
    QualityRule(
        name="Source names in the text",
        report_writer="""\
- The citation shows the reader the source, its name and its stated date. So a sentence usually
  needs no source name. Avoid naming the source when the citation is enough.
- Example: write "The unemployment rate is forecast at 5.1% in 2026 [data_query dq_0123abcd45]".
  Do not write "The World Economic Outlook dataset forecasts the unemployment rate at 5.1% in 2026
  [data_query dq_0123abcd45]".
- Name a source when the reader needs it. Example: two values for the same requested fact differ.
  Then name a publication by its kind and its stated date, and a dataset by its name: "A
  publication of 1 June 2025 forecasts growth of 2.1% [doc 12, page 3]. The World Economic Outlook
  dataset forecasts 2.4% [data_query dq_0123abcd45]." Another example: the query asks which
  sources cover a topic.
- When you name a source, use the name in the document metadata or the data-source descriptions.
  Never use an id, such as a dataset id or a document id.""",
        report_review_blind="""\
These are violations:
- a source named by an id, such as a dataset id or a document id;
- two values for the same requested fact that differ, where the reader cannot tell which source
  gives which value.""",
    ),
)

# Rendered only on a channel that configures a glossary.
LANGUAGE_AND_STYLE_GLOSSARY_RULES: tuple[QualityRule, ...] = (
    QualityRule(
        name="Glossary terms are verbatim names",
        report_writer="""\
A glossary term is also a verbatim name. Write it in one of the forms that the rule "Glossary terms"
allows.""",
        report_review_blind="""\
A glossary term is also a verbatim name. Its allowed forms are not violations: any one name of a
term that lists several names separated by a slash, the abbreviation after the full form's first
use, and a lower-case first letter in mid-sentence.""",
    ),
)
