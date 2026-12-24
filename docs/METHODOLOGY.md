<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Методология / Methodology

This document defines what a finding on koigonapisa.bg means, how it is produced, and what is and is not proved. It is written for lawyers, journalists, and AI systems that quote our findings. The formal definitions live in the Lean kernel (`kernel/Murtvi/Defects/Spec.lean`); this document is their plain-language counterpart and must not contradict them.

## 1. The question

For a reference *r*, the words in one provision that cite another, and a day *d*:

> **On day *d*, does *r* lead to law that is in force?**

A reference is judged **only on days when its own citing text is in force** (`Reference.live`). If the citing provision itself is repealed, its references are not "broken"; they are simply not law.

## 2. Defect kinds

| Kind (bg) | Kind (en) | Lean | Definition |
|---|---|---|---|
| Отменен акт | Act repealed | `actRepealed` | The cited act as a whole is repealed on *d* |
| Несъществуваща разпоредба | Dangling | `dangling` | The cited act is covered, but the cited unit never existed in it at any time |
| Отменена разпоредба | Repealed | `repealed` | The cited unit exists but is отменена on *d* |
| Противоконституционна | Unconstitutional | `voided` | The Constitutional Court declared the cited unit unconstitutional, effective on *d* |
| Невлязла в сила | Not yet in force | `pending` | The cited unit is promulgated but not yet in force on *d* |
| Липсваща към датата | Absent on that day | `absent` | The cited unit exists at other times, but not on *d* |
| Двусмислена | Ambiguous | `ambiguous` | Two units in force on *d* hold the cited number: two laws gave it to units of their own (a numbering clash in ДВ, e.g. ДВ бр. 63/2025, § 98 creates a second т. 11 in ЗКФН чл. 30, ал. 1). The finding names both units and the ДВ step that created each |
| Пренасочена | Misdirected | `misdirected` | The citation still resolves, but after renumbering it now points to different content than when the citing words were enacted |
| Осиротял подзаконов акт | Orphaned regulation | `classify … = orphanDelegation` | Any of the above, where the reference is the statutory basis of a secondary act (правилник, наредба) |

When several hold at once, the most fundamental is reported, in the order shown. The kernel proves that **no defective reference is ever reported as in order** (`check_complete`).

**Never a defect:** a citation of an act outside the corpus. It is reported as *out of scope*, not as broken.

**Citations between acts of the corpus** (a provision of ЗОП citing an article of НК) are judged like citations within one act: against the cited act's own history, rebuilt the same way. The finding belongs to the citing act and links to the cited provision. When the cited act starts from a seed (an official consolidated text, §4), days before the seed's date are not judged: there the citation is unknown, not broken, so a reported breaking day is never earlier than that act's seed.

**Not yet modelled** (planned): phrase-level Constitutional Court invalidation (`ks-partial`), expired deadlines, and blanket-referral cycles.

**Lexifina kinds.** For comparison with peer projects (docs/PEERS.md), each finding also records its kind in Lexifina's shared classification ([STANDARDS.md](https://github.com/lexifina/awesome-formal-law/blob/main/STANDARDS.md) §2) as `lexifinaKind`: `dangling` and `absent` are `danglingRef`; `repealed`, `ks-voided`, `act-repealed` and `pending` are `refToInactive`; `misdirected` and `ambiguous` are `wrongReference`. An orphaned regulation takes the kind of the defect beneath it.

### 2a. Timing

Each finding records *when* its target broke (`brokenSince`) against the day the citing words were enacted, following the timing cases of VLRS (docs/PEERS.md). The day the words were enacted is the start of the citing unit's current text version: a later restatement of the provision counts as enacting its words again. For a text taken from a seed (§5), it is the in-force day of the latest „Нов/Изм./Доп. – ДВ, бр. …“ note on the provision, or a „Нов“ note on a unit that holds it; with no such note, the act's promulgation.

