<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Peer projects: formal and computational checking of references in national law

Read 2026-12-14 from the projects' own repositories, reports and papers (via the GitHub API at
`main` on that day). Nothing third-party was run. "n/p" means not published. This supersedes the
dvns-law snapshot in RESEARCH.md §2 (2026-12-10).

## Summary

1. **Italy, dg996/dvns-law.**
   - v1: 1,647 findings (1,588 certo, 59 probabile).
   - v2: 3,034 Lean theorems in 3,002 of 116,748 state commi.
   - An outside audit of v2 found 32 false positives and 290 references saved by a redirect clause.
2. **No project has lawyers reviewing.** Every "second reading" is an AI model or the author.
   - dvns-law's κ 0.82/0.72 is one agent reading twice.
   - Four independent models reach Fleiss κ 0.51/0.43.
3. **Canada, richardsondx/lean-canadian-law.** It runs on Lean 4.
   - Scale: 11,748 federal instruments, English and French, with 186,888 references kernel-checked.
   - Its "132 proved dangling" fell to 1 fault in law in force after outside review (issue #59).
   - Its plain-text finder is 96.7% accurate as a parser, but only 5 of 80 sampled "faults" are faults in law.
4. **A whole ecosystem exists.**
   - Lexifina's lean-us-law started the genre.
   - lexifina/awesome-formal-law lists 369 projects, ours among them.
   - Checkable Law's VLRS re-checks other projects' findings at a point in time.
5. **Raw rates differ by more than 1,000×.** They run from 0.011 per 1,000 references (Canada, after review) to 65 per 1,000 (EU, counting every reference to a repealed act). Definitions explain most of the spread, not the quality of the law.

## Comparable rates

| Project / block | Units | Refs checked | Reference findings | Per 1,000 refs |
|---|---:|---:|---|---:|
| IT v1, historical | 123,234 acts | 250,630 | 297 | 1.19 |
| IT v1, regional | 45,112 acts | 47,918 | 446 | 9.3 |
| IT v1, state in force | 76,844 acts | n/p | 670 (602 with no saving clause) | n/p |
| IT v2, state | 10,427 acts | n/p | 2,177 (1,751 after audit) | n/p |
| CA federal, proved | 11,748 instruments | 186,888 | 132 | 0.71 |
| CA after review (#59) | same | 186,888 | 1 fault | 0.011 |
| CA plain text F1 | same | 366,678 | 11,793 raw / ≈380 real | 32.2 / ≈1.0 |
| Ontario lean-on-law | 2,376 texts | 33,939 | 386 (AI-confirmed) | 11.4 |
| US lean-us-law | ≈275,073 sections | ≈1,265,158 | 33,989 | ≈26.9 |
| NL lean-dutch-law | 22,377 | 581,242 | 1,079 | 1.86 |
| NL after VLRS | same | 581,242 | 137 dangling | 0.24 |
| EU lean-eu-law | 44,633 | 284,414 | 18,452 / 7,008 with no redirect | 64.9 / 24.6 |
| UK uk-lean-formalation | 3,511 Acts | 412,207 | 690 / ≈474 genuine | 1.67 / ≈1.15 |
| **BG koigonapisa, 2026-12-14** | **23 acts** | **36,275 (in corpus)** | **97 Вероятно + 108 Сигнал** | **2.7 (5.7 with signals)** |

Why raw counts are not comparable:
1. **References to repealed units.** NL counts neither repealed articles nor references to repealed regelingen; counting them would put NL at about 54 per 1,000. EU, IT and US count them. CA treats them as not faults.
2. **Redirect clauses** ("i richiami a … si intendono riferiti a …"). The EU count is 64.9 without that test and 24.6 with it. IT removes them. NL, CA and UK do not test for them.
3. **References outside the corpus.** IT excludes 75,601 external and 36,605 out-of-corpus references. CA counts them but claims no fault. UK checks internal references only.
   - We check references within our 23 acts only. This is the main reason our absolute count is small: dvns-law covers the whole national corpus.
4. **Historical breaks or today's state.** IT counts historical breaks too; VLRS separates them by timing. Everyone else, including us today, reports today's state only.
5. **Range members.** Lexifina counts a range once. We record a member inside a working range as a Сигнал.
6. **Deliberate references to repealed text.**
   - UK excludes 5,594 of them.
   - IT v2 excludes 658 amending, conversion and delegation commi.
   - Lexifina does not check revoking or amending clauses.
   - We keep "по отменения чл. …" on purpose.
7. **Language doubling.** CA counts English and French separately.
8. **What evidence counts.** IT v2 and US include faults found by models or by reading. CA's headline is proof-only.

## Projects in brief

- **Italy, dg996/dvns-law** ([repo](https://github.com/dg996/dvns-law), [METODO](https://github.com/dg996/dvns-law/blob/main/METODO.md), [v2 report](https://github.com/dg996/dvns-law/blob/main/contributi/v2/REPORT.md), [audit](https://github.com/dg996/dvns-law/blob/main/contributi/analisi_parallela_v2/REPORT.md)).
  - **Corpus:** Normattiva plus 24 regional sources.
  - **Proofs:** one `decide +kernel` theorem per finding.
  - **certo:** proved, re-checked on the official page, and in a class with high hand-measured precision.
  - **v2 confirmation:** a repealed-reference candidate counts only when two different models both say "error". Otherwise it goes to "da verificare" (3,766).
  - **Exclusions:** amending commi, delegation criteria, redirect clauses.
  - **Validation:** 238 hand checks by class; AI double readings.
  - **Outside contributions:** issue first, then a PR once the issue is labelled `approvato`. Results go in `contributi/` before `risultati/`.
  - **Output:** a "semplificazione" list of 982 references to fix, grouped by the act that broke them.
- **Canada, richardsondx/lean-canadian-law** ([repo](https://github.com/richardsondx/lean-canadian-law), [CORRECTIONS](https://github.com/richardsondx/lean-canadian-law/blob/main/CORRECTIONS.md), [issue #59](https://github.com/richardsondx/lean-canadian-law/issues/59)).
  - **Source:** one snapshot of Justice Canada XML, with no point-in-time dates.
  - **Proofs:** `decide` theorems per instrument. Executable layers handle plain text, definitions, blame and bill linting (C-43).
  - **Validation:** "no human lawyer sign-off"; an LLM "lawyer agent" stack does the reading.
  - **Corrections:** the first headlines were retracted after a reader found four modelling errors.
  - Sibling repos cover Ontario, Alberta, BC, Manitoba and Saskatchewan. Blawx (Lexpedite) is rules as code, not reference checking.
- **US, lexifina/lean-us-law** ([report](https://github.com/lexifina/lean-us-law/blob/main/REPORT.md)).
  - **Scale:** 1.2M references proved to land on a provision in force; 33,989 reference faults (`danglingRef`, `refToInactive`, `wrongReference`).
  - **Records:** the evidence basis (proved / mechanical / reading) is recorded apart from the kind.
  - **Ranges:** judged by their ends.
  - **Shared format:** a fault schema in [STANDARDS.md](https://github.com/lexifina/awesome-formal-law/blob/main/STANDARDS.md) and a registry.
- **NL, degrootruben/lean-dutch-law** with the [VLRS NL run](https://github.com/checkablelaw/vlrs/blob/main/runs/nl/REPORT.md).
  - 1,079 dangling references re-dated: 796 ended at another date, 137 truly dangling.
  - Two blind AI readers; precision 136/147 and 130/140.
  - Seeded "zq" controls (25 sound, 25 seeded), all correct.
- **EU, lean-eu-law and eu-law-lean.** 18,452 references to repealed acts, 7,008 of them with no redirect. A hand check of 20 found only 2 genuine.
- **UK, uk-lean-formalation.** 690 high-confidence findings, about 474 genuine. It excludes 5,594 citations of repealed provisions as often deliberate.
- **Catala** (France, [arXiv 2103.03198](https://arxiv.org/abs/2103.03198)). Lawyers and programmers co-write the code, and the output includes a lawyer-readable PDF.
- **L4 / Legalese** ([l4-ide](https://github.com/legalese/l4-ide)). Encodings move from draft to adversarially-reviewed to reviewed. "Reviewed" means a named domain expert has signed HG1, a detached SSH signature over a content digest. "Agents can verify signatures; they cannot make them."
- **VLRS** ([checkablelaw/vlrs](https://github.com/checkablelaw/vlrs)), a draft standard. Every answer carries:
  - two dates, the SHA-256 of the publisher's bytes and a byte span;
  - one of four results with timing sub-cases: ended after the source took its words, on that day, before it, before coverage, or dangling/undetermined;
  - its caveats.

  Runs also need seeded controls and two independent checkers.

## What we adopt

**A. Measure the precision of faults in the law, per class,** not the extractor's precision. Canada's 96.7% parser accuracy against 5/80 real faults is the warning.

**B. Use two axes.**
- *Basis*: proved, mechanical or reading.
- *Kind*: our kinds mapped to Lexifina's `danglingRef`, `refToInactive` and `wrongReference`, and to the VLRS timing cases.
- Our point-in-time rebuild can fill in VLRS timing better than any peer.

**C. Report deliberate references separately, never in a headline.** This covers:
- transitional references ("по отменения …");
- amending provisions;
- redirect clauses ("препратките към … се считат за …");
- range members (each range counted once).

Publish the exclusion counts too: outside the corpus, EU acts, unparsed.

**D. Lawyers, as no peer has done.**
- At least 2 named lawyers per round: one from legislative drafting, one practitioner.
- Signed verdicts over a digest of the batch they judged.
- A stratified sample with a published seed: about 73 items per class for ±5% at 95%. Include seeded and sound controls.
- Blind questions:
  1. Does the text cite this target?
  2. Was the target in force on the source's date?
  3. Is the reference deliberate?
  4. Does a redirect clause save it?
  5. Should a drafter fix it, and with what wording?
- Agreement: κ between the lawyers (target ≥ 0.7) and κ between each lawyer and our verdict. A third lawyer adjudicates, and the disagreement is published.

**E. Disputes.**
- An issue-first route with an approval label; contributions kept apart from results.
- A dated corrections log with old and new numbers.
- A model-found finding counts only when two independent readers agree.

**F. Comparability.**
- Emit VLRS-shaped rows and Lexifina fault kinds.
- Always publish denominators: acts, references checked, references excluded by reason.

**G. Presentation.**
- "Fix in bulk" lists grouped by the act that broke the references.
- A legislator-facing annex shaped like Canada's Miscellaneous Statute Law Amendment bills.
- Bill linting before passage.
