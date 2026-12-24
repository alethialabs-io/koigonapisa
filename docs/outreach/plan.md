# Outreach plan: 22.12.2026 – 07.02.2027

Launch: **Sunday 10.01.2027, 10:00** (embargo lift). Site: https://koigonapisa.bg (zakon.alethialabs.io redirects there).

Files:

- [`contacts.csv`](contacts.csv) – who, at which published address, segment, priority, status.
- [`templates/`](templates/README.md) – the messages, the two hooks and the figures.
- `docs/launch/top10-DRAFT.md` – the „Топ 10“ report draft (#66).

## Contacts

`contacts.csv`: 217 rows, compiled 22.12.2026 from each organisation's own site. Columns:
`segment, institution, unit, person, contact, source_url, priority, status, notes`.

| Segment | Rows | Of which A |
|---|---:|---:|
| faculty (9 universities with an accredited Право programme) | 35 | 22 |
| media-national | 58 | 49 |
| media-regional | 23 | 0 |
| parliament (13 committees, НС units, МП, КС, strategy.bg) | 24 | 5 |
| bar (ВАдвС, 27 колегии, other professional bodies) | 34 | 5 |
| ngo | 17 | 7 |
| civic-tech | 6 | 0 |
| legal-tech | 2 | 0 |
| international (Lean, Lexifina, Lean Law Map, rules-as-code) | 14 | 3 |
| archives (the pre-1989 and ДВ бр. 20/1999 letters) | 4 | 3 |

- `person` holds a public professional role only (78 rows), always with the newsroom's or
  institution's published address, or the person's author page.
- 26 rows say „not verified“ in `notes`: the site blocked reading or published no address. Their
  `contact` is the contact page. Check them by hand before sending; the Plovdiv bar (A) is one.
- Many колегии publish an abv.bg or gmail box as their official address on vas.bg; those are kept
  and marked.
- Committee 3621 belongs to the 51st НС; `/komisii` still lists it (#70).
- Priority C: likely defunct or superseded (Legal World, Code for Bulgaria).

## Rules

1. **The owner sends every message.** Nothing is sent, posted or submitted by an agent. An agent
   drafts, updates the figures and `contacts.csv`, and opens the step's checklist in its issue.
2. **Right of reply first.** No message, post or report names an institution's act before the
   right-of-reply letter (`templates/08-right-of-reply.bg.md`) has gone to it: 7 working days
   before for launch material, 10 for the „Топ 10“.
3. **Only findings at „Вероятно“ or better,** each with the sentence that says what the tier means.
   „Топ 10“ items need two lawyer confirmations (#66). Marketing uses only lawyer-confirmed
   findings once we have them (#65).
4. **Figures from `data/export.json` and README.md on main,** re-read the day before each send.
5. **Contacts only from each organisation's own site:** institutional addresses or contact pages,
   no personal phones or home addresses. Update `status` in `contacts.csv` on the day:
   `not contacted` → `contacted DD.MM.YYYY` → `replied DD.MM.YYYY`.

Bulgarian holidays in the window: 24–26.12, 31.12–01.01. Working days before launch: 28–30.12 and
04–08.01.

Owner = the project owner, who decides and sends. Prep = the outreach lane (agent), which drafts
and checks.

## Before the launch

| Date | Step | Template | Who | Gate / done when |
|---|---|---|---|---|
| Tue 22.12 | Drafts, contacts and plan in a draft PR | – | Prep | PR open |
| Wed 23.12 | Read the templates aloud, fix the Bulgarian, fill own name and media phone; approve the A-priority list | all | **Owner** | Templates approved in the PR |
| Mon 28.12 | Right of reply on the two hooks: Комисия по транспорт и съобщения (ЗДвП), Комисия по правни въпроси (СК). Answer by Thu 07.01 | 08 | **Owner** sends; Prep fills the evidence | Sent; logged in `contacts.csv` |
| Mon 28.12 – Wed 30.12 | Warm-up: deans of the A-priority faculties (СУ, ПУ, УНСС, ВТУ, НБУ) and the A-priority NGOs | 03, 06 | **Owner** | Sent; logged |
| Mon 04.01 | Pitch the A-priority anchors and editors, one person per newsroom; offer briefings on 7–8.01 | 02 | **Owner** | Briefing slots booked |
| Mon 04.01 | Warm-up to the B-priority faculties and NGOs; one follow-up to the A ones without a reply | 03, 06 | **Owner** | Sent |
| Tue 05.01 | Bar: ВАдвС and the regional councils, inviting lawyer verifiers. Gate: `/za-yuristi` live; else point to `/pregled` | 04 | **Owner** | Sent |
| Wed 06.01 | Launch check: figures refreshed from `data/export.json`; both hooks live and still „Вероятно“ or better; `/za-yuristi` live; press kit and one-pager on `/za-proekta#press` (#72) | – | Prep checks; **Owner** says go | Checklist in #65 ticked |
| Thu 07.01 – Fri 08.01 | Embargo briefings (15 min each). After each, send the press release under embargo to 10.01, 10:00 | 01 | **Owner** | Each outlet logged |
| Thu 07.01 | Right-of-reply answers due. Quote them with permission; drop or reword a hook if the institution shows it is wrong | – | **Owner** decides; Prep edits | Answers filed in the PR |

## Launch day: Sunday 10.01

| Time | Step | Template | Who |
|---|---|---|---|
| 10:00 | Embargo lifts. Press release to the B-priority and regional press | 01 | **Owner** |
| 10:00 | Posts: Alethia Labs' own channels (short form of 01, one hook, link to the problem) | 01 | **Owner** |
| 10:00 | International note: the Lean Zulip (public stream), Lexifina (only where the repo invites it), the Lean Law Map curator (public GitHub or X) | 07 | **Owner** |
| all day | Answer press questions; log every piece in #65 | – | **Owner**; Prep keeps the log |

## The four weeks after

| Date | Step | Template | Who | Gate / done when |
|---|---|---|---|---|
| Mon 11.01 | Committee letters, all 13 committees on `/komisii`, each with its own count and hook (after the right of reply where the letter names an act) | 05, 08 | **Owner** sends; Prep fills each committee's numbers | First 5 recipients done (#70) |
| Mon 11.01 – Fri 15.01 | Book the guest lectures and student review events with the faculties that answered | 03 | **Owner** | Dates agreed |
| Mon 11.01 – Fri 15.01 | „Топ 10“ refresh: replace the items no longer in the data (see #66), pick from lawyer-reviewed problems | – | Prep | Ten live items |
| Thu 14.01 | Bug Bounty night: venue, date, partners, prizes, rules page (#69); invites to faculties, NGOs, bar, civic-tech | 03, 04, 06 | **Owner** decides; Prep drafts the rules page | Rules page live |
| Mon 18.01 | „Топ 10“: every item with two lawyer confirmations. Right of reply to each institution named, answer within 10 working days (by Fri 29.01) | 08 | **Owner** | All sent; logged in `top10-DRAFT.md` |
| Thu 28.01 (proposed) | **Bug Bounty night in Sofia.** A problem counts only after review | – | **Owner** hosts | Results posted |
| Fri 29.01 | Right-of-reply answers for „Топ 10“ due; add them to the report | – | **Owner** decides; Prep edits | Report final |
| Tue 02.02 – Wed 03.02 | „Топ 10“ embargo briefings with the outlets that covered the launch | 01 (as a model) | **Owner** | Embargo set |
| Thu 04.02 | **Publish „Топ 10“** (#66) | – | **Owner** | Published with the answers |
| after each ДВ issue | Updated list to each committee that asked for it | 05 | **Owner** | Sent |
| Sun 07.02 | Review: who replied, coverage, lawyer reviews gained; update the issues and `contacts.csv` | – | Prep; **Owner** reads | #65 updated |

## What the owner must do, in order

1. **By 23.12:** review and approve the templates and the A-priority contacts in the PR; add his
   name, address and media phone.
2. **28.12:** send the two right-of-reply letters; send the A-priority warm-up letters (28–30.12).
3. **04.01:** send the pitches and book briefings; **05.01:** send the bar letters.
4. **06.01:** say go after the launch check.
5. **07–08.01:** hold the briefings and send the press release under embargo.
6. **10.01:** post at 10:00.
7. **11.01:** send the committee letters. **14.01:** decide venue and date for the Bug Bounty
   night. **18.01:** send the „Топ 10“ right-of-reply letters.
