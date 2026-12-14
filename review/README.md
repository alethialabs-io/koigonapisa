# Human review protocol / Протокол за преглед от юристи

Lean proves that our reasoning about a reference is sound, given the facts we read from the
official texts. It cannot prove that we **read** those texts correctly. Law-trained reviewers check
the reading. Their measured agreement with our findings decides which findings may be shown as
**Доказано** (docs/METHODOLOGY.md §4).

This folder holds the protocol, the annotation guidelines, the blind samples and the reports.
Everything here is CC0.

## 1. Who reviews

- Lawyers (адвокати, юрисконсулти), magistrates, academics and law students in their final two
  years. A student's review counts once a qualified reviewer has signed off on it.
- Reviewers give a name and a role, or review anonymously. Named reviewers are credited on
  `/prinos`.
- **Conflict of interest.** A reviewer declares, in the review, any professional involvement with
  the provision: drafting it, litigating under it right now, or advising the body that proposed
  it. A declared conflict doesn't disqualify the reviewer. The review is still recorded, but it is
  left out of precision and κ.

## 2. What is reviewed

Each **item** is one reference and our verdict on it on one day:
- the citing text (a quote with the provision link);
- the target as we resolved it;
- the target's text on that day, or why it has none (repealed, voided, never existed, not yet
  in force);
- the ДВ / КС sources for each of those facts.

Reviewers answer three questions:

1. **Reading.** Is the citation read correctly: the act, the article, paragraph, point and letter,
   and the range? (`yes` / `no` / `unclear`)
2. **Facts.** On that day, is the target's state as shown (live, repealed, voided, absent, pending,
   renumbered)? (`yes` / `no` / `unclear`)
3. **Verdict.** Given 1 and 2, is the reference defective in the way we say? (`confirm` / `dispute` /
   `unclear`)

For `no` and `dispute`, a reason is required, citing a ДВ issue, a КС ruling or the text itself.
The per-kind guidelines are in [GUIDELINES.md](GUIDELINES.md).

## 3. Sampling

`murtvi review sample` draws the sample from a frozen data release (its version is written into
the sample file):

- **Findings**, stratified by defect kind. Each kind with at least 30 findings gets enough items
  for its precision to be measured with a Wilson 95% interval no wider than ±5 points at the
  observed rate. Every finding is included for kinds with fewer.
- **References judged in order**, at least 100, sampled uniformly. This measures what we **miss**:
  a reviewer finding a defect here is a false negative.
- The draw is seeded (`--seed`), so anyone can reproduce it from the release.

The first round (#62) uses 400 items.

## 4. Double-blind

- Each item goes to **two** reviewers who don't see each other's answers.
- Reviewers see our verdict, since that is what they judge. They don't see our tier, the kernel
  proof or other reviewers' names.
- Assignment is random, and no reviewer gets two items from the same provision.

## 5. Adjudication

- When the two reviewers agree, that answer stands.
- When they disagree, or one answers `unclear`, a **third reviewer** sees both answers and their
  reasons, and decides. The third reviewer's decision is final for the round. All three answers are
  kept.
- A reviewer's `dispute` that the adjudicator upholds is a **correction**. It gets an entry in
  `/popravki`, a fix and a regression test, as for any reported error (docs/METHODOLOGY.md §7).

## 6. What we compute and publish

`murtvi review score` writes the report for a round:

- **Precision per defect kind**: confirmed ÷ (confirmed + disputed) after adjudication, with the
  Wilson 95% interval. `unclear` items are counted and shown, but left out of the ratio.
- **False negatives** from the in-order sample, with a Wilson interval.
- **Agreement**: Cohen's κ between the first two reviewers on the verdict question, per kind
  and overall, with raw agreement.
- **Tier effect**: which kinds now meet the Доказано bar (precision ≥ 98%, Wilson lower bound
  ≥ 95%). Only those kinds' findings can be promoted. Tiers are recomputed in the next data
  release.

Reports go in `review/rounds/{round}/report.md`, next to the sample and the anonymised answers.
Emails and conflict declarations are not published.

## 7. Where reviews come from

- **Rounds**: invited reviewers working through a sample, as above.
- **The open form** (`/pregled`, „Оспори / потвърди“ on every finding): every submission becomes a
  public GitHub issue labelled `legal-review`. Open-form reviews aren't blind, so they don't count
  towards precision or κ. They are read and adjudicated like any report. An upheld dispute is a
  correction, and confirmed findings can be added to the next round's sample.
- A review closed as *not planned* (a test, spam or a withdrawn submission) is not credited.

The form asks the three questions of §2, requires a reason for `no` and `dispute`, and takes a
role and a conflict-of-interest declaration (§1). The issue says only *that* a conflict was
declared; the declaration's text and the email go to the team privately. Each issue carries a
machine-readable block after the marker `<!-- koigonapisa:review v1 -->`. To collect them:

```
python3 scripts/collect-reviews.py   # needs the gh CLI, signed in
```

This writes `review/rounds/public/answers.jsonl` (one line per finding review: reviewer
`H-<issue number>`, `role: "open"`, the profession in `profession`, the issue URL among the
sources) and `data/reviews/opinions.json`, which the finding pages show as „Мнения на юристи“.
Commit both; the site never calls GitHub for them. These answers are not blind: keep them out of
`murtvi review score` for a round.

## 8. Files of a round

```
murtvi review sample data/export --out review/rounds/1/sample.jsonl --seed <published seed>
murtvi review score review/rounds/1/sample.jsonl review/rounds/1/answers.jsonl > review/rounds/1/score.json
```

`answers.jsonl` holds one answer per line: `{"item": "f:…", "reviewer": "R07", "verdict":
"confirm", "role": "first|second|adjudicator", "conflict": false}`. Reviewer ids are pseudonyms,
and the key mapping them to names stays private.
