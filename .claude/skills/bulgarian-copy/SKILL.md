---
name: bulgarian-copy
description: Write or edit any Bulgarian text on koigonapisa.bg (apps/web/messages/bg.json, page copy, findings' explanations, emails, README text in Bulgarian). Use before adding or changing a single Bulgarian string. Enforces natural, everyday Bulgarian, minimum text and the project's fixed terms.
---

# Bulgarian copy for koigonapisa.bg

The test for every string is simple: would a Bulgarian write this sentence, unprompted, to a friend
who is a lawyer? If it reads like a translation, rewrite it from the meaning, not from the words.

## 1. Less text

- Each page has one job. Say it in a title of at most 6 words and, if needed, one sentence under it.
- No eyebrow labels above titles ("Данни" over "Изтегляне на данните"). The navigation already says where you are.
- No lists of everything we check, no "how it works" paragraphs on product pages. Method lives on /metodologia, once.
- Numbers speak; do not explain them in a sentence next to them. A number with a short label beats a paragraph.
- Cut every sentence that does not change what the reader does or believes. Then cut again.
- No "(прегледът предстои)", "(всеки диапазон веднъж, отделно)" style asides. If a caveat matters, it gets its own short sentence in the methodology, not a parenthesis in the hero.

## 2. Sound like Bulgarian, not English

Source: Microsoft, Bulgarian Style Guide (bul-bgr-StyleGuide.pdf, via https://aka.ms/bulgarian-styleguide), §2.1–2.2, §4.1, §5.

- Rewrite, don't translate. The guide asks translators to "rewrite just like you're writing the content yourself", and to remove unnecessary content.
- Everyday words over officialese: "помагам", not "оказвам съдействие"; "вижте", not "направете справка с"; "следващ", not "последващ".
- Active voice and present tense. Passive only when the doer is unknown or unimportant.
- Short sentences, one verb each where possible. No chains of verbal nouns ("извършване на проверка на съответствието на…").
- Address the reader in the polite plural, without pronouns where they can be dropped: "Проверете дали…", not "Проверете дали вие…". Avoid "вашия", "вас" when an article does the job: "Компютърът е открит…", not "Вашият компютър е открит…".
- Questions as real questions: "Искате ли да продължите?", never "Продължаване?".
- Sentence case everywhere: only the first word and proper nouns get a capital. Never Title Case.
- Process and state as a verbal noun or reflexive verb: "Зареждане…", "Страницата се зарежда".

## 3. Form

- Buttons and links: polite imperative for actions the reader takes ("Проверете", "Изтеглете", "Вижте всички"); a noun for places ("Актове", "Данни").
- Quotation marks: „…“ (low-high). Never "…" or «…».
- Dash between words: " – " (en dash with spaces). Ranges of numbers: "чл. 3–7" (no spaces).
- Thousands: a space (12 345), decimal comma (99,1). Dates: 15.12.2026 or 15 декември 2026 г.
- Legal citations follow Bulgarian legal usage: "чл. 84а, ал. 4, т. 1", "ДВ, бр. 109 от 2020 г." (or "ДВ, бр. 109/2020" in tables).
- Foreign tech words in Cyrillic and separate: имейл, уеб сайт, онлайн. Keep "Lean 4", "JSON", "API", "SQLite" as they are.

## 4. Fixed terms

Use these and nothing else for the same idea. If a new term is needed, add it here first.

| Idea | Use | Never |
|---|---|---|
| a citation of another provision | препратка | референция, линк (in legal sense) |
| provision | разпоредба (член, алинея, точка when specific) | норма (unless a lawyer quotes it), единица, юнит |
| a reference that leads to nothing valid | неработеща препратка | мъртва препратка, счупена връзка, счупване |
| a reported problem with one reference | проблем (or неработеща препратка) | находка |
| kind: target never existed | няма такава разпоредба | несъществуваща цел |
| kind: target repealed | сочи към отменена разпоредба | отменена цел |
| kind: target renumbered, now another text | сочи към друга разпоредба след преномериране | пренасочена |
| kind: target not yet in force | още не е в сила | |
| kind: struck down by the Constitutional Court | обявена за противоконституционна (КС) | |
| kind: number held by two provisions | двусмислен номер | |
| tier proven | потвърдено от юрист | доказано |
| tier probable | вероятно | |
| tier signal | за проверка | сигнал |
| the Lean 4 check | машинно проверено (Lean 4 named once, in methodology) | ядрото, теорема (outside methodology) |
| Държавен вестник | Държавен вестник; ДВ in citations and tables | |
| consolidated text | консолидиран текст | консолидация (as a thing the reader sees) |
| act | акт (закон, кодекс, правилник when specific) | |

## 5. Before / after

| Before | After |
|---|---|
| Последни счупвания | Последни неработещи препратки |
| Към класацията | Всички актове |
| {deliberate} умишлени препратки, извън броя | (drop from the hero; explain on /metodologia) |
| Проверени от ядрото на Lean 4 · … | Машинно проверени. Данни към {date}. |
| Изтегляне на данните (with eyebrow „Данни“) | Данни |

## 6. Process

1. Write the English meaning first in one line, then write Bulgarian from that meaning.
2. Read the Bulgarian aloud. Anything you would not say, rewrite.
3. Check §4 terms with `grep` across messages/bg.json so one idea has one word site-wide.
4. Count: a page's strings should fit on one screen of bg.json. If not, cut.
5. A native speaker (the project owner) reviews every changed string before it ships; list changed keys with old → new in the PR or issue.
