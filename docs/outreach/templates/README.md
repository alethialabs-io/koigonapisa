# Message templates

Drafts only. The owner sends every message; nothing goes out without his go (`../plan.md`).

| File | For | Hook |
|---|---|---|
| [01-press-release.bg.md](01-press-release.bg.md) | Press release under embargo to 10.01.2027, 10:00 | ЗДвП |
| [02-pitch-editor.bg.md](02-pitch-editor.bg.md) | A short pitch to an anchor or editor | ЗДвП |
| [03-deans.bg.md](03-deans.bg.md) | Deans of law faculties: guest lecture, student review event, seminar material | СК |
| [04-bar.bg.md](04-bar.bg.md) | ВАдвС and the regional bar councils: lawyer verifiers | ЗДвП |
| [05-committees.bg.md](05-committees.bg.md) | Standing committees of the Народно събрание: the per-committee cleanup list (#70) | one from the committee's own list |
| [06-ngo.bg.md](06-ngo.bg.md) | NGO partnership note | СК or ЗДвП |
| [07-international.en.md](07-international.en.md) | International Lean and legal-tech community (English) | ЗДвП |
| [08-right-of-reply.bg.md](08-right-of-reply.bg.md) | Right of reply to an institution before anything names it | the findings that name it |

## The two hooks

Both are live on the site, at tier „Вероятно“, and were checked against the ДВ text on 16.12.2026
(`data/review/ai/zdvp.jsonl`, `data/review/ai/sk.jsonl`, verdict `holds`). Neither is confirmed by a
lawyer yet. No finding on the site is „Потвърдено от юрист“ today (`data/export.json`:
`proven: 0`).

1. **ЗДвП** – [zdvp-chl-189e-al-13--r4](https://zakon.alethialabs.io/nahodka/zdvp-chl-189e-al-13--r4).
   Чл. 189е, ал. 13 (in force from 01.01.2019, ДВ, бр. 105 от 2018 г.) applies „чл. 189, ал. 1 – 3
   и ал. 13 – 16“. Чл. 189, ал. 13 („Не подлежат на обжалване наказателни постановления и
   електронни фишове, с които е наложена глоба до 50 лв. включително.“) was declared
   unconstitutional by Решение № 1 от 1 март 2012 г. по к. д. № 10/2011 (ДВ, бр. 20 от 2012 г.).
   The range endpoint is named in the text, so it keeps its tier (`docs/METHODOLOGY.md`, „Ranges“).
   Lead committee: Транспорт и съобщения (3808).
2. **СК** – [sk-chl-106-al-1-t-1--r7](https://zakon.alethialabs.io/nahodka/sk-chl-106-al-1-t-1--r7).
   Чл. 106, ал. 1, т. 1 (grounds to end an adoption) cites „чл. 82, ал. 1, т. 1“. Since ДВ, бр. 106
   от 2023 г. (§ 6), чл. 82, ал. 1 has a new text without points, so т. 1 no longer exists.
   Lead committee: Правни въпроси (3816).

What „Вероятно“ means, in one sentence for every template: *машинно проверено и сверено с
Държавен вестник, но още непотвърдено от юрист.* (`docs/METHODOLOGY.md` § 4; README.)

## Figures (data as of 19.12.2026, release `export-2026-12-19-50956072191`)

Re-read `data/export.json` and README.md on main the day before sending, and update every number.

| | 49 acts checked by hand | 291 laws built automatically | Together |
|---|---:|---:|---:|
| Acts | 49 | 291 | 340 |
| References | 62 522 | 88 852 | 151 374 |
| „Вероятно“ | 190 (in 38 acts) | 371 (checked against ДВ by AI) | 561 |
| „За проверка“ (not counted) | 106 | 114 | 220 |
| „Потвърдено от юрист“ | 0 | 0 | 0 |

For the 49 acts only: median time broken 7,5 years; 81 broken for over 10 years; the oldest 25,5
years. LLM benchmark (README, `apps/web/bench/results.md`): Claude Opus 5.5 alone answered 36% of
174 citations correctly; with the `check_citation` tool, 100%.

## Before sending any template

- Swap the placeholders `[…]`. The sender's name and address are the owner's.
- The site is on https://zakon.alethialabs.io until koigonapisa.bg is ours. Swap the address if the
  domain is live by then.
- `/za-yuristi` is being built in another lane. Until it is live, point to `/pregled`.
- Check the hook is still on the site and still „Вероятно“ or better. If a lawyer has confirmed it,
  say „потвърдено от юрист“ instead and drop the tier sentence.
- If the message names an institution, the right-of-reply letter (08) must have gone out first.