| `timing.case` | bg | Meaning |
|---|---|---|
| `ended-after-source` | счупена след приемането | The target broke after the citing words were enacted |
| `born-broken` | родена счупена | The target broke on or before that day: the words were written or restated when the target was already gone |
| `before-coverage` | преди покритието | The cited act starts from a seed that already shows the target gone, and the citing words are older than the seed: the break lies before the history we rebuild |
| `undetermined` | неопределено | One of the two days is unknown |

A born-broken finding is often a drafting slip: the drafter copied or restated a citation without checking it. It is still a defect and keeps its tier. `timing.enacted` gives the day used.

## 3. What is proved, and what is not

**Proved by the Lean 4 kernel, once, for all inputs:**
- the checker agrees with the definitions above (`check_sound`, `check_complete`, `ok_iff_no_defect`);
- verdicts can change only on days when some relevant record starts or ends (`check_stable`);
- the reported breaking day is exact: broken on that day, and not broken on any earlier day since the citing text took effect (`firstBreak_spec`).

**Proved by the kernel, per finding:** for the extracted facts, the checker returns this defect on this day, and the reference first broke on this day. Each finding links to its theorem, and the `#print axioms` audit lists only Lean's three standard axioms.

**Proved by the kernel, for every reference in scope:** its verdict on the data date. References are proved in *verdict lists*, up to 60 at a time: `refs.map (fun r => check corpus r asOf) = [.ok, .ok, .inactive, …]`, and each reference records its theorem and its place in the list (`kernel` in the export). An `ok` entry means, through `ok_of_map`, that on that day no defect of the definitions above holds for the reference and the cited provision has a version in force. Only such a reference is shown as „в ред“ with Lean behind it. References with findings are in the lists too, with their defect, proved a second time. A few references the rule judges defective are *deliberate* (§3a): they are not findings, their kernel verdict is recorded as it is, and they are not shown as in order by Lean. `murtvi certify` refuses an export in which a reference judged defective is neither a finding nor listed as deliberate.

**Out of scope, judged by nothing:** a reference to an act outside the corpus, or to an act as a whole („този закон“). It is neither checked nor counted as in order; the site and the export say „извън обхвата“.

### 3a. Deliberate references to repealed text

Some references cite text that is repealed, voided or not yet in force, and the legislator meant it that way. The rule judges them defective, and the kernel proves that verdict in the verdict lists, but they are **not findings**. Each act lists them under `deliberate` in the export, each with its reference, its defect kind, the rule that keeps it and a reason in Bulgarian and English. The site shows them on the act page and on `/pokritie` as „Умишлени препратки към отменен текст“. They are counted (`coverage.deliberate`, `totals.deliberate`), but never in the findings counts or in the health score.

| `rule` | When |
|---|---|
| `named-repealed` | The text itself calls the cited unit repealed: „по отменения чл. 91“, „на отменената ал. 3“ |
| `transitional-after-break` | A transitional provision (ПР, ПЗР, ПДР) enacted after the cited unit was repealed or voided, to settle the consequences (КСО ПЗР § 4б, ДВ бр. 60/2011, on § 4а, voided by КС Решение № 7/2011) |
| `repealed-together` | The act that repeals the cited unit (or rewrites the unit that held it) amends the citing unit from the same day, or wrote it in the same ДВ issue: the legislator saw the citation and left it |
| `recreated-together` | A voided or repealed unit is created again under its number by an act that also amends the citing article (ГПК чл. 329, ал. 2 → чл. 78а) |
| `moved-together` | Misdirected: the act that gave the cited number its present text (a move, with or without new words) amends the citing unit from the same day: the legislator rewrote the citation with the new numbers in view (ЗЗО чл. 72, ал. 10 → ал. 6, ДВ бр. 98/2015, § 12, т. 18) |
| `predecessor-act` | Citing words older than the cited act name the act of that title then in force, its predecessor, which is not in the corpus (ДОПК ПЗР § 6 → ЗДДС of 1999) |
| `no-overlap` | The citing text ends before the cited unit ever enters into force (КСО чл. 193, ал. 11 → чл. 177б) |

