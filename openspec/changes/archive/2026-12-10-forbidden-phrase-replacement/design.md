## Context

See proposal.md, "Why". The current state on `development`:

- A client rule (`QualityRule` in `app_properties.py`) has five optional prompt parts, one per
  research step. Nothing in code acts on what a rule says.
- `ResearchRunner._deliver_report` (`research/runner.py`) takes the draft the report loop settled
  on (`self._report`) and passes it to `_run_citation_step`. The research spec calls the citation
  step "the single permitted transformation" of the settled draft.
- `PrepTools` (`preparation/tools.py`): `update_query` runs the clarity check on its `query`
  argument and records the query after the check; `update_plan` records the steps. `update_plan`
  returns the labelled block that the agent presents to the user word for word.
- `ResearchRunner._handle_status_calls` (`research/runner.py`) turns the text of research-agent's
  `update_status` calls into the title of the activity stage it opens.
- `find_citation_markers(text, glossary=...)` (`research/citations.py`) returns each marker with its
  `start` and `end`.

The unmerged change `report-forbidden-phrases` (pull request #135) built a guard in which a model
rewords each sentence that uses a phrase. This change replaces that guard and does not build on its
code. The other change of #135, `preparation-client-rules`, gives client rules a
`preparation_agent` part. It is independent of this change, and this change does not need it.

## Goals / Non-Goals

**Goals:**

- No forbidden phrase in the delivered report text, the recorded query, the recorded plan or the
  research status lines. What the citation step adds from source metadata is outside this goal
  (see Risks).
- The same input gives the same output on every run.
- Only the characters of each use change, and the Markdown stays valid.

**Non-Goals:**

- Grammar around the replacement, such as "a" or "an" before it.
- Derived forms such as a plural of the phrase.
- The text listed in the spec requirement "Text that the replacement does not reach".
- Keeping any name that holds a phrase: publication titles, dataset names, data series or indicator
  names, publication series names and organisation names are replaced, also those that
  **language-and-style** asks the writer to keep verbatim. The person who owns the feature decided
  this (decision 6): a changed name is a smaller harm than a forbidden phrase that stays.

## Decisions

### 1. Code replaces the phrase; no model rewords text

A rule that forbids a phrase swaps one term for another. Code can make that swap exactly, so it
does, and no model is called.

Alternatives:

- **A model rewords each sentence that uses a phrase, and code verifies the answer** (the guard of
  #135). Rejected: the review found that a piece of a source sentence passed the verifier as a
  source name, so the phrase stayed, and that a rewording that changed the meaning passed every
  check. It also needs a sentence splitter, a verifier, a retry loop and a model call for every
  report where the writer missed the rule.
- **The same guard without the source excerpts, with cited titles as the only names.** Rejected:
  it removes the first gap but keeps the rewording call, the verifier, the retry loop and the
  meaning risk.
- **Code for plain uses, a model only for uses with emphasis inside.** Rejected: a fixed rule keeps
  the emphasis balanced (decision 7), so the model adds nothing there.

### 2. Each phrase names its replacement, inside the client rule

`QualityRule.forbidden_phrases` is a list of `ForbiddenPhrase(phrase, replacement)`, on the client
rule that is about the term, so the term's prompt parts and its replacement stay in one edit.

Alternatives:

- **A channel-level list under `prompts`.** Rejected: a second place to keep in step with the
  rule's prompt parts.
- **A list of phrases, with the replacement read from the rule's prompt text by a model.**
  Rejected: it needs a model call for every use.

A rule that sets only `forbidden_phrases` is valid. The replacement runs after the writer and the
reviews, so it needs no prompt part (spec delta of **application-config-schema**). A writer part
that asked for the replacement would make the writer change cited titles and quotations itself,
which the grounded review then flags.

### 3. Where the replacement runs

- **Report:** in `_deliver_report`, on `self._report`, before `_run_citation_step`. Every way out
  of the report loop passes here: the approved draft, the last permitted version and the draft kept
  after a failed revision. The failure path of the citation step delivers the replaced draft too.
- **Query:** in `update_query`, before the clarity check, so the check, the plan block and research
  read the recorded text.
- **Plan:** in `update_plan`, on each step, before the steps are recorded and returned.
- **Status lines:** in `_handle_status_calls`, on the joined title, before `_set_activity` opens
  the stage. The status text reaches the user only as that title.

Alternatives:

- **Inside the report review, as a violation.** Rejected: it misses the last permitted version,
  which goes out unreviewed, and each finding costs a whole revision.
- **On every draft in the report node, before the reviews.** Rejected: the research record would
  no longer keep the writer's text. A channel that wants the writer's own wording keeps a check in
  its `report_review_blind` part, and the replacement remains the safety net after it.
- **After the citation step.** Rejected: the text then holds marker tags and the glossary group,
  which the replacement must not change, and the annotations point at tag ids that a text change
  could disturb.

### 4. Finding a use

The phrase pattern is built as the one in #135: the phrase's words as whole words, in any case, with
white space, hyphens, a soft hyphen or Unicode dashes between them. It is matched on a view of the
text without emphasis marks (`*`, `_`, `~`, `` ` ``), and each match is mapped back to a span of the
original text, from its first letter to its last letter. A match is not a use when its separator
holds a blank line, a line break that ends a heading line, or a line break followed by a list
marker, `>`, `#`, `|` or a code fence. Phrases that share a
word are not supported (decision 8), so two matches never overlap, and decision 7 can apply them in
turn.

Alternatives:

- **A regular expression on the raw text.** Rejected: it misses `**jobless** rate`.
- **A Markdown parser.** Rejected: the replacement changes words only, and a parser adds a
  dependency and more code than the separator rule.

### 5. Protected spans

A use stays only when it stands wholly inside markup: a link
address (a Markdown link destination or a bare `http(s)` address), or a citation marker found by
`find_citation_markers`, with `glossary` set as the citation step sets it. The spans are computed on
the original text before any replacement.

Alternatives:

- **An `allowed_names` field for names that keep a phrase.** Rejected: every name is
  replaced (decision 6), so the feature does not need it.
- **Protect the catalogue's dataset names, and the series names of the turn's data queries.**
  Rejected by the owner: each list is code and a failure mode, and the design does not need it.
- **Keeping a use inside a quotation.** Rejected: a forbidden phrase is forbidden also in quoted
  words.

### 6. No exception for cited titles

Every use outside markup is replaced, also inside the title of a cited publication. The citation
pill still shows the title as the document metadata gives it, because the citation step adds it
after the replacement. The person who owns the feature chose this: a changed title is a smaller
harm than a forbidden phrase that stays, and the replacement then needs no model and no title read.

Alternatives:

- **A model call decides, for each use, whether it belongs to a cited title.** Rejected: a
  reference to a title and running text that cites the same document read alike to a model, so
  the call can both keep the phrase and change a title, and its answer is not deterministic.
- **Code keeps a use inside a full cited title, or inside a part of a title that quotation marks
  or emphasis set apart.** Rejected: a report can name a publication without marks, and marks can
  set apart a term that is also part of a title, so the rule can both change titles and leak the
  phrase.
- **Keep the phrase in the title only when the whole title is written.** Rejected: the writer often
  shortens a title, so the rule would keep little, and it adds the title read to every delivery.

### 7. Writing the replacement

The replacement copies the case pattern of the candidate: a candidate in capitals only (two letters
or more) gives a replacement in capitals; otherwise only the first letter of a replacement word
changes (each word capitalised, first word capitalised, or as configured), so that an acronym in the
replacement keeps its capitals. Its words are its parts between white space, so a configured hyphen
stays; they are joined with a hyphen only when the candidate has two or more words and every
separator is a hyphen or a dash, and otherwise the configured spacing stays. Each emphasis mark run
inside the span moves to the edge it belongs to. Two consecutive runs of the same marks are deleted
first, because the pair either splits one emphasis in two (`*jobless* *rate*` becomes
`*unemployment rate*`, not bold) or emphasises only a part of the candidate (`job**less** rate`
becomes `unemployment rate`). Of the runs left, a run that directly follows a letter or a digit
closes an emphasis and goes to the end, and a run that follows another character opens one and goes
to the start. A run inside a word has a letter on both sides, so its neighbours cannot tell which
way it faces; Markdown pairs runs by their order, so it closes when the same run stands open before
the candidate on its line (an odd count of the runs there that can be emphasis: a list bullet, an
underscore inside a word and a run inside a link or a marker do not count), and opens otherwise.
Then the
replacements are applied from the last span to the first, so the spans recorded in decision 4 stay
valid without tracking offsets.

Alternatives:

- **Delete the inner marks.** Rejected: in `**jobless** rate` the span starts after the opening
  `**`, so deleting the inner `**` leaves `**unemployment rate` with an unclosed mark, which the
  reader sees as asterisks.
- **Move every inner mark to the end.** Rejected: `jobless **rate**` would become
  `unemployment rate****`.
- **Keep each mark in place and map the old words to the new ones.** Rejected: the mapping is
  arbitrary when the word counts differ, and a word with no new word leaves empty marks.

### 8. Validation

`ForbiddenPhrase` forbids unknown fields and blank values. `GenericPolicy` rejects a generic rule
that sets `forbidden_phrases`. Nothing else is checked: the feature is built for a few phrases, so
three configurations are declared unsupported instead of validated (the application-config-schema
delta): two phrases that share a word, the same phrase in two spellings, and a replacement that
holds a forbidden phrase.

`forbidden_phrases` stays a list, so a second phrase needs no change of the configuration's shape.
A list costs one combined pattern and one lookup of the replacement per match.

Alternatives:

- **Validate the three configurations.** Rejected for now: the feature is built for a few phrases,
  and each check is code and tests for a configuration that it does not support.
- **One `forbidden_phrase` per rule instead of a list.** Rejected: it saves little code, and moving
  to a list later would change the shape of every channel's configuration.

### 9. Failures and logging

The whole replacement of one text runs inside `try`/`except Exception`: on an error, the text goes
on as given and one WARNING names the target and the exception kind, as the other delivery steps do
(`_warn_delivery_failure`). The replacement is synchronous and takes no noticeable time, so it opens
no activity stage of its own, and the citation step keeps its own stage as on `development`. The
timer of the citation step's record (event (8c) of the INFO request skeleton) starts after the
replacement, so that record measures the citation step alone. One INFO record per text with a
candidate gives the target, the counts and the duration (the **logging-policy** delta).

### 10. One module for both phases

`app/forbidden_phrases.py` holds finding, protection and replacement, and is used by
`preparation/tools.py` and `research/runner.py`. The separator characters and `phrase_words` live
in `app_properties.py`, because validation needs them and `app_properties` must not import the app.

Alternative: a module under `research/` — rejected, because preparation would then import a research
module for code that is not about research.

## Risks / Trade-offs

- [A cited title that holds the phrase is changed in the report text] → Accepted (decision 6).
- [What the citation step adds from source metadata after the replacement shows the phrase as the
  source writes it: the citation pills, the data-query cards, the rows of the References section,
  and the glossary group and table] → Accepted by the person who owns the feature: these name the
  sources as they are.
- [A quotation from a source is changed] → Accepted: a forbidden phrase is forbidden also in quoted
  words (decision 5).
- [A title that the user names in the query or the plan is replaced, and research works from the
  recorded query and plan (`build_initial_state` seeds research only from them)] → Research then
  searches under the replaced words; semantic search and the document list usually still find the
  publication. A client rule's `research_agent` part can ask research to search under the phrase
  too.
- [A sentence that names both terms repeats the replacement] → Accepted; the meaning stays.
- [A use inside a fenced code block or a code span is replaced] → Reports rarely carry code; the
  replacement stays valid Markdown.
- [A use that a line break splits inside a quotation block (`jobless\n> rate`) is not found] →
  Accepted; the writer seldom wraps quotation lines.
- [The two words of a use carry different kinds of emphasis (`_jobless_ **rate**`)] → The moved
  marks interleave with their partners outside the span, and one pair shows as literal marks.
  Accepted: nesting them would change characters outside the span, and writers seldom emphasise the
  words of one term differently.
- [An emphasis that opened on an earlier line of the paragraph, or inside a combined run such as
  `_**`, is not seen when a run inside a word is classified] → The run may face the wrong way.
  Accepted as rare.
- [Grammar around the replacement] → Non-goal.
- [This change and `preparation-client-rules` both modify the requirement "Prompts carry the
  channel's client rules"] → Whichever merges second rebases its delta on the merged text.

## Migration Plan

- A channel adds `forbidden_phrases` to the client rule about the term. A `report_writer` part that
  asks the writer for the replacement is no longer needed, and a `report_review_blind` check for the
  phrase is not either: the replacement runs after both.
- Rollback: remove `forbidden_phrases` from the rule. A channel without it runs as before.
- #135 drops its change `report-forbidden-phrases` and its guard, and keeps
  `preparation-client-rules`.

## No changes required

- The code of `research/citations.py` and of the citation step: it reads the replaced draft as any
  draft, and the marker spans it parses are protected.
- The report loop, the reviews and the research record: the replacement runs after the loop and
  stores nothing.
- The writer and review prompts: the app does not add the list to any prompt.
- `approve_plan`: it compares the recorded plan with the block the agent presented, and both hold
  the replaced steps.
- The requirement "The research query keeps exactly what the user asks for": it tells the agent to
  keep the user's words, and the code replaces the forbidden phrase after the agent writes them.
- `dial_conf/core/applications-template.json`: `forbidden_phrases` has a default, so the template
  does not set it.
- `README.md`: no new setting.
- Resume snapshots: the plan they store is the recorded plan, already replaced.
