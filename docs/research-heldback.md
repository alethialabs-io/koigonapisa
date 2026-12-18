# Held-back laws: what blocks them and how to finish the core

Research for M7 (#137), 18.12.2026. The question: how do all 358 laws of the census get published, or
each one that cannot be published get a hard, documented reason? Today 49 acts are curated, 217
automatic, 92 held back (export `export-2026-12-17-50271855037`, `data/export.json`).

Sources read: `docs/SCALE.md`; `index.heldBack` of that export (read on the worker VM, not on the
Mac); `data/bulk/pre2003.json` and `data/bulk/in-force.jsonl` on main and on `scale-heldback-1`;
the failed steps of every held-back and every published automatic act (scale `diagnose` runs
50308340869 and 50308705689 on scale run 50271855037); the unit texts and step logs of the export
(`acts/*.json`, `consolidation/*.json`), so a failed step could be checked against the text it
should have changed on the day it came into force. The diagnose runs of `scale-heldback-1`
(50295309479, 50295522210, on its batch 50293873023, still certifying) show where held-back
round 1 stands. Scripts and the LLM-applier prototype are in `docs/research-heldback/`.

## Summary

- **15 of the 92 are not missing laws: they are census duplicates of renamed laws.** Nine are
  already published under their former title (ЗТР, ЗПКОНПИ, ЗУСЕСИФ, ЗНФО, ЗМСФТ, ЗАИБСА,
  ЗСОМСААМС, ЗАРПТОДМДНСОАПСМП, ЗМДВИПОРНСМГ); six pairs of pre-2003 laws are one law under two
  titles (ЗБДС/ЗБЛД, ЗЧИ/ЗНИ, ЗТТИ/ЗТТСТИ, ЗОДВПГ/ЗОДОВ, ЗМТА/ЗА (арбитраж), ЗСПЗЗ ×2). The
  census of laws in force has **343 distinct laws, not 358**. Four more are renamed laws whose
  HTML base the census did not find because the base material carries the former title (ЗЗДН,
  ЗЗДискр, ЗПИПАОИ, ЗПИИАКОРНФС): they build automatically once matched.
- **9 are promulgated before 1989.** dv.parliament.bg lists issues from бр. 1/1989; no official
  source we may use has their base text. They get a hard reason (or, if you decide so, a partial
  act built from their post-1989 amendments that gives no verdict on the units without text).
- **44 are pre-2003 laws whose PDF cut fails** (24 with amending issues unread, 13 a base cut out
  of order, 4 the УКАЗ not found, 1 a scan, 1 no PDF; plus ЗИОНК, whose base бр. 95/1997 the
  census missed). Their causes are reading problems — quoted articles of an amending law checked
  as the law's own („чл. 18а after чл. 0“), column order, OCR digits, an amendment inside another
  law's ПЗР — not engine problems.
- **18 are built and fail the 10 % bar** (16 pre-2003 cuts, 2 HTML). Round 1 on `scale-heldback-1`
  already brings 9 of them under it (ЗСКИ, ЗЕЗ, ЗСОЛЛДМ, ЗИ, ЗВВ (1998), ЗЗКИ, ЗЗВВХВС at 9.9 %,
  ЗПГРРЛ, ЗВ). Left: annex tables and lists (ЗУЗСО, ЗПК, ЗПСК, ЗДПНЗРБ) and laws whose
  amendments were missed (ЗБЛД, ЗМСМА, ЗОСОИ, ЗВСВГЗГФ, ЗННД).
- **An LLM step applier helps the published acts more than the held-back ones.** Of the 915
  failed steps of published automatic acts about 300 are within its reach (a quote that differs
  from the text by a word or punctuation, an instruction the parser cannot read); of the 796 failed
  steps of the held-back laws most are a unit that is missing because an earlier amendment or
  the annex was never read, which no applier can fix. Prototype: 12 real failing steps, 11
  proposals accepted by a deterministic gate, one wrong proposal refused, one slip caught and
  retried.
- **Plan:** census round, pre-2003 cut round 3, engine round 2 (annex tables), the gated LLM
  applier, a tail round. **Core done: Friday 8.1.2027** (≈ 319 published, ≈ 23 with a hard
  reason, 15 duplicates and 1 repealed law out of the census). Risk buffer to 15.1.2027.

## 1. The 92 held-back laws

Base: **HTML** (ДВ material since 2003), **pre-2003 PDF** (issue PDF on dv.parliament.bg),
**pre-1989** (no issue online), **none** (no promulgation found). Failed steps: as in the export
(annex steps count), with the share on `scale-heldback-1` where its diagnose runs measured it.
Classes: **A** census duplicate, **B** renamed law whose HTML base was not matched, **C** census
found no promulgation, **D** before 1989, **E1–E5** pre-2003 cut, **F** built, over the bar.

| # | law | title | base | failed steps | class | blocking cause |
|---:|---|---|---|---|---|---|
| 1 | ЗАРПОДМ | Закон за административното регулиране на производството на оптични дис… | HTML (exists) | — | A census duplicate | renamed; published as ЗАРПТОДМДНСОАПСМП |
| 2 | ЗБДС | Закон за българските документи за самоличност | pre-2003 PDF | 32 of 315 (10.2 %) | A census duplicate | same law as ЗБЛД (its title since 2009) |
| 3 | ЗМДВИПОРНСМГПП | Закон за мерките и действията по време на извънредното положение, обяв… | none | — | A census duplicate | same law as ЗМДВИПОРНСМГ (published), renamed by ДВ бр. 44/2020 |
| 4 | ЗМСФТРОМУ | Закон за мерките срещу финансирането на тероризма и на разпространение… | HTML (exists) | — | A census duplicate | renamed; published as ЗМСФТ |
| 5 | ЗМТА | Закон за международния търговски арбитраж | pre-1989 | — | A census duplicate | same law as ЗА (Закон за арбитража), the same law renamed |
| 6 | ЗНАООС | Закон за националната акредитация на органи за оценяване на съответств… | HTML (exists) | — | A census duplicate | renamed; published as ЗАИБСА |
| 7 | ЗНФОИСУ | Закон за независимия финансов одит и изразяването на сигурност по усто… | HTML (exists) | — | A census duplicate | renamed; published as ЗНФО |
| 8 | ЗОДВПГ | Закон за отговорността на държавата за вреди, причинени на граждани | pre-1989 | — | A census duplicate | same law as ЗОДОВ (its title since 1993) |
| 9 | ЗОНПИ | Закон за отнемане на незаконно придобитото имущество | HTML (exists) | — | A census duplicate | renamed; published as ЗПКОНПИ |
| 10 | ЗСОМСААМСЗПФ | Закон за съсловните организации на медицинските сестри, акушерките и а… | HTML (exists) | — | A census duplicate | renamed; published as ЗСОМСААМС |
| 11 | ЗСПЗЗ | Закон за собствеността и ползването на земеделските земи | pre-2003 PDF | — | A census duplicate | same law as ЗСПЗЗ (бр. 17/1991); бр. 34/1991 has no УКАЗ for it |
| 12 | ЗТРРЮЛНЦ | Закон за търговския регистър и регистъра на юридическите лица с нестоп… | HTML (exists) | — | A census duplicate | renamed; published as ЗТР |
| 13 | ЗТТИ | Закон за тютюна и тютюневите изделия | pre-2003 PDF | — | A census duplicate | same law as ЗТТСТИ (its current title) |
| 14 | ЗУСЕФСУ | Закон за управление на средствата от Европейските фондове при споделен… | HTML (exists) | — | A census duplicate | renamed; published as ЗУСЕСИФ |
| 15 | ЗЧИ | Закон за чуждестранните инвестиции | pre-2003 PDF | — | A census duplicate | same law as ЗНИ (its title since 1997) |
| 16 | ЗЗДН | Закон за защита от домашното насилие | HTML (exists) | — | B renamed, base not matched | base material carries the former title |
| 17 | ЗЗДискр (ЗЗД) | Закон за защита от дискриминация | HTML (exists) | — | B renamed, base not matched | base material carries the former title |
| 18 | ЗПИИАКОРНФС | Закон за признаване, изпълнение и изпращане на актове за конфискация и… | HTML (exists) | — | B renamed, base not matched | base material carries the former title |
| 19 | ЗПИПАОИ | Закон за признаване, изпълнение и постановяване на актове за обезпечав… | HTML (exists) | — | B renamed, base not matched | base material carries the former title |
| 20 | ЗЗППТ | Закон за защита на потребителите и правилата за търговия | none | — | C census (no promulgation) | probably repealed by the ЗЗП (ДВ бр. 99/2005); census „unconfirmed“; verify against ДВ |
| 21 | ЗИБКПБЗНСОФДКМССАБПФКБПС | Закон за имуществото на Българската комунистическа партия, Българския … | none | — | C census (no promulgation) | 1990 law, census „unconfirmed“; find its 1990 issue (PDF) or its repeal |
| 22 | ЗИОНК | Закон за информация относно необслужвани кредити | none | — | C census (no promulgation) | cited as „(ДВ, бр. 95 от 1997 г.)“ in published acts: base is the PDF of бр. 95/1997 |
| 23 | ЗА (арбитраж) | Закон за арбитража | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 24 | ЗБСППМН | Закон за борба срещу противообществените прояви на малолетните и непъл… | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 25 | ЗГВ | Закон за гражданското въздухоплаване | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 26 | ЗДТ | Закон за държавните такси | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 27 | ЗМВРУБДХ | Закон за Министерството на вътрешните работи и по Указ № 904 за борба … | pre-1989 | — | D pre-1989 | census artifact: Указ № 904 (1963), a decree, not a law |
| 28 | ЗН | Закон за наследството | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 29 | ЗОДОВ | Закон за отговорността на държавата и общините за вреди | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 30 | ЗОСИ | Закон за опазване на селскостопанското имущество | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 31 | КТК | Кодекс за търговското корабоплаване | pre-1989 | — | D pre-1989 | no official text online: dv.parliament.bg lists issues from 1989 |
| 32 | ЗАПСМП | Закон за авторското право и сродните му права | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 5 amending issues before 2003 not read: бр. 63/1994, бр. 28/2000, бр. 77/2002 |
| 33 | ЗАТУРБ | Закон за административно-териториалното устройство на Република Българ… | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 7 amending issues before 2003 not read: бр. 51/1996, бр. 33/1998, бр. 154/1998 |
| 34 | ЗБАН | Закон за Българската академия на науките | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 2 amending issues before 2003 not read: бр. 90/1993, бр. 123/1997 |
| 35 | ЗБЧК | Закон за Българския Червен кръст | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 2 amending issues before 2003 not read: бр. 44/1999 |
| 36 | ЗВСВОНИ | Закон за възстановяване собствеността върху одържавени недвижими имоти | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 8 of 13 amending issues before 2003 not read: бр. 28/1992, бр. 20/1995, бр. 66/1995, бр. 94/1995, бр. 51/1996, |
| 37 | ЗДВ | Закон за „Държавен вестник“ | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 5 amending issues before 2003 not read: бр. 92/1995, бр. 123/1997, бр. 97/2001 |
| 38 | ЗЕДЕУУ | Закон за електронния документ и електронните удостоверителни услуги | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 1 amending issues before 2003 not read: бр. 112/2001 |
| 39 | ЗЖТ | Закон за железопътния транспорт | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 2 amending issues before 2003 not read: бр. 96/2002 |
| 40 | ЗЗБУТ | Закон за здравословни и безопасни условия на труд | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 5 amending issues before 2003 not read: бр. 86/1999, бр. 25/2001, бр. 111/2001 |
| 41 | ЗЗРН | Закон за закрила и развитие накултурата | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 4 amending issues before 2003 not read: бр. 1/2001, бр. 34/2001 |
| 42 | ЗЗХОКТХВТП | Закон за забрана на химическото оръжие и за контрол на токсичните хими… | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 1 amending issues before 2003 not read: бр. 75/2002 |
| 43 | ЗКИР | Закон за кадастъра и имотния регистър | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 2 amending issues before 2003 not read: бр. 99/2002 |
| 44 | ЗКС | Закон за Конституционен съд | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 2 amending issues before 2003 not read: бр. 25/2001, бр. 45/2002 |
| 45 | ЗЛОД | Закон за лова и опазване на дивеча | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 3 amending issues before 2003 not read: бр. 26/2001, бр. 77/2002, бр. 79/2002 |
| 46 | ЗМДТ | Закон за местните данъци и такси | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 12 of 21 amending issues before 2003 not read: бр. 105/1998, бр. 1/1999, бр. 44/1999, бр. 62/1999, бр. 64/1999 |
| 47 | ЗМПВВППРБ | Закон за морските пространства, вътрешните водни пътища и пристанищата… | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 1 amending issues before 2003 not read: бр. 111/2001 |
| 48 | ЗНИ | Закон за насърчаване на инвестициите | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 5 amending issues before 2003 not read: бр. 99/1997, бр. 110/1999 |
| 49 | ЗРТ | Закон за радиото и телевизията | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 7 amending issues before 2003 not read: бр. 60/1999, бр. 96/2001, бр. 112/2001 |
| 50 | ЗС (статистиката) | Закон за статистиката | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 3 amending issues before 2003 not read: бр. 42/2001, бр. 74/2002 |
| 51 | ЗСН | Закон за сдружения за напояване | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 1 of 1 amending issues before 2003 not read: бр. 108/2001 |
| 52 | ЗТТСТИ | Закон за тютюна, тютюневите и свързаните с тях изделия | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 4 of 7 amending issues before 2003 not read: бр. 19/1994, бр. 110/1996, бр. 33/2000, бр. 110/2001 |
| 53 | ЗУКТС | Закон за уреждане на колективните трудови спорове | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 2 of 3 amending issues before 2003 not read: бр. 27/1991, бр. 25/2001 |
| 54 | ЗУПГМЖСВ | Закон за уреждане правата на граждани с многогодишни жилищно-спестовни… | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 6 of 9 amending issues before 2003 not read: бр. 62/1992, бр. 9/1993, бр. 90/1993, бр. 16/1996, бр. 123/1997,  |
| 55 | ЗЧАВ | Закон за чистотата на атмосферния въздух | pre-2003 PDF | — | E1 pre-2003: amending issues unread | 3 of 5 amending issues before 2003 not read: бр. 49/1996, бр. 27/2000, бр. 102/2001 |
| 56 | ВЗ | Валутния закон | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 83/1999: cut not reliable (чл. 8 after чл. 6; чл. 7 after чл. 8; чл. 9 after чл. 7) |
| 57 | ЗАЗ | Закон за арендата в земеделието | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 82/1996: cut not reliable (чл. 6 after чл. 0; чл. 1 after чл. 8; чл. 9 after чл. 5) |
| 58 | ЗБГ | Закон за българското гражданство | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 136/1998: cut not reliable (чл. 8 after чл. 0; чл. 1 after чл. 9; чл. 10 after чл. 7) |
| 59 | ЗБЖИРБ | Закон за българите, живеещи извън Република България | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 30/2000: cut not reliable (чл. 4 after чл. 0; чл. 1 after чл. 5; чл. 6 after чл. 3) |
| 60 | ЗБР | Закон за биологичното разнообразие | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 77/2002: cut not reliable (чл. 26 after чл. 19; чл. 20 after чл. 26; чл. 27 after чл. 25) |
| 61 | ЗГР | Закон за гражданската регистрация | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 67/1999: cut not reliable (§ 13 after § 5; § 6 after § 22) |
| 62 | ЗЛР | Закон за лечебните растения | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 29/2000: cut not reliable (чл. 57 after чл. 55; чл. 56 after чл. 57; чл. 58 after чл. 56) |
| 63 | ЗНАП | Закон за Националната агенция за приходите | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 112/2002: cut not reliable (чл. 4 after чл. 0; чл. 1 after чл. 5; чл. 6 after чл. 3) |
| 64 | ЗОЗЗ | Закон за опазване на земеделските земи | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 35/1996: cut not reliable (чл. 1 after чл. 46; § 8 after § 3; § 4 after § 9) |
| 65 | ЗПЗП | Закон за подпомагане на земеделските производители | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 58/1998: cut not reliable (§ 2 after § 0) |
| 66 | ЗПРПМ | Закон за патентите и регистрацията на полезните модели | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 27/1993: cut not reliable (чл. 10 after чл. 8) |
| 67 | ЗПУ | Закон за пощенските услуги | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 64/2000: cut not reliable (чл. 21 after чл. 19; чл. 100 after чл. 93; чл. 99 after чл. 107) |
| 68 | ЗСММ | Закон за събранията, митингите и манифестациите | pre-2003 PDF | — | E2 pre-2003: base cut fails order checks | base issue бр. 10/1990: cut not reliable (чл. 7 after чл. 5) |
| 69 | ЗЗ (занаятите) | Закон за занаятите | pre-2003 PDF | — | E3 pre-2003: УКАЗ not found | base issue бр. 42/2001: the law's УКАЗ not found among 1 acts |
| 70 | ЗЗДПДПОРДМУ | Закон за задължителното депозиране на печатни и други произведения и з… | pre-2003 PDF | — | E3 pre-2003: УКАЗ not found | base issue бр. 108/2000: the law's УКАЗ not found among 8 acts |
| 71 | ЗСА | Закон за Селскостопанската академия | pre-2003 PDF | — | E3 pre-2003: УКАЗ not found | base issue бр. 113/1999: the law's УКАЗ not found among 12 acts |
| 72 | ЗСПД | Закон за семейни помощи за деца | pre-2003 PDF | — | E3 pre-2003: УКАЗ not found | base issue бр. 32/2002: the law's УКАЗ not found among 1 acts |
| 73 | ЗСПЗЗ | Закон за собствеността и ползването на земеделските земи | pre-2003 PDF | — | E4 pre-2003: scan, OCR | base issue бр. 17/1991: a scan without a text layer |
| 74 | ЗДЛ | Закон за деноминация на лева | pre-2003 PDF | — | E5 pre-2003: no PDF listed | base issue бр. 20/1999: the issue list gives no PDF for it |
| 75 | ЗВ | Закон за водите | pre-2003 PDF | 92 of 1267 (7.3 %) | F engine (build error) | one § outside any zone; on scale-heldback-1: 74 of 1267 (5.8 %) |
| 76 | ЗПГРРЛ | Закон за политическа и гражданска реабилитация на репресирани лица | pre-2003 PDF | 2 of 52 (3.8 %) | F engine (build error) | §§ outside any zone in the PDF cut; on scale-heldback-1: 2 of 52 (3.8 %) |
| 77 | ЗБЛД | Закон за българските лични документи | pre-2003 PDF | 150 of 295 (50.8 %) | F engine (failed steps) | renamed law: 2003–2009 amendments (as ЗБДС) not applied → units missing; scale-heldback-1: not yet measured |
| 78 | ЗВВ (1998) | Закон за ветераните от войните | pre-2003 PDF | 4 of 24 (16.7 %) | F engine (failed steps) | sentence not found; on scale-heldback-1: 1 of 24 (4.2 %) |
| 79 | ЗВСВГЗГФ | Закон за възстановяване собствеността върху горите и земите от горския… | pre-2003 PDF | 10 of 84 (11.9 %) | F engine (failed steps) | 4 history issues unread → units missing; бр. 49/1999 § 13 not parsed; scale-heldback-1: not yet measured |
| 80 | ЗДПНЗРБ | Закон за държавния печат и националното знаме на Република България | pre-2003 PDF | 3 of 7 (42.9 %) | F engine (failed steps) | annex list (3 of 7 steps); on scale-heldback-1: 3 of 7 (42.9 %) |
| 81 | ЗЕЗ | Закон за експортното застраховане | pre-2003 PDF | 15 of 131 (11.5 %) | F engine (failed steps) | renumbering, annex; on scale-heldback-1: 2 of 131 (1.5 %) |
| 82 | ЗЗВВХВС | Закон за защита от вредното въздействие на химичните вещества и смеси | pre-2003 PDF | 137 of 460 (29.8 %) | F engine (failed steps) | units missing (renumbered chapters; §§ trading numbers); on scale-heldback-1: 52 of 526 (9.9 %) |
| 83 | ЗЗКИ | Закон за защита на класифицираната информация | pre-2003 PDF | 42 of 199 (21.1 %) | F engine (failed steps) | annex units missing; quoted text; on scale-heldback-1: 18 of 199 (9.0 %) |
| 84 | ЗИ | Закон за измерванията | pre-2003 PDF | 21 of 100 (21.0 %) | F engine (failed steps) | units missing (chapters renumbered); on scale-heldback-1: 2 of 100 (2 %) |
| 85 | ЗМСМА | Закон за местното самоуправление и местната администрация | pre-2003 PDF | 103 of 525 (19.6 %) | F engine (failed steps) | pre-2003 amending issues unread (бр. 130/1998, 154/1998, 67/1999) → units missing; „unparsed“ in бр. 65/1995; scale-heldback-1: not yet measured |
| 86 | ЗННД | Закон за нотариусите и нотариалната дейност | pre-2003 PDF | 26 of 177 (14.7 %) | F engine (failed steps) | quoted text not found (ministry renamed by a general rule; бр. 18/2003), pre-2003 issue unread; scale-heldback-1: not yet measured |
| 87 | ЗОСОИ | Закон за обезщетяване на собственици на одържавени имоти | pre-2003 PDF | 13 of 65 (20.0 %) | F engine (failed steps) | 4 history issues unread (1998–2001) → units missing; scale-heldback-1: not yet measured |
| 88 | ЗПК | Закон за потребителския кредит | HTML | 13 of 94 (13.8 %) | F engine (failed steps) | annex tables (columns, rows of прил. 2, 3); on scale-heldback-1: 13 of 94 (13.8 %) |
| 89 | ЗПСК | Закон за приватизация и следприватизационен контрол | pre-2003 PDF | 136 of 389 (35.0 %) | F engine (failed steps) | annex list of companies not in the cut (113 of 136); on scale-heldback-1: 134 of 389 (34.4 %) |
| 90 | ЗСКИ | Закон за сделките с компенсаторни инструменти | pre-2003 PDF | 3 of 17 (17.6 %) | F engine (failed steps) | units missing (§ единствен); on scale-heldback-1: 0 of 17 (0 %) |
| 91 | ЗСОЛЛДМ | Закон за съсловните организации на лекарите и на лекарите по дентална … | pre-2003 PDF | 18 of 59 (30.5 %) | F engine (failed steps) | annex (раздели) not in the cut; on scale-heldback-1: 1 of 89 (1.1 %) |
| 92 | ЗУЗСО | Закон за устройството и застрояването на Столичната община | HTML | 70 of 171 (40.9 %) | F engine (failed steps) | annex table (62 of 70 from ДВ бр. 31/2018, § 21: the zones table); on scale-heldback-1: 70 of 171 (40.9 %) |

Per class: A 15, B 4, C 3, D 9, E1 24, E2 13, E3 4, E4 1, E5 1, F 18 (16 failed steps, 2 build
errors). The census marks ЗН, ЗЧИ, ЗОДВПГ, ЗЗППТ, ЗИБКП…, ЗИОНК, ЗПФ and ЗНЦАН „unconfirmed“; ЗН
(Закон за наследството) is certainly in force.

## 2. Causes ranked by laws they unblock

| rank | cause | laws | approach | lane |
|---:|---|---:|---|---|
| 1 | pre-2003 cut fails (E1–E5, + ЗИОНК) | 44 | reading fixes in `bulk.pre2003` / `parse.dvpdf` (§ 3 b) | new: pre-2003 round 3 |
| 2 | engine: failed steps over 10 % (F) | 18 | round 1 (running) clears 9; round 2: annex tables and lists; missed amendments | `scale-heldback-1`, then round 2 |
| 3 | census duplicate of a renamed law (A) | 15 | merge: a former title is a form of the act, never a second act | census round (partly in `scale-heldback-1`, 801e5af) |
| 4 | before 1989 (D) | 9 | hard reason; optionally a partial act from post-1989 amendments | decision |
| 5 | renamed law, base not matched (B) | 4 | look the base up under every former title | census round |
| 6 | no promulgation found (C) | 3 | ЗИОНК: base бр. 95/1997 (cited so in ЗКИ and others); ЗЗППТ: confirm the ЗЗП 2005 repeal; ЗИБКП (1990): find its issue | census round |

### What a failed step really is

Classes of the **796 failed steps of the 17 held-back failed-steps laws** (export, before round 1):

| class | steps |
|---|---:|
| target unit missing (body) | 380 |
| target unit missing (annex) | 184 |
| quoted text not found | 106 |
| annex table rows / columns | 40 |
| instruction not parsed | 32 |
| other (renumbering, already exists, sentence not found, …) | 54 |

They cluster: 360 distinct amending §§, and 30 §§ account for 309 steps (ЗУЗСО бр. 31/2018, § 21
alone 62; ЗПСК бр. 65/2008, § 24, 24). „Target missing“ is almost always a symptom: the unit was
created by an amendment that was never read (ЗБЛД's 2003–2009 amendments went to ЗБДС; ЗМСМА,
ЗОСОИ, ЗВСВГЗГФ each have 3–5 history-note issues of 1998–2001 unresolved), or it lives in an
annex the cut left out (ЗПСК's list of companies, ЗСОЛЛДМ's раздели), or a renumbering failed
before it.

Classes of the **915 failed steps of the 217 published automatic acts**, each checked against the
text of its target on the day it came into force (`docs/research-heldback/analyze.py`):

| class | steps |
|---|---:|
| instruction not parsed (body 135, annex 35) | 170 |
| target unit never in the act (body 88, annex 77) | 165 |
| target exists elsewhere: same number under another parent 33, sub-unit never existed 29, repealed or renumbered before 14 | 77 |
| quoted text: not in the act at all (an earlier step missed, a base error) | 104 |
| quoted text: in another unit or at another date (target or order) | 90 |
| quoted text: one function word more or less in the quote („в левове и чуждестранна валута“ for „в левове и в чуждестранна валута“) | 66 |
| quoted text: other near match in the target (≥ 80 % of its words) | 59 |
| quoted text: in the target that day (engine: occurrence, order of sub-steps) | 15 |
| quoted text: „25 000 до 5 000 000 лв.“ for „25 000 лв. до 5 000 000 лв.“ | 11 |
| quoted text: „19.00 ч.“ for „19,00 ч.“ | 6 |
| quoted text: PDF hyphenation in the quote („лицен-зия“) | 3 |
| other (new text without designator 41, no target 19, no new text 14, numbering clash 9, …) | ~105 |

101 of the 915 (11 %) are **superseded**: a later step that applied replaces or repeals the same
unit or an ancestor, so the current text is right and only the versions in between are not.

## 3. The options

### a. More deterministic engine rules

What another engine round would gain, by evidence:

- **Annex tables and lists as units** (rows, columns, numbered entries of a list annex). Unblocks
  ЗУЗСО (62 of 70 failed steps are rows/columns of the zones table of бр. 31/2018, § 21), ЗПК (9
  of 13: columns of прил. 2 and 3), ЗПСК (113 of 136: the annex list of companies, once the cut
  keeps it — `scale-heldback-1` 3f9af18 now cuts annexes printed after the chair's line) and
  ЗДПНЗРБ (3 of 7). Four laws; also 77 annex steps of published acts.
- **Small text rules** for published acts: a quoted range „A до B лв.“ matching „A лв. до B лв.“
  (11), a decimal point for a comma in a time or number (6), PDF hyphenation inside a quote (3),
  occurrence and order of sub-steps of one instruction (15), a quote that repeats „чл.“ before a
  list item. About 40 steps; no held-back law depends on them.
- **Superseded failures** (101 of 915): if a failed step's unit is later replaced or repealed
  whole, the failure does not reach the current text. Counting such steps apart (the versions in
  between marked partial, „За проверка“ as always) would move laws near the bar; it changes a
  scale rule, so it is a decision, not an engine fix.
- **Renamed laws** in the census (classes A and B; 19 entries) are a census rule, cheap, and the
  largest single gain after the pre-2003 cut.

A further general engine round beyond these gains little for the held-back laws: their failures
are missing input, not unread instructions.

### b. Better PDF reading for pre-2003 issues

The 44 E laws fail on reading, with the problems `pre2003.json` records:

- **Amending acts checked as laws** (most of E1): „чл. 18а after чл. 0“, „чл. 36 after чл. 0“,
  „чл. 47а after чл. 0“ — the articles a ЗИД quotes as new text are checked as if they were its own
  and must run 1, 2, 3. An amending act's own units are §§; quoted articles are text. Skip the
  article order check inside a quotation of an amending act (base cuts keep it). Seen in 12 of
  the 24 E1 laws.
- **„No act amends it“** (8 issues with an empty act list: the issue's УКАЗ blocks were not
  found; others where the amendment sits in another law's ПЗР: ЗКС in бр. 25/2001 and бр.
  45/2002, ЗБАН in бр. 90/1993, ЗЗБУТ in бр. 86/1999). Search the whole issue text for the law's
  name in every case form, with PDF hyphenation and OCR glue undone, near „В Закона за …“ /
  „се правят следните изменения“, and take that § as the amending act.
- **Column order** (E2: „чл. 8 after чл. 6; чл. 7 after чл. 8“, ВЗ, ЗЛР, ЗБР, ЗПУ): read the
  page by blocks from `pdftotext -bbox-layout` and order columns by x before y; try both orders
  and keep the one whose articles run.
- **OCR digits** („чл. 4 after чл. 0; чл. 1 after чл. 5“, ЗАЗ, ЗБГ, ЗБЖИРБ, ЗНАП — a „1“ read as
  a separate line, „Чл. 10.“ split into „Чл. 1“ and „0“): join a lone digit to the article
  number before it when that makes the sequence run.
- **Scans** (ЗСПЗЗ бр. 17/1991, and the issues of 1990–1993 among E1): tesseract with `bul`
  (already on), 400 dpi, page segmentation per column (`--psm 4` on each column crop rather than
  `--psm 3` on the page), and the same order check. The SCALE note on round 2 says the OCR text is
  good; the losses are the УКАЗ finder and the order, not the characters.
- **No PDF** (ЗДЛ, бр. 20/1999): the issue list gives no file. Try the issue's other
  `idFileAtt` entries; if none, a hard reason.

Expected: of 44, about 30 cut; at the historical rate (31 of 44 cut laws cleared the bar in
round 2) about 20 publish at once and most of the rest after engine round 2.

### c. An LLM-assisted step applier, gated

**Where it applies.** Only to a step the engine has already failed, and only to two kinds: an
instruction the parser could not read, and a quote the engine could not find. Not to a missing
target (the input is missing; a model would invent it), not to annex tables, not to a base text.

**What the model returns.** Not text: a list of edits on one unit as it reads on the step's
in-force date, each `{unit, old_span, new_span}`, where `old_span` must be a substring of the
unit's text and `new_span` is built from the instruction's quoted words. For „Създават се т.
35 – 53:“ with unnumbered points it returns the designators. The engine applies the edits through
the same `ActState` path, so unit numbering, parents and renumbering are checked as for any step.

**The gate** (deterministic; `docs/research-heldback/gate.py`), all must hold:

1. the unit is the one the engine resolved from the instruction (the model does not choose it);
2. each `old_span` occurs exactly once (or ≥ 1 when the instruction says „навсякъде“);
3. each `old_span` matches a quote of the instruction (similarity ≥ 0.80, or contains it);
4. every number in `old_span` is a number the instruction quotes (amounts, articles, dates);
5. every word of `new_span` comes from the instruction's quotes or from the replaced span;
6. edits of one instruction do not overlap and are applied at once, not in sequence
   („19.00“ → „20.00“ and „20.00“ → „21.00“ must not chain);
7. the result keeps the unit's closing punctuation, has no „ ,“ / „, .“ / double space, and its
   quotes balance;
8. each new quote of the instruction appears in the result;
9. the act still parses and its numbering checks pass after the step (the engine's own checks).

A refused proposal may be retried once with the gate's reason; then the step stays failed.

**Marking.** The step log gets `"by": "ai"` with the model, the prompt hash and the gate's checks;
every unit version it writes carries `consolidation: "ai"`. A finding whose citing or cited unit
has an AI-applied version on the judged day stays „За проверка“ even if the finer rule is ever
switched on, until a later check confirms it (a ДВ HTML consolidated text, a lawyer, or a later
step that replaces the unit whole). AI never lifts above „Вероятно“; with the cap on, nothing
changes in tiers. For the 10 % bar an AI-applied step counts as applied: that is the point, and
needs your decision.

**Prototype, 12 real failing steps of published acts** (`proposals.json`, `gate-run.txt`).
`ant` is not installed and no API key is on this machine, so the proposals were written by me
(Claude) from the instruction and the unit's text, as the applier's model would, and run through
the gate script:

| # | step | failure | proposal | gate |
|---:|---|---|---|---|
| 1 | ЗКНИП бр. 70/2024, § 23 → чл. 29, ал. 9 | quote lacks a „в“ | delete „ в левове и в чуждестранна валута“ | accept |
| 2 | ЗВД бр. 7/2013, § 121 → чл. 343, ал. 4 | quote lacks „от“ | delete „, или от упълномощени от тях лица“ | accept |
| 3 | ЗПК (2025) бр. 71/2026, § 70 → чл. 38, ал. 2 | „A до B лв.“ for „A лв. до B лв.“ ×2 | two replacements | **refused**: closing dot lost |
| 3b | same, retried | | the dot kept | accept |
| 4 | ИК бр. 39/2016, § 76 → чл. 220, ал. 2 | „19.00“ for „19,00“, two that would chain | two at once | accept |
| 5 | ИК бр. 39/2016, § 76 → чл. 220, ал. 1 | same, „навсякъде“ | all five occurrences | accept (see below) |
| 6 | ЗРКЗГТ бр. 74/2005, § 16 → чл. 23, ал. 2 | the quote names the ministry by a later name | replace the whole phrase | accept |
| 7 | ЗДОИ бр. 82/2023, § 24 → чл. 42, ал. 3 | quote repeats „чл.“ | replace the list | accept |
| 8 | ЗМСФТ бр. 49/2025, § 14 → чл. 8, ал. 5 | unparsed: two deletions after anchor words | one edit | accept |
| 9 | ЗНФО бр. 79/2024, § 77 → чл. 88, ал. 1, т. 3 | unparsed: „абревиаратурата“ (misprint) | replace „ИДЕС“ | accept |
| 10 | ЗЕЕ бр. 21/2021, § 42 → чл. 58, ал. 2 | unparsed: insertion and „предлогът „на“ се заличава“ | one edit | accept |
| 11 | ЗУСЕСИФ бр. 51/2022, § 7 → чл. 5, ал. 1 | unparsed: words „запетаята пред тях и запетаята след тях“ | two edits | accept |
| 12 | ЗДС (1996) бр. 87/2010, § 58 → чл. 85 | the base reads „50 хил. до 150 лв.“, the quote „500 до 1500 лв.“ | a wrong replacement | **refused**: numbers differ, similarity 0.79 |

Read by hand, all 11 accepted results say what the instruction says. Two judgements remain for
a person: № 5 (whether „навсякъде“ also governs the second pair; here the intent is plain) and
№ 6 (the quote's ministry name differs from the text's: the gate accepts it on similarity; a
stricter gate would refuse a differing name). № 12 is the case the gate exists for: a base error
(the 1999 denomination left half-applied) that a model would happily paper over.

**How many it could take.** Of the 915: within reach about 300 (170 unparsed, of which ~110
body steps are plausible; the ~160 quote near-misses; ~30 others such as new text without a
designator). With the gate's refusals, **about 230–270 applied**, leaving ~650; of those, ~35
are better done by the rules in a. Of the 796 held-back steps, within reach about 140 (106
quotes, 32 unparsed): enough for ЗННД (needs 9 fixed; 12 are quotes naming a renamed ministry) and
perhaps ЗОСОИ, not for the laws whose units are missing. **Cost:** one call per failed
instruction (~1,000 calls for every failed step of the corpus, a few million tokens); price to
be checked against the current Claude API price list before the run. It needs an API key as an
Actions secret (or on kz-worker); none exists in this checkout.

### d. Anchors: an official text that resets the law

- **Full re-promulgation.** None of the held-back laws was promulgated anew in full after 2003
  in the ДВ HTML we index (the census would have taken the new promulgation as the base). A
  ЗИД that „изменя се така“ a whole глава or раздел is an anchor for that part: that is the
  superseded rule in a (11 % of the published acts' failures).
- **Renaming laws** are anchors of a kind: ЗБЛД (2009), ЗНФО → ЗНФОИСУ (2025), ЗУСЕСИФ → ЗУСЕФСУ
  (2022), ЗТР → ЗТРРЮЛНЦ (2018), ЗПКОНПИ → ЗОНПИ (2023) — the renaming law names the act's
  history, so the census merge is safe.
- **КС decisions** void units; they reset nothing else. The engine already applies them (ЗНАФ).
- **parliament.bg** carries the texts of laws as passed for the later Народни събрания; it could
  stand in for an unreadable 2001–2002 PDF of an amending law. Not verified (the page needs
  JavaScript); ДВ stays the authority and such a text would be marked as from parliament.bg.

### e. Pre-1989 laws and laws with no promulgation

dv.parliament.bg's issue list starts at бр. 1/1989 (checked by `bulk.pre2003`, 15.12.2026);
parliament.bg and constcourt.bg do not publish the 1949–1988 texts. So ЗН (1949), ЗДТ (1951),
ЗБСППМН (1958), КТК (1970), ЗГВ (1972), ЗОСИ (1974), ЗОДОВ and ЗА/ЗМТА (бр. 60/1988) have no
official base we may use: **hard reason „no official text of the promulgation exists online
(dv.parliament.bg from 1989)“**. What can be built is a partial act: the units their post-1989
amendments write in full (new articles, „се изменя така“), the rest without text; by the scale
rules a partial seed with no text gives no verdict, so such an act would only show history and
let other acts' citations into its rewritten units be judged. ЗМВРУБДХ is a census artifact:
the 1963 Указ № 904 за борба с дребното хулиганство, a decree, cited „по Закона за МВР и по Указ
№ 904 …“; it should leave the list of laws (or be listed as an указ with the same hard reason).

No promulgation found: ЗИОНК's base is ДВ бр. 95/1997 (published acts cite „Закона за информация
относно необслужвани кредити (ДВ, бр. 95 от 1997 г.)“) → into the pre-2003 queue. ЗЗППТ was in
all likelihood repealed by the Закон за защита на потребителите (ДВ бр. 99/2005); confirm in ДВ,
then out of the census. ЗИБКП… (1990): find its 1990 issue; if it was repealed, out; else pre-2003
queue.

## 4. Dated plan

Today Friday 18.12.2026. A round is one to two days including Actions batches; 24–27.12 are
counted as slow days (batches run, little engineering).

| round | dates | lane / branch | unblocks | expected after it |
|---|---|---|---|---|
| R0 held-back round 1 | running → Sat 19.12 | `scale-heldback-1` (other agent) | ЗСКИ, ЗЕЗ, ЗСОЛЛДМ, ЗИ, ЗВВ (1998), ЗЗКИ, ЗЗВВХВС, ЗПГРРЛ, ЗВ (9); ЗБДС merged into ЗБЛД | 275 published |
| R1 census | Mon 21.12 → Tue 22.12 | `scale-census-renamed` | A: 15 duplicates out; B: ЗЗДН, ЗЗДискр, ЗПИПАОИ, ЗПИИАКОРНФС built; C: ЗИОНК to the pre-2003 queue, ЗЗППТ repeal confirmed; ЗМВРУБДХ out | 279 published; census 342 |
| R2 pre-2003 cut, round 3 | Mon 21.12 → Wed 23.12 (parallel to R1: other files) | `scale-pre2003-c` | E: ~30 of 45 cut, ~20 publish | ~299 |
| R3 held-back round 2 | Mon 28.12 → Wed 30.12 | `scale-heldback-2` | annex tables and lists (ЗУЗСО, ЗПК, ЗПСК, ЗДПНЗРБ); the R2 cuts over 10 %; small text rules; superseded steps if decided | ~309 |
| R4 gated LLM applier | built 21.12 → 30.12 on `scale-ai-steps`, run Thu 31.12 → Mon 4.1 | needs a key | ЗННД, ЗОСОИ and R2/R3 laws within a few steps of the bar (~4); ~250 of the 915 published-act failures | ~313 |
| R5 tail | Mon 4.1 → Thu 7.1.2027 | per law | missed amendments of ЗБЛД, ЗМСМА, ЗВСВГЗГФ; the E laws left (second OCR pass, per-issue looks); every remaining law gets its reason in `index.heldBack` | ~319 |
| **core done** | **Fri 8.1.2027** | batch + compare + docs | | **≈ 319 published, ≈ 23 hard reasons** |

End state (of the 358 entries): ≈ 319 published (266 today + ~17 of F, 4 of B, ~32 of E), ≈ 23
with a hard reason (9 pre-1989, ~12 pre-2003 laws whose issues stay unreadable, ЗИБКП…, one F
law if its annex is not modelled in time), 15 duplicates and ЗЗППТ out of the census. Without
the LLM applier R4's ~4 laws need hand fixes to their recipes, about three more days: 13.1.2027.

## 5. Decisions needed

1. **Census:** merge renamed laws (358 → 343 distinct; the published act takes the current
   title), and take ЗМВРУБДХ (Указ № 904) out of the laws? Then „the core“ is 342 laws.
2. **Pre-1989 laws:** hard reason only, or also a partial act from their post-1989 amendments
   (history and citations only, no verdict on text-less units)?
3. **LLM applier:** go ahead with the gate above? It needs an Anthropic API key as an Actions
   secret (none in this checkout; `ant` is not installed). Does an AI-applied step count as
   applied for the 10 % bar (proposed: yes, with the units marked and never above „За проверка“
   until confirmed)?
4. **Superseded failures:** may a failed step whose unit is later replaced or repealed whole stop
   counting toward the 10 % bar (the versions in between marked partial)?
5. **Annex tables:** model table rows and columns as units (proposed), or keep them counting and
   accept that ЗУЗСО and ЗПК stay held back?
6. **parliament.bg** as a stand-in source for an unreadable 2001–2002 amending law, marked as
   such?

## Files

- `docs/research-heldback/analyze.py` — classes the failed steps of an export against the unit
  texts on the step's day (run on kz-worker over the export tarball).
- `docs/research-heldback/gate.py`, `proposals.json`, `gate-run.txt` — the applier's gate and the
  12-step prototype.
- `docs/research-heldback/table.py` — builds the table of § 1 from `index.heldBack`.
