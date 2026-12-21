# Site design guidelines

Short rules for koigonapisa.bg (`apps/web`), written for the overhaul in #146. They describe the
look the site already has (Alethia grayscale tokens, Geist, hairline rules, status by shape), not a
new brand. Copy rules live in `.claude/skills/bulgarian-copy/SKILL.md`; the site says
„неработеща препратка“, never „мъртва“.

## Principles

- **The figures speak.** A number with a short label beats a sentence about the number. No
  ledes on working pages; method is explained once, on /metodologia.
- **One job per page.** The title says it in at most six words.
- **Grayscale, status by shape.** Tiers are dots (solid, haloed, ring), references are underline
  styles (solid, dashed, dotted). Never hue.
- **Headline totals are curated acts only.** A list may show automatic acts (labelled
  „автоматично“), but a total that stands for the corpus counts curated acts only. Filters change
  what is listed, never what a figure means.
- **The URL is the state.** Every filter, sort, page and date lives in the query string, so a
  view can be linked, bookmarked and opened without JavaScript.

## Page anatomy

Working pages (lists: /aktove, /komisii, /pokritie, /tarsene) follow one shape, top to bottom:

1. **Section tabs** (lists of acts only): „Актове · По комисии · Покритие“, one row, 13 px. They
   tie the three views of the same acts together and replace the cross-links in the old ledes.
2. **Compact title**: `h1` at 22 px (`text-[22px]`, medium, tight tracking), with the count of
   what is listed beside it in mono, tertiary. No lede, no eyebrow. Page padding `py-8`.
3. **Filters**: one wrapping row of native controls, 36 px high (`h-9`), labels visually hidden
   where the placeholder or the first option names the control. A select applies at once; the
   text field applies on Enter. „Изчистете“ appears only when something is set.
4. **The list**: a table (see below), full container width, sticky header.
5. **Pagination**: „‹ Предишна · стр. 2 от 7 · Следваща ›“, plus the range shown
   („51–100 от 336“). 50 rows a page. Page 1 has no `str` parameter.

Reading pages (an act, a provision, a finding) keep their own shape: breadcrumb, title up to
`--text-display-sm`, one meta line, then the figures in a single row of mono 28 px numbers. The
home page is the only page with a large hero.

## Header and navigation

- Header: 56 px (`h-14`), sticky, translucent, the name on the left. Desktop shows the primary
  links and a search field; phones show the links in a wrapping row under the name.
- **Primary navigation** (six, in this order): Актове, Проверка, Търсене (field on desktop),
  Методология, Данни, За проекта. The current section is marked (primary text colour and an
  underline), with `aria-current="page"`.
  - „Актове“ is the entry to the three act lists (section tabs above).
  - „Проверка“ (/proveri) is the citation checker, which until now was only on the home page.
- **Footer**: everything else, in two columns: По комисии, Покритие, Поправки, Преглед,
  Включете се, Принос, Подкрепа, За AI, source code.

## Density

- Body 15 px; tables 14 px; meta and captions 12.5–13 px; figures in Geist Mono with tabular
  numerals.
- Table rows `py-2.5`, cell padding `px-3`, hairline row rules (`border-border-faint`), the header
  rule `border-border`. Numbers right-aligned, text left.
- Vertical rhythm on working pages: 16–24 px between title, filters and list; 40–56 px between
  sections of a reading page.
- Wide tables scroll sideways inside their own box; the first column stays put on phones.

## Tables or cards

- **Tables** for anything with more than one comparable number per row (acts, coverage,
  denominators, a committee's problems). Sortable columns are header links, so sorting is in the
  URL too.
- **Lists** (`ol` with hairline rules) for items that are read, not compared: search hits,
  deliberate references, latest problems.
- **Panels** (`mc-panel`) only for one interactive tool on a page (the checker, the decree check).
  No card grids.

## Time machine

Every act and provision page can be seen as it stood on a chosen day: `?den=ГГГГ-ММ-ДД`. The
control is first class: a „Към дата“ date field with the previous/next ДВ issue and „Днес“ sits
under the act's title, and the slim bar at the bottom of the screen stays for stepping issue by
issue. Links from those pages (text, provisions) carry the day along.

## Page decisions (#146)

| Page | Decision | Why |
|---|---|---|
| /aktove | Kept; paginated, filtered (curation, problems by tier, committee, year of promulgation, name), sortable by URL; header removed | The main list; 336 acts no longer fit one page (750 KB, slow) |
| /komisii | Kept; one paginated table of problems, filtered by committee, act, tier and year the reference stopped working. Unfiltered, a short table of the committees with their figures leads; once a committee is chosen, its copy and digest buttons take its place | Thirteen long sections made one 540 KB page; a committee is a filter, not a section |
| /pokritie | Kept; the per-act tables (source, denominators, deliberate references) are one paginated view each, switched by `izgled`, sharing the act filters; held-back acts and the queue stay below | 2 MB page; the same act filters apply |
| /tarsene | Kept, purpose made clear: full-text search in the texts of the laws, reached from the search field in the header. The name filter on /aktove finds acts; /tarsene finds words in provisions, and /aktove offers it when a name filter is set | The two answer different questions; folding full text into the act filter would hide it again |
| /labirint | **Removed**, 308 to the nearest page that answers the same question (below) | The graph did not answer „where does this lead“ better than the act, provision and finding pages, cost 900 KB per load, and visitors did not get it working |
| /akt/… | Kept; the time machine is back as a control under the title; the link to the labyrinth is gone | |
| Everything else | Unchanged | |

Ministry is not a filter yet: the export carries no issuing ministry for an act. Once the
registry has it (pipeline lane), it joins the committee filter as one „Отговорен орган“ control.

## Redirects

All permanent (308), in `apps/web/proxy.ts` via `lib/redirects.ts`, with tests.

| Old URL | New URL |
|---|---|
| `/labirint` | `/aktove` |
| `/labirint?from=<act>` | `/akt/<act>` |
| `/labirint?from=<act>/<provision path>` | `/akt/<act>/<provision path>` |
| `/labirint?from=<finding id>` | `/nahodka/<finding id>` |
| `/komisii#k-<id>` | `/komisii?komisia=<id>` (in the browser: a fragment never reaches the server) |

`?den=` is carried along by every redirect.

## Query parameters

Bulgarian transliteration, short, shared across pages:

| Parameter | Meaning | Values |
|---|---|---|
| `q` | name of the act (lists) or words (search) | text |
| `vid` | curation | `kurirani`, `avtomatichni` |
| `problemi` | problems | `da` (any), `veroyatno`, `za-proverka`, `yurist`, `ne` |
| `komisia` | committee of the National Assembly | registry id |
| `akt` | one act (/komisii) | slug |
| `godina` | year (of promulgation for acts; the reference stopped working, for problems) | `ГГГГ` |
| `podredba`, `red` | sort column, direction | column id; `asc`, `desc` |
| `izgled` | view (/pokritie) | `izvor`, `znamenateli`, `umishleni` |
| `str` | page | 2… |
| `den` | the day the law is shown at | `ГГГГ-ММ-ДД` |
