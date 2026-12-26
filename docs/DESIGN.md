# Site design system

The rules for koigonapisa.bg (`apps/web`) after the site redo (branch `site-redo`, launch
10.1.2027). They replace the #146 guidelines. Copy rules live in
`.claude/skills/bulgarian-copy/SKILL.md`; the site says „неработеща препратка“, never „мъртва“.

## Sources, and which one wins

1. **Alethia** (`@alethialabs/brand/tokens.css`, the `alethia-design` skill): the colours, the
   type families, the radii, the shadows, the status grammar, the voice. Grayscale only, always.
2. **Geist** (vercel.com/geist): the layout, the density, the spacing and type scale, how the
   components behave (table, multi-select, tabs, command menu, empty state, badges) and the
   interaction quality (hover, focus, keyboard).
3. Where they differ, Alethia wins on anything visual that carries meaning (no hue, ever: Geist's
   coloured badges become dot shapes and mono labels), Geist wins on layout and behaviour.

## Principles

- **Content first.** No hero, no page header, no eyebrow, no lede. A page opens with at most one
  line of title, and then the thing itself: the filters and the list, the figures, the text.
- **The figures speak.** A number with a short label beats a sentence about the number.
- **Headline totals are curated acts only.** A list may show automatic acts (labelled
  „автоматично“); a total that stands for the corpus counts curated acts only. Filters change
  what is listed, never what a figure means.
- **The URL is the state.** Every filter, sort, page and day is in the query string, so a view
  can be linked, bookmarked, cited and opened without JavaScript.
- **One place for each thing.** Method once, on /metodologia. The API once, on /danni.
- **Every page is citable.** Stable URL, a Markdown twin, JSON where it makes sense, and a
  share card.

## Tokens

The brand tokens come from `@alethialabs/brand/tokens.css` (imported in `app/globals.css`); the
app adds a small layer of its own there. Light theme only for launch: the brand keeps dark for the
console and light for docs and dense data, which is what this site is (decision 1).

### Colour (all zero-chroma OKLCH)

| Role (Geist) | Token | Utility | Used for |
|---|---|---|---|
| Background 1 | `--background` (gray-50) | `bg-background` | the page |
| Background 2 / surface | `--surface` (gray-0) | `bg-surface` | inputs, popovers, the palette, panels |
| Hover fill (gray-100) | `--surface-muted` | `bg-surface-muted` | row hover, menu item hover, chips |
| Sunken (gray-100) | `--surface-sunken` | `bg-surface-sunken` | code, Lean source, the cite box |
| Default border (gray-400 in Geist) | `--border` (gray-200) | `border-border` | every hairline |
| Hover/active border | `--border-strong` (gray-300) | `border-border-strong` | inputs on hover, open triggers |
| Faint rule | `--border-faint` (gray-100) | `border-border-faint` | table row rules |
| Primary text (gray-1000) | `--text-primary` | `text-text-primary` | text, figures |
| Secondary text (gray-900) | `--text-secondary` (gray-700) | `text-text-secondary` | labels, meta |
| Tertiary | `--text-tertiary` (gray-625, 4.5:1 on gray-50) | `text-text-tertiary` | counts, ids, dates |
| High-contrast fill (gray-700/800) | `--ink`, `--ink-hover` | `bg-ink` | the one primary button per view, the selected chip count |

### Type

Geist (with Cyrillic) for all UI and text; Geist Mono for figures, ids, citations, ДВ issues,
`kbd`. Space Grotesk has no Cyrillic, so it sets only the Latin „Alethia Labs“ lockup in the
footer (decision 2). Classes in `app/globals.css`, named after Geist's scale:

| Class | Size / line | Weight | Tracking | Geist | Used for |
|---|---|---|---|---|---|
| `t-title` | 20 / 28 | 600 | −0.02em | heading-20 | the one-line page title |
| `t-heading` | 15 / 22 | 600 | −0.01em | heading-16 | a section of a reading page |
| `t-copy` | 15 / 24 | 400 | 0 | copy-16 | running text (provisions, method) |
| `t-body` | 14 / 20 | 400 | 0 | copy-14 | tables, lists, controls |
| `t-label` | 13 / 18 | 400 | 0 | label-13 | filter labels, meta lines, chips |
| `t-meta` | 12 / 16 | 400 | 0 | label-12 | captions, table header |
| `t-figure` | 24 / 28 mono | 500 | −0.02em | — | a figure in a row of figures |
| `t-figure-lg` | 40 / 44 mono | 500 | −0.03em | — | the home figures |

Body is 14 px; reading pages set running text in `t-copy`. Numbers are always `tabular`.

### Space, size, radius, shadow, focus, motion

- **Space**: a 4 px grid (Tailwind's scale). The gaps a page uses: 8 (inside a control row),
  12 (between rows of a list header), 16 (between blocks), 32 (between sections of a reading
  page). The page starts 16 px under the bar (24 px from `md`).
- **Width**: `vx-wrap` (the brand's container). Reading text is capped at 72 ch.
- **Control heights** (Geist small / medium / large): 32 px for filters, chips' row, tabs and
  buttons in a toolbar; 40 px for the home search and a lone primary action; the top bar 48 px.
- **Radius**: the brand's squared controls: 3 px (`rounded-md`) on controls, 4 px
  (`rounded-lg`) on popovers and panels, 6 px (`rounded-xl`) on the palette. Never pills, except
  the 8 px status dots.
- **Shadow**: a whisper. `--shadow-sm` on panels, `--shadow-md` on popovers, the palette and
  menus. Elevation reads from the hairline first.
- **Focus**: every focusable thing shows `:focus-visible` as a 2 px ring of `--ring` at 60 %
  with a 2 px offset (3:1 against the page). Never `outline: none` without a replacement.
- **Motion**: the brand's `--dur-1` (120 ms) and `--ease` for colour and opacity; popovers fade
  in 120 ms; nothing moves under `prefers-reduced-motion`.

### Status, by shape and label, never hue

| Meaning | Mark | Class |
|---|---|---|
| „Потвърдено от юрист“ | solid dot | `mc-dot--proven` |
| „Вероятно“ | haloed dot | `mc-dot--probable` |
| „За проверка“ | ring | `mc-dot--signal` |
| reference does not work | hollow centre | `mc-dot--defect` |
| reference works | small solid, faint | `mc-dot--ok` |

The dot always comes with its word (`TierMark`, `StateMark`). References in running text keep
their underline styles: solid = works, dashed = defective, dotted = „За проверка“. Badges
(„автоматично“, „отменен“, „без първоначалния текст“) are `Badge`: mono 11 px, hairline border,
no fill, sentence case.

## Page anatomy

```
┌ top bar (48 px, sticky) ─ name · Актове Комисии Покритие Проверка Методология Данни · [Търсене ⌘K] ┐
│ [filter] [filter ▾] [filter ▾] [години ▾]                      sort / view, if any       │
│ chip × chip × chip ×  Изчистете всички                         336 акта                   │
│ ─────────────────────────────────────────────────────────────────────────────────────── │
│ table / list / text                                                                      │
│ 1–50 от 336                              ‹ Предишна  1 2 3 … 7  Следваща ›               │
└ footer (one row of links, the lockup) ──────────────────────────────────────────────────┘
```

- No hero, no breadcrumb bar, no section tabs, no eyebrow, no lede, no decorative grid. The home
  page included.
- **The title** is one line: what is listed, or the name of the act, provision or finding. Detail
  pages may let the name wrap on a phone; it is still one `h1` and nothing above it except a
  one-line trail (`ЗЗД / чл. 45`) in `t-label`.
- **No title that repeats the bar.** A list or a tool (Актове, Комисии, Покритие, Проверка,
  Преглед) and a reading page named exactly like its place in the bar (Методология, Данни) keep
  their `h1` for screen readers and search engines only (`sr-only`): the page opens on its
  filters, its tabs or its text. No count beside a title: the chips row says it. A tool's
  instructions go under the tool as one `t-meta` line.
- **The footer stays at the bottom.** The body is a flex column at least `100dvh` high and `main`
  grows, so a short page never lifts the footer mid-screen; `scrollbar-gutter: stable` keeps the
  width the same with and without a scrollbar.
- **Explanations** that a page cannot do without go to the bottom as one `t-meta` line, or to
  /metodologia.

## Navigation

- **Top bar**, 48 px, sticky, translucent with a hairline under it. Left: the name. Then the
  primary places, in this order: **Актове, Комисии, Покритие, Проверка, Методология, Данни**.
  The bar's places: Актове, Комисии, Покритие, Проверка, За юристи, Методология, Данни.
  Right: the search button, „Търсене“ with its `⌘K` hint, which opens the command palette, then
  the profile avatar (`components/account/account-menu.tsx`): a circle, the chosen name's first
  letter when signed in, else an icon. It opens a modal dialog with everything an account does
  (sign in or make one with a passkey, the lawyer link, passkeys, the forum name, sign out,
  delete). No profile page: a link to `#profil` on any page opens the dialog, and /profil and
  /vhod redirect to `/#profil`. Who is signed in comes from `/api/account` after load, so no
  page reads the session cookie and every page stays cacheable.
  The current place is primary text with an underline and `aria-current="page"`.
- On a phone: the name, the search button (icon), the avatar and „Меню“, a disclosure that lists the same
  places plus the footer's. No second row.
- **Command palette** (`components/command-palette.tsx`), ⌘K or Ctrl+K anywhere, `/` when not
  typing. It finds acts by abbreviation or name, goes to a page, opens a finding by its id, and
  offers „Търсене в текстовете“ for the words typed. Keyboard: ↑/↓ move, Enter opens, Esc
  closes and returns focus. Without JavaScript the button is a link to /tarsene.
- **Footer**: one row of secondary links (За проекта, Поправки, Преглед, Подкрепа
  only with `SUPPORT_ENABLED=1`, API, За AI, изходен код, контакт) and the credit „Борислав Борисов в партньорство с“ followed by the Alethia Labs lockup. No columns.
- **„За юристи“** (the lawyer-verification flow) follows „Проверка“ in the bar.

## Patterns

### List page (acts, committees, coverage, search)

1. The `h1`, visually hidden (`ListTitle`); a chosen committee's name is the one shown.
2. **Filter bar**: one wrapping row of 32 px controls. A text field (applies on Enter) and
   **multi-selects** (below). The sort and the view switch sit at the right end.
3. **Chips row**, only when something is set: one chip per chosen value
   („Комисия: Правни въпроси ×“), each a link that removes that value; „Изчистете всички“; and,
   at the right, the result count in words („123 акта“), `aria-live="polite"`.
4. The table, full width, sticky header.
5. Pagination (`Pagination`): „1–50 от 336“ at the left; at the right „‹ Предишна“, the page
   numbers (first, last, the current one and its neighbours, „…“ over two or more) and
   „Следваща ›“; on a phone „стр. 2 от 7“ instead of the numbers. 50 rows a page; page 1 has no
   `str` (`?page=` is read too). Plain links, server-rendered, with `rel="prev"`/`"next"` in the
   head; a later page of the whole list is its own canonical URL, a filtered view's is the bare
   path. Every long list pages this way: /aktove, /komisii, /pokritie (all three views),
   /tarsene, /pregled, the queue on /za-yuristi. No infinite scroll. The API lists page with
   `limit`/`offset` and an RFC 8288 `Link` header.
6. **Empty state**: inside the table's frame, one line („Нищо не съвпада с филтрите.“) and one
   action, „Изчистете филтрите“. No illustration.

### Multi-select (`components/multi-select.tsx`)

Geist's Multi Select, built on `<details>` so it works without JavaScript.

- Trigger: 32 px, the label, and the choice: nothing chosen → the label alone; one → its name;
  more → „Комисия · 3“. Chevron at the right.
- Panel: a list of checkboxes, each row 32 px, the count of matching items in mono at the right
  where it is cheap to know. With more than 8 options, a filter field on top.
- Keyboard: Enter/Space on the trigger opens; ↑/↓ move between rows; Space toggles; Esc closes
  and returns focus to the trigger; Tab leaves. Each row has „само това“ on hover/focus
  (Geist's „Select only“).
- With JavaScript the choice applies when the panel closes (one navigation, not one per tick);
  without, the form's „Покажете“ button submits it.
- OR within one filter, AND across filters.

### Table

- Header: `t-meta`, secondary, sortable columns are links (the sort is in the URL), with
  `aria-sort`. Numbers right-aligned in mono, text left.
- Rows 40 px (`py-2.5`, `px-3`), hairline `border-border-faint` rules, hover fill
  `surface-muted`. The first column stays put when the table scrolls sideways on a phone.
- Unknown is „–“. A zero in a findings column is tertiary.
- A totals row in the footer sums every matching row, not only the page. When the rows mix
  curated and automatic acts, the row says so („Общо, с автоматичните“) and is set in secondary
  text, never as a headline; with only curated acts listed it is plain „Общо“.

### Detail page (act, provision, finding)

1. Trail (`ЗЗД / чл. 45`), then the `h1`.
2. One meta line (`t-label`, items joined by „ · “).
3. A toolbar of 32 px controls: the day (time machine), the views, the share/cite actions.
4. The content: findings, structure, text. Sections get a `t-heading`, never an eyebrow.
5. At the bottom: the formats (JSON, Markdown, share card) in one `t-meta` row.

Every button says what it does („Прочетете текста“, „Копирайте цитата“), and no control appears
twice on a page.

### Act page

- Trail, `h1`, one meta line (kind · status · last amendment), the figures in one inline row
  (figure, then its mark and word), „Машинна проверка“ folded under them.
- **One toolbar row, sticky under the bar from `md`**: „Прочетете текста“ (primary), the day,
  and in-page jumps (Проблеми · Структура · Умишлени · Изменения в ДВ, each with its count).
- **Problems first.** One row per citing provision, kind, tier and cited act
  (`lib/problem.ts` `groupProblems`): 43 points of one law cited from one provision are one row
  („т. 1 … т. 45 · 43 препратки“, the members behind „Покажете всички 43“). The first 12 rows
  show; the rest sit behind „Покажете още n“.
- **Structure**: chapters fold, a chapter with a problem on the day starts open; a provision
  carries one mark for all its problems (the strongest tier, „3 проблема“).
- **Deliberate references** fold behind their heading and count.
- **Amendments**: the latest 6 ДВ issues, newest first, one row each with „Какво промени“ and
  „Текстът към <дата>“; „Всички изменения (n)“ opens /izmenenia.

### Problem page (`/nahodka/<id>`)

The first screen answers everything, with no scrolling on a laptop and little on a phone:

1. Trail (`ППЗПП (2019) / чл. 37, ал. 5`) and the `h1`: the problem in one plain sentence
   (`lib/plain.ts`, with the page's own act dropped from the labels).
2. One line: the tier mark and word, „проверено срещу ДВ“ when the AI check holds, the kind, and
   the ДВ issue since which it does not work.
3. **The words against the target** (`components/problem-compare.tsx`, `lib/problem.ts`
   `problemView`): „Текстът“ (the citing provision with the quoted words marked), „Сочи към“
   (the cited provision: what it says now, or since when it is repealed, voided, pending, or
   that it never existed) and, after a renumbering, „Трябва да сочи към“ (where the text the
   legislator meant sits now, by its lineage). Each label links to its provision.
4. **One primary action**: „Проверете като юрист“ while the problem waits for a lawyer
   („Оспорете или потвърдете“ once it is „Потвърдено от юрист“), then „Копирайте цитата“ and,
   with the forum on, „Обсъдете“.
5. **„Как го знаем“**, folded: the precise explanation, the cited provision's history with its
   ДВ issues, the sources, the machine check in two sentences (the theorem one more click away),
   and the cite box.
6. The lawyers' opinions (an open review is offered there), then the formats row.

### Tabs

For two to four views of one thing (/proveri: цитат / наказателно постановление;
/pokritie: източник / знаменатели / умишлени). Links, so the view is in the URL; 32 px; the
current one underlined; ←/→ move between them. Never a sideways scroll: labels are one or two
words and the row wraps if it must, so every tab shows at 320 px.

### Cite box (finding, provision)

A sunken panel, mono, with a copy button: the reference, the tier, the ДВ issue that broke it
(with its date), the Lean theorem it rests on, the date the finding holds for and the stable URL.
One click copies it as text; the panel also offers BibTeX-free plain text only (lawyers paste it
into letters).

## Time machine

Every act and provision page can be seen as it stood on a chosen day: `?den=ГГГГ-ММ-ДД`. The
control is in the detail toolbar: a date field with the previous/next ДВ issue and „Днес“. The
slim bar at the bottom of the screen stays for stepping issue by issue. Links from those pages
carry the day along.

## Filters and query parameters

Bulgarian transliteration, short, shared across pages. A multi-value parameter is written
comma-separated (`?komisia=pravni,byudzhet`) and is also read repeated (`?komisia=a&komisia=b`,
what a form without JavaScript sends). An old single-value URL is a one-value list, so every
link from before the redo keeps working.

| Parameter | Meaning | Values | Multi | Pages |
|---|---|---|---|---|
| `q` | name of the act (lists) or words (search) | text | – | /aktove, /pokritie, /tarsene |
| `vid` | curation | `kurirani`, `avtomatichni` | yes | /aktove, /pokritie |
| `problemi` | problems by tier | `da` (any), `yurist`, `veroyatno`, `za-proverka`, `ne` | yes | /aktove, /pokritie, /komisii (tiers only) |
| `defekt` | kind of problem | `dangling`, `repealed`, `pending`, `ks-voided`, … (the export's kinds) | yes | /aktove, /komisii |
| `komisia` | committee of the National Assembly | registry id | yes | /aktove, /pokritie, /komisii |
| `tip` | kind of act | `konstitutsiya`, `kodeks`, `zakon`, `pravilnik`, `naredba`, … | yes | /aktove, /pokritie |
| `izvor` | where the base text comes from | `dv`, `seed`, `unknown` | yes | /aktove, /pokritie |
| `akt` | one or more acts | slug | yes | /komisii |
| `ot`, `do` | year range (promulgation for acts; the reference stopped working, for problems) | `ГГГГ` | range | /aktove, /pokritie, /komisii |
| `godina` | one year (before the redo) | `ГГГГ` | read as `ot=do=` | all three |
| `podredba`, `red` | sort column, direction | column id; `asc`, `desc` | – | /aktove |
| `izgled` | view | `izvor`, `znamenateli`, `umishleni` | – | /pokritie |
| `str` | page | 2… | – | lists |
| `den` | the day the law is shown at | `ГГГГ-ММ-ДД` | – | act, provision, finding |

## Pages

| Page | Decision | Notes |
|---|---|---|
| `/` | Kept, rebuilt | Leads with search (acts and texts) and the real figures (curated only); then the most affected acts and the latest problems. The film moves below them. No hero. |
| `/aktove` | Kept, rebuilt | The main list; multi-select filters, chips, count. |
| `/komisii` | Kept, rebuilt | Committees table when nothing is chosen, problems table always; multi-select committee, act, tier, kind, years. |
| `/pokritie` | Kept, rebuilt | The act filters; the three views become tabs. |
| `/akt/<act>` | Kept, rebuilt | Detail pattern; time machine in the toolbar. |
| `/akt/<act>/tekst` | Kept | The reader; one-line title, toolbar. |
| `/akt/<act>/izmenenia`, `…/<issue>`, `…/mezhdu` | Kept | One-line titles. |
| `/akt/<act>/<provision>` | Kept, rebuilt | Detail pattern, cite box, JSON-LD `LegislationObject`. |
| `/nahodka/<id>` | Kept, rebuilt | Detail pattern, cite box, slot for the lawyer's verification. |
| `/tarsene` | Kept, rebuilt | Full-text results; the palette sends here. |
| `/proveri`, `/proveri/np` | Kept | One page with two tabs (citation, decree); each keeps its URL. |
| `/metodologia` | Kept, rebuilt | One-line title, the text, a table of contents at the side from `lg`. |
| `/danni` | Kept, rebuilt | Data, API (`/api/v1`, OpenAPI), MCP, llms.txt, Markdown twins. |
| `/za-proekta` | Kept, absorbs /vklyuchete-se (26.12) | „Как да помогнете“, then `#zadachi`: the line for an agent and the open tasks from GitHub. |
| `/popravki` | Kept | Linked from /metodologia and the footer. |
| `/pregled` | Kept | Community review; linked from each finding. |
| `/vklyuchete-se` | **Merged** into /za-proekta (26.12) | 308 → `/za-proekta#zadachi`. It was reachable only from the footer and repeated /danni (API, MCP, llms.txt) and join.txt (the steps). |
| `/prinos` | **Merged** (into /vklyuchete-se, now /za-proekta) | 308 → `/za-proekta#zadachi`. |
| `/profil`, `/vhod` | **Removed** (26.12): the profile is a dialog in the top bar | 308 → `/#profil`, which opens it. `/za-yuristi/vhod` (КЕП) stays a page. |
| `/podkrepa`, `/podkrepa/blagodarim` | Off (404) unless `SUPPORT_ENABLED=1` | Donations off since 25.12.2026 |
| `/za-ai` | Already a 308 to `/danni#ai` | Moves to the redirect table in `lib/redirects.ts`. |
| `/labirint` | Removed in #146 | Its 308s stay. |

## Redirects

All permanent (308), in `apps/web/proxy.ts` via `lib/redirects.ts`, with tests. `?den=` is
carried along.

| Old URL | New URL |
|---|---|
| `/labirint` | `/aktove` |
| `/labirint?from=<act>` | `/akt/<act>` |
| `/labirint?from=<act>/<provision path>` | `/akt/<act>/<provision path>` |
| `/labirint?from=<finding id>` | `/nahodka/<finding id>` |
| `/prinos` | `/za-proekta#zadachi` |
| `/vklyuchete-se` | `/za-proekta#zadachi` |
| `/profil`, `/vhod` | `/#profil` (opens the profile dialog) |
| `/za-ai` | `/danni#ai` |
| `/komisii#k-<id>` | `/komisii?komisia=<id>` (in the browser: a fragment never reaches the server) |
| `/en/…` | `/…` |

## AI readiness

- `/llms.txt` (short: what the site is, the tiers, the trust boundary, links) and
  `/llms-full.txt` (every finding as Markdown), both built from the export.
- Every page has a Markdown twin: add `.md` to the URL. Act and finding pages also point to their
  JSON (`/api/v1/acts/<act>.json`, `/api/v1/findings/<id>.json`) with `<link rel="alternate">`.
- **JSON-LD** (schema.org): `Legislation` on an act (with its amendments as
  `legislationChanges`), `LegislationObject` on a provision (`isPartOf` the act, with
  `legislationIdentifier` „ЗЗД, чл. 45“), `Claim` on a finding (`about` the provision), `Dataset`
  on /danni, `WebSite` with a `SearchAction` on the home page.
- **REST API** `/api/v1` described by `/api/openapi.json` (OpenAPI 3.1) and documented on
  /danni#api. **MCP** at `/mcp` (streamable HTTP, read only), documented on /danni#mcp.
- **Stable URLs**: `/akt/<act>`, `/akt/<act>/<provision>`, `/nahodka/<id>`, plus `?den=` for a
  day. Renamed acts keep their old slugs through `formerSlugs` (308).
- Fast: the list pages and the act pages are cached at the CDN (`lib/cdn-cache.ts`); the
  palette loads its act list once, lazily, from a small cached route.

## Performance budget

- Total blocking time under 150 ms on the home and act pages (Lighthouse, mobile; was ~300 ms).
- Client JavaScript only where a page is interactive: the multi-select (one small island per
  filter bar), the palette (its code loads on the first ⌘K or click, its act list on first
  open), the day picker and the scrubber. The act page's problems, tree and timeline are server
  components drawn for the chosen day.
- No client-side data that the server could render: lists, figures and tables arrive as HTML.

## Shareability

- `next/og` cards for the site, every act and every finding (`opengraph-image.tsx`), in the
  grayscale system: the figure or the reference large, the tier mark and word, the date, the
  name. 1200 × 630.
- Every page sets its own `og:title`, `og:description` and `og:url` (and `twitter:`), with
  `og:locale` `bg_BG`; nothing inherits the site's.
- Titles: „<what> · koigonapisa.bg“; act „ЗЗД – Закон за задълженията и договорите“; finding
  „ЗЗД, чл. 45 → чл. 12 – вероятно неработеща“. Descriptions are one plain sentence built from
  the data, never the site's tagline.
- Sitemap: an index of parts (web-launch lane, `app/sitemap.xml`).

## The lawyer-verification flow

Landed from its lane (`/za-yuristi`, `components/lawyer/`, `lib/lawyer*.ts`) and restyled here
without touching its logic or server actions.

- **Nav**: „За юристи“ after „Проверка“ in the bar, the phone menu and the palette
  (`lib/nav.ts`).
- **Finding page**: „Проверете като юрист“ is the page's one primary button while the problem
  waits for a lawyer; the open review („Дайте вашето →“) sits with the opinions; the lawyers'
  line follows the buttons once there is one.
  „Потвърдено от юрист“ stays the only tier a lawyer can set; the AI check never sets it.

## Decisions

1. **Light theme only at launch.** The brand reserves dark for the console; a dense legal
   reference reads better light. The tokens support dark, so it can come later.
2. **Geist, not Space Grotesk, for headings.** Space Grotesk has no Cyrillic.
3. **Filters apply when the multi-select closes**, not on every tick: one navigation per choice.
4. **Comma-separated values** in the URLs the site writes; repeated values are read too.
5. **No section tabs** between the three act lists: they are three places in the top bar.
6. **/prinos and /vklyuchete-se merge into /za-proekta#zadachi**: they answer „how do I help“,
   which /za-proekta already asked (26.12: fewer pages to travel).
7. **The film stays**, below the lists on the home page, never autoplaying.
8. **Ministry is still not a filter**: the export has no issuing ministry yet. When it does, it
   joins `komisia` as one „Отговорен орган“ filter.
9. **The not-official notice (#99) moves into the footer**, first line, on every page: a strip
   above the bar on every page was one of the „headers everywhere“.
10. **On a phone the filters fold** behind „Филтри · n“ (a CSS checkbox: it works without
    JavaScript); the name field stays out.
11. **The act page is drawn on the server for its day** (`?den=`): problems, structure tree and
    timeline arrive as HTML and the browser gets no copy of the act; choosing another day asks
    the server again (the CDN caches each day's page). The checkers' copy is sent only by their
    pages. These were the two largest blocking costs.
12. **Committees of an earlier assembly are marked, not hidden** (#192): „(51-во НС)“ after the
    name, listed last, with a badge when chosen. The registry's evidence still names them as the
    lead; hiding them would orphan their acts. `lib/committees.ts` holds the list until the
    registry records each committee's assembly.
13. **Two list endpoints join the API**, `/api/v1/acts` and `/api/v1/findings`, reading the same
    query parameters as the pages, so a filtered URL and its API call match.