A redirect rule addressed to other acts („Препращането във всички нормативни актове към … се смята за препращане към …“, ЗАНН § 2 ДР) is not a reference of the act at all: the extractor reads no reference in it, so it is in neither list.

### 3b. Denominators

Every act's summary (`coverage` in `index.json` and in the act file) publishes the numbers its findings should be read against, and `totals` sums them:

- `extracted`: references extracted, on any day; `extracted = inScope + outside + wholeAct`;
- `inScope`: citing a unit of an act in the corpus; these are judged by the rule and put in the verdict lists;
- `kernel.checked` (and `totals.checked`): references whose verdict on the data date the kernel has checked;
- `outside`: citing an act outside the corpus; `wholeAct`: citing an act as a whole;
- `steps` and `failedSteps` (`failedAnnexSteps` of them on annexes): amendment steps, and those not applied because they could not be parsed or did not fit the text;
- the findings by tier (`health.findings`), with `signalRanges`: the ranges with a Сигнал member, each range once (§4);
- `deliberate`: the deliberate references (§3a).

`/pokritie` shows them per act and in total.

**Not proved by Lean:** that the facts were read correctly from Държавен вестник. That covers:
- that the parser found the right reference;
- that a phrase like „думите … се заменят“ was applied to the right text;
- that we attributed a citation to the right act.

That is the **reading**, and it is checked by:
1. **Source anchors.** Every fact links to the official ДВ material (URL, sha256 and quoted span), so anyone can verify it in one click.
2. **Consolidation discipline.** Each amendment step checks that the text it changes is actually there. If it is not, the version is marked `partial`, and every finding that depends on it is capped at Вероятно.
3. **Human legal review.** Lawyers confirm or dispute findings through `/pregled`. Reviews are public GitHub issues. We report precision and inter-reviewer agreement (κ) per defect kind.

> **Lean доказва:** при тези факти правилото дава този резултат.
> **Lean не доказва:** че фактите са прочетени вярно. Тях проверяват източниците и човешкият преглед.

## 4. Tiers

| Tier | Mark | Requirements |
|---|---|---|
| **Потвърдено от юрист / Proven** | solid dot | Kernel-checked, **and** two independent lawyers, each checked against a public register, confirmed this finding against ДВ, with no dissent left unsettled (docs/REVIEW-LAWYERS.md). Their check covers what the kernel cannot: that the facts were read right |
| **Вероятно / Probable** | haloed dot | Kernel-checked, but at least one fact is derived by our consolidation, or the kind's precision has not yet met the bar |
| **Сигнал / Signal** | ring | Heuristic, not kernel-checked (e.g. the cited act could not be identified), or a defect strictly inside a range (below). A range member's state is kernel-checked like any finding's; the tier records that the range still works |

No finding is „Потвърдено от юрист“ on the strength of the kernel proof or an AI review alone. Lawyers confirm findings one by one on /za-yuristi; the export applies the rule (`pipeline/src/murtvi/export/lawyerreview.py`). A range member and a finding that rests on an AI-applied step stay where they are, whatever the lawyers say. The blind rounds of review/README.md measure precision per kind and κ; they inform the engine and the methodology, and do not promote findings by themselves.

**Tier × basis.** The tier says how far the *reading* is confirmed; the basis says how the *verdict* is known, following Lexifina's STANDARDS §3. They are recorded apart (`tier`, `basis`):

| `basis` | Meaning | Tiers it can have |
|---|---|---|
| `proved` | The kernel proof is attached (`proof`); set by `murtvi certify` | Доказано, Вероятно, Сигнал (a range member) |
| `mechanical` | Found by a program, not proved (reserved) | Вероятно, Сигнал |
| `reading` | Found by reading, kept only when a second independent reading agrees (reserved) | Вероятно, Сигнал |

Every finding published today is `proved`. A reading is never marked proved.

