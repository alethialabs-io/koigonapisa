# Home-page film: provenance

The film on the home page (`apps/web/public/film/`), built in code with Remotion 4.0.540 in the
manner of the Alethia films (`Alethia-Labs/film`: same scene grammar, blur-resolve headlines,
hairline panels, grayscale). 1920×1080, 30 fps, 51.5 s, silent.

Every fact on screen is read from `data/export` at render time by `scripts/facts.mjs`, which
writes `src/film.json` (not committed) and the captions `film.bg.vtt`. The only hand-made choices
are the example (finding `sk-chl-130-al-5--r1`, by id) and the fixed words listed at the end.
The script stops the render if that finding disappears from the export, stops being a dead
reference to a repealed provision, or loses its machine-checked proof.

## Scene by scene

Paths are under `data/export/`. `F` is the finding `sk-chl-130-al-5--r1` in `acts/sk.json`
(`.findings[]`); `R` its reference (`.references[]`, same id); `U(x)` the unit with slug `x`
in `.units[]`.

| # | Time | Scene | What it shows | Where it comes from |
|---|---|---|---|---|
| 1 | 0–4.5 s | `Open` | „Къде води законът?“ | The site's own question (`home.eyebrow` in `apps/web/messages/bg.json`) |
| 2 | 4.5–12.5 s | `CitingScene` | Семеен кодекс · чл. 130, ал. 5 | `acts/sk.json` `.summary.title`; `U(chl-130/al-5).label` |
| | | | „За сделките на встъпилия в брак непълнолетен се прилага само ограничението по чл. 6, ал. 4.“ | `U(chl-130/al-5)`, the version in force on `index.json` `.asOf`: `.text` |
| | | | „по чл. 6, ал. 4“ underlined | `R.quote` (found in that text) |
| | | | в сила от 01.10.2009 | that version's `.span.from` |
| 3 | 12.5–20 s | `Follow` | Семеен кодекс · чл. 6, ал. 4 | `U(chl-6/al-4).label` |
| | | | „С встъпването в брак непълнолетният става дееспособен, …“ | `U(chl-6/al-4)`, last `live` version before `F.brokenSince.date`: `.text` |
| | | | в сила от 01.10.2009 | that version's `.span.from` |
| 4 | 20–28.5 s | `Gazette` | Държавен вестник · 22.12.2023 · ДВ, бр. 106 от 2023 г. | `F.brokenSince.cause.dv` (`.number`, `.year`, `.date`) |
| | | | „В чл. 6 ал. 2, 3 и 4 се отменят.“ | `F.anchors[]`, the `dv` anchor whose `.fact` is about `F.tgt`: `.quote` (verbatim from ДВ, `idMat=201987`, sha256 `399418e1…`) |
| | | | § 1 от ЗИД на СК | `F.brokenSince.cause.by.label` |
| | | | отменена от 22.12.2023, text struck through | `F.brokenSince.date`; `U(chl-6/al-4)` is `repealed` on `.asOf` |
| 5 | 28.5–37 s | `DeadEnd` (also the poster) | Мъртва препратка. Сочи към отменена разпоредба. | `F.kind` = `repealed`, `F.tier` ≠ `signal`; words from the copy skill §4 |
| | | | чл. 130, ал. 5 от СК → чл. 6, ал. 4 от СК | `F.src.label`, `F.tgt.label` |
| | | | чл. 130, ал. 5 е в сила към 15.12.2026 | the citing version is `live` on `index.json` `.asOf` |
| | | | машинно проверено | `F.proof.theorem` present: Lean 4 theorem `Corpus.Sk.f_sk_chl_130_al_5__r1`, stating the reference is `.defect .repealed` on the export day and first broke on 22.12.2023; `F.basis` = `proved` |
| 6 | 37–45 s | `Scale` | 103 мъртви препратки | `index.json` `.totals.proven + .totals.probable` (the home page's own headline count) |
| | | | в 22 от 31 акта, one cell per act, filled where it has any | `.acts[]` with `health.findings.proven + probable > 0`; `.totals.acts`; cell text `.acts[].short` |
| | | | 40 582 препратки · данни към 15.12.2026 | `.totals.references`; `.asOf`. Not called „проверени“: the total counts every extracted reference, including those to other acts or to a whole act, which are not machine-checked |
| 7 | 45–51.5 s | `Close` | Проверете всяка препратка. zakon.alethialabs.io | Fixed call; address from `FILM_ADDRESS`: the workflow's `address` input, default `zakon.alethialabs.io` (the live site) until koigonapisa.bg resolves |

The numbers above are those of the export of 15.12.2026; a later render shows the export it is
rendered from, and the commit message names its date.

## Fixed words

Not from the export, all per `.claude/skills/bulgarian-copy/SKILL.md`: „Къде води законът?“,
„в сила от“, „отменена от“, „е в сила към“, „Държавен вестник“, „Мъртва препратка.“,
„Сочи към отменена разпоредба.“, „машинно проверено“, „мъртви препратки“, „в … от … акта“,
„препратки · данни към“, „Проверете всяка препратка.“; in the captions only,
„Препратката води към …:“.

## Sound, fonts, assets

- No voice-over and no music. The Alethia film project has only a synthesised placeholder score
  (`public/score.wav`, from its `scripts/score.mjs`), timed to Film 2's beats; no licensed track,
  so this film is silent and rendered `--muted`.
- Fonts: Geist and Geist Mono (Cyrillic subsets) and Space Grotesk (Latin, the address only),
  SIL OFL 1.1, loaded at render time through `@remotion/google-fonts`.
- No images, footage or AI-generated assets. Everything is drawn in code.

## Render

On GitHub Actions only (`.github/workflows/render-film.yml`, run by hand): it installs this
package on its own (`pnpm install --ignore-workspace`; it is outside the pnpm workspace), runs
`scripts/facts.mjs`, renders `film.mp4` (h264) and `film-poster.jpg` (the `Poster` composition),
writes `film.bg.vtt`, and commits the three to `apps/web/public/film/`. Stills of each beat are
uploaded as the run's artifact. Locally, use `remotion still` only.

## Renders

| Date | Run | Export | Result |
|---|---|---|---|
| 15.12.2026 | [49509335576](https://github.com/alethialabs-io/koigonapisa/actions/runs/49509335576) | 15.12.2026 (103 dead references in 22 of 31 acts) | h264 1920×1080, 51.5 s, CRF 26, 1 736 627 bytes; poster 94 018 bytes |
| 15.12.2026 | [49510811218](https://github.com/alethialabs-io/koigonapisa/actions/runs/49510811218) | 15.12.2026 (same) | „40 582 препратки“ without „проверени“; address zakon.alethialabs.io. h264 1920×1080, 51.5 s, CRF 26, 1 746 366 bytes; poster 94 018 bytes |
