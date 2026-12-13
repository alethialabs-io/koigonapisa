# Round np-0: AI review of „Провери наказателно постановление“ (#50)

> **This is an AI review round, not a lawyer review.** It stands in for the two administrative-law
> practitioners until launch. It does not promote any finding or defect kind to **Доказано**, and
> it does not count toward precision or κ (review/README.md §6). Every judgement below should be
> re-checked by a qualified reviewer before it is relied on.

- **Material:** apps/web/tests/fixtures/np/01–25.txt, run through `checkDecree` against
  data/export as of 2026-12-13, with today = asOf. The per-item answers are in
  [answers.jsonl](answers.jsonl).
- **Sources used:** the 25 court decisions at their justice.bg URLs. All were fetched directly and
  none was blocked. Two ДВ materials on dv.parliament.bg were also fetched: ДВ 101/2016
  (idMat=110202) and ДВ 51/2007 (idMat=3860). No commercial databases, mirrors or archives.
- **Code read:** apps/web/lib/legal/decree.ts, check.ts, components/decree-box.tsx,
  components/check-result.tsx, lib/trust.ts, messages/bg.json, docs/METHODOLOGY.md.
- The decree report users print is `DecreeResultView` / `LinkRow` in components/decree-box.tsx;
  check-result.tsx is the single-citation view. The wording review covers both.
- expected.json is a hand-written lawyer reading, not a record of our output. Two of the wrong
  verdicts below (07 and 17) are written into it as unknown acts, so the tests pinned those bugs.

## 1. Summary counts

| | count |
|---|---|
| Fixtures | 25 |
| Citation rows our check reports | 93 |
| …ok | 37 (all 37 judged correct) |
| …outside the corpus | 48 (38 correct; 2 should have been ok; 8 duplicates) |
| …defect („absent“) | 8 (all 8 wrong) |
| Missed citations | 1 |

| Judgement (94 items = 93 rows + 1 missed) | count |
|---|---|
| correct | 72 |
| wrong verdict | **10** (8 false „absent“ on seeded acts; 2 covered acts read as outside the corpus) |
| spurious (duplicate row) | 8 |
| misleading label | 3 |
| missed citation | 1 |

| Dates | count |
|---|---|
| Violation date correct | 24 / 25 (5 picked by the fallback) |
| Violation date wrong | 1 (03) |
| Decree date missed | 3 (21, 23, 24: „НП №…“) |

**Agreement with the courts.** No ok verdict is contradicted; in 07 and 09 the court names the same
version or in-force date we use. All 8 „absent“ defects contradict the courts, which applied those
ЗАНН and ДОПК provisions as law in force. Courts changed the legal basis in 02, 11, 14, 17 and 21,
always by choosing the right provision, sentence or order, never because a covered provision did
not exist; that is outside what our check answers (see W5).

## 2. Disagreements