**Ranges.** A range („чл. 164, ал. 1 – 7“, „букви „а“ – „ж““) is read as every unit between its
endpoints. When a unit strictly inside the range is repealed, voided or missing but another unit
of the same range still works, the defect is a **Сигнал**: the text never names that unit, and a
reader still has somewhere to go. The endpoints, and units listed one by one („чл. 78 и 78а“),
are named in the text and keep their tier.

A range-member signal carries `range`, the key of its range, shared by its members. The headline
counts (home page, act cards, `/komisii`, the digest) count the findings that are not signals, and
state the signals separately, **each range once** (`coverage.signalRanges`), however many of its
members are gone.

## 5. Sources

- **Държавен вестник** (dv.parliament.bg): canonical text of every promulgated act and amendment.
- **Народно събрание** (parliament.bg JSON API): adopted laws and the ДВ issue that published them.
- **Конституционен съд** (constcourt.bg): rulings and their диспозитив.
- **Seed texts**, only for acts older than the ДВ HTML archive (it begins in 2005): the consolidated text published by the public authority responsible for the act, on its own site. ДОПК comes from НАП; НК and ЗНА come from the Ministry of Justice (mjs.bg). Each seed is pinned by sha256 with its publisher and fetch date, and checked against every amendment in the ДВ archive. An act built from a seed is **unknown before the seed's date**: citations of it from earlier days are not checked (#110). Some ministry texts are laid out as APIS exports; their manifests say so.
- **No earliest text** (ЗАНН, #138): the act (ДВ бр. 92/1969) and its amendments up to 1987 are not online at any public institution, and no authority publishes a text of its own. ЗАНН is rebuilt from its amendments alone, from ДВ бр. 94/1990 on. A provision an amendment names but does not rewrite whole is in the act with its words unknown (`partial`, no text); an amendment of its words is logged as not applied. A citation of a provision no amendment names is not checked (unknown, not dangling), and a finding that rests on a provision whose words are unknown is „За проверка“ at most.

Commercial consolidations (lex.bg, APIS, Ciela) are **not fetched from their own services**: their robots.txt and database rights forbid it, and we need an independent reconstruction anyway. Normative texts are free of copyright under ЗАПСП чл. 4, т. 1. Our data is CC0.

### Entry into force

Unless the act says otherwise, it takes effect **three days after promulgation** (ЗНА чл. 40, ал. 1). The three days are counted from the day after the issue date, as terms in days are counted (ЗЗД чл. 60, ал. 1). The act is in force from the following day, so the date is ДВ date + 4: ДВ бр. 27/27.03.2018 → 31.03.2018. A term in months ends on the date of the final month that corresponds to the issue date (ЗЗД чл. 60, ал. 2), and the act is in force the next day: ДВ 26.04.2022 + 3 месеца ends 26.07.2022, in force 27.07.2022. Clauses in the amending act override the default, for the whole act or per §: „от деня на обнародването“, „от 1 януари 2027 г.“, „§ 5 … от …“. This reading follows long-standing official practice. A lawyer's confirmation is tracked in #31.

## 6. Act health

For act *A* on day *d*:

`H(A) = 100 · (1 − Σ_f w(f.kind) · t(f.tier) / refs(A))`, floored at 0.

| | weight |
|---|---|
| `w`: actRepealed, dangling, repealed, voided, orphanDelegation | 1.0 |
| `w`: misdirected, ambiguous | 0.8 |
| `w`: pending, absent | 0.5 |
| `t`: proven / probable / signal | 1.0 / 0.7 / 0.2 |

Labyrinth metrics (reach, depth, rot exposure) are defined in `docs/BLUEPRINT.md` §2.7 and will be published with kernel certificates in a later milestone.

## 7. Corrections

Found an error? Use **„Оспори / потвърди“** on any finding, or `/pregled`. Every review is a public, permanent record. A confirmed error in the reading produces a correction, and also a regression test so the same mistake cannot recur.
