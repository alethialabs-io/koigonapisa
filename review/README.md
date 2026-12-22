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

## 9. Lawyer rounds (from round 2)

Adopted from the peer projects (docs/PEERS.md §"What we adopt"). No peer project has put
lawyers on its findings; these rules make our rounds measurable and hard to game.

- **Reviewers.** At least two named lawyers per round: one with legislative drafting experience
  (a ministry or parliamentary legal department, or the Законодателен съвет) and one practitioner
  (адвокат, юрисконсулт or magistrate). Students review only under a qualified reviewer.
- **Questions.** The three in §2. Then, for each item:
  4. **Deliberate:** does the text refer to the repealed or missing unit on purpose
     (transitional, historical, or dealing with its consequences)?
  5. **Redirect:** does a redirect clause („препратките към … се считат за препратки към …“)
     save the reference?
  6. **Fix:** should a drafter fix it, and with what wording? (Optional, free text.)
  Every answer quotes the phrase it rests on.
- **Sample.** Stratified by kind and by timing class (ended after source / born broken). The goal
  is about 73 items per kind, which gives ±5 points at 95% precision, with a minimum of 25. Every
  finding is reviewed for kinds with fewer than 25. The sample also holds 60 references judged in
  order. The sample also mixes in **seeded controls**: 10 sound references and 10 with a planted
  defect, unmarked. A reviewer who misses more than 2 controls is not scored.
- **Signed verdicts.** A reviewer signs the SHA-256 of their answer file (a detached SSH or GPG
  signature, or a qualified electronic signature). The signature and the digest are published with
  the round. Agents can verify signatures; they cannot make them.
- **Agreement.** We publish κ between the two lawyers (target ≥ 0.7) and κ between each lawyer and
  our verdict. A third lawyer adjudicates disagreements, and the disagreement stays in the report.
- **Use.** A kind whose lawyer-measured precision, by the Wilson lower bound, is at least 98%
  qualifies for Доказано (docs/METHODOLOGY.md §4). A kind below that stays Вероятно. A kind below
  90% is reported as a count only, until it is fixed and re-measured.
- **AI rounds** (rounds 0 and 1) run first, to remove errors before lawyers' time is spent. They
  never count towards Доказано.

## 10. Lawyers verifying single findings

Outside the rounds, verified lawyers confirm or dispute single findings on `/za-yuristi`. Two
confirmations with no dissent left unsettled make a finding „Потвърдено от юрист“; a dissent goes
to a third lawyer as in §5. Their κ and per-kind precision are computed from the stored
verdicts (`murtvi review lawyers`, `review/rounds/lawyers/score.json`). See
[docs/REVIEW-LAWYERS.md](../docs/REVIEW-LAWYERS.md).