- **D1 (high). False „absent“ on seeded acts: 8 rows in 09 (ЗАНН чл. 36/2), 10 (ЗАНН чл. 53) and
  23 (ДОПК чл. 273, 13, 13/1, 12/1/1, 4, 5).** ЗАНН's consolidation starts at its seed (in force
  2025-10-31), ДОПК's at 2021-05-01; earlier dates find no version, so `checkUnit` returns
  `absent`. METHODOLOGY §5 promises such citations are „not checked (#110)“. The report also adds a
  „later“ note pointing to чл. 3, ал. 2 ЗАНН, which invites a false milder-law argument, and an
  unlabelled ДВ link that reads as the version's source. НК and ЗНА are exposed the same way.
- **D2 (high). Covered acts read as outside the corpus when a title word is inflected: 07
  („Закона за движение по пътищата“), 17 („Закона за данъка върху добавената стойност“).**
  `actMatchers` makes only the first title word flexible. In 17 the same provision gets two answers
  in one printout. Both readings were pinned in expected.json.
- **D3 (medium). Duplicate rows for one provision: 05, 06, 08, 15, 17, 18, 22.** `key()` dedupes on
  `act ?? actText`; title vs acronym, one space or one word apart makes a new row. 8 extra rows.
- **D4 (medium). Missed citation in 06: „т.2 от Заповед РД-01-402/15.07.2020г на МЗ“.** `START`
  matches only „чл.“, „член“, „§“; the report is silent about it.
- **D5 (low). Wrong violation date in 03:** the fallback took a registration deadline. The fallback
  is labelled „датата на нарушението от текста“ (also used in 01, 04, 07, 22, correctly there).
- **D6 (medium). Decree date missed for „НП №…“ (21, 23, 24):** `\bнп\b` never matches Cyrillic,
  because JavaScript's `\b` is ASCII-only even with `u`. The decree-date „later“ check never runs.
- **D7 (medium). Labels drop „изр.“, „пр.“, „пар.“ (08, 18; 14 and 17 affected).** Courts decided
  14 and 17 on exactly изр. 1 vs изр. 2 of чл. 185, ал. 2 ЗДДС. In an EU regulation „пар.“ is the
  paragraph.
- **D8 (medium, not a verdict error). ok rows whose text is wrong for that date:** ЗДвП чл. 190,
  ал. 3 lacks „електронен фиш“ (§ 38 ДВ 101/2016 failed on „наказателното постановление“);
  ЗДвП чл. 183, ал. 1, т. 1 keeps wording that § 56, т. 1, б. „а“ ДВ 51/2007 deleted (nested
  quotes). Both are marked `partial`; the report never says so.

## 3. Report wording, by severity

1. **W1 (critical).** A defect is shown where the honest answer is „not checked“ (D1); the counts
   line adds these to „с дефект“.
2. **W2 (high).** `LinkRow` prints only `tb.proves`; `tb.doesNotProve` and „Проверете източника“
   are dropped. The copied text (`reportText`) has no trust boundary at all.
3. **W3 (high).** The applied version is not shown: no in-force span, and the ДВ issue is not
   labelled as the version's source vs the act's last amendment.
4. **W4 (high).** Partial consolidation is invisible (`Version.consolidation` dropped by
   `checkParsed`).
5. **W5 (high).** „В сила“ reads as „правилно цитирана“. The disclaimer should say a provision in
   force can still be the wrong provision, paragraph or sentence, and that sentence qualifiers are
   not checked separately.
6. **W6 (high).** The „later“ note claims a change whenever the verdict differs (including D1), and
   misses amendments that change the text while the provision stays in force — the чл. 3, ал. 2
   ЗАНН case.
7. **W7 (medium).** The coverage line omits seed dates; the /pokritie link is hidden in print.
8. **W8 (medium).** The date's provenance is not printed; the fallback reads as certain.
9. **W9 (medium).** Roles are guessed from nearby words and shown as fact (ЗАНН чл. 36, 53 tagged
   as the basis of the penalty).
10. **W10 (medium).** Duplicates inflate the counts line (D3).
11. **W11 (low).** „Води до действаща разпоредба“ on a past date reads as „in force now“.
12. **W12 (low).** The printout cannot be tied to a decree number.
13. **W13 (low).** The report doesn't say that only „чл.“/„§“ starts are detected (D4).

## 4. Fixes

| # | Fix | Where |
|---|---|---|
| F1 | A „not checked before the seed date“ result, counted apart from defects and „outside the corpus“, never used for `later` | lib/legal/check.ts, decree.ts, messages |
| F2 | Allow the article on every title word in act matching; correct 07 and 17 in expected.json | decree.ts `actMatchers`, fixtures |
| F3 | Replace `\bнп\b` with a Unicode-aware boundary; audit other `\b` | decree.ts `DECREE_CTX` |
| F4 | Dedupe out-of-corpus rows on a normalised act key | decree.ts `key` |
| F5 | Keep sentence and proposition qualifiers in the label; „пар.“ in an EU regulation is a paragraph | decree.ts, decree-box.tsx |
| F6 | Print both halves of the trust boundary; add it to the copied text | decree-box.tsx |
| F7 | Show the applied version: span and source issue | check.ts, decree-box.tsx, check-result.tsx |
| F8 | Mark partial versions | check.ts, decree-box.tsx, check-result.tsx |
| F9 | `later`: report a change of version, not only of verdict | decree.ts, decree-box.tsx |
| F10 | Say how the violation date was chosen; the fallback asks the user to confirm | decree.ts, decree-box.tsx |
| F11 | Disclaimer: „в сила ≠ правилно избрана разпоредба“; seed dates in the coverage line | messages, decree-box.tsx |
| F12 | State on the report that only „чл.“/„§“ starts are detected | messages |
| F13 | Roles shown as a guess; ЗАНН procedural articles not tagged as the penalty basis | decree.ts |
| F14 | Pipeline: re-run § 38 ДВ 101/2016 (articled anchor) and § 56 ДВ 51/2007 (nested quotes) on ЗДвП; look for similar failed steps | pipeline |
| F15 | Optional printed-only „№ на НП“ field | decree-box.tsx |

## 5. Fixtures with no disagreement

01, 02, 04, 11, 12, 13, 14, 16, 19, 20, 24, 25 (14 and 19 still have D7/D8 wording issues; 24 has
D6).
