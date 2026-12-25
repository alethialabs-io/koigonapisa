<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Contributing

Thank you. The most valuable contributions, in order:

1. **A wrong finding or a wrong text.** [Report it](../../issues/new?template=wrong-finding.yml)
   with the ДВ issue that shows the error. Every confirmed error gets a public entry in
   [`data/registry/corrections.json`](data/registry/corrections.json) (shown on `/popravki`) and
   a regression test.
2. **Legal review.** If you are a lawyer, read a finding and say whether you agree; see the
   `needs-lawyer` label.
3. **A new act.** [Request it](../../issues/new?template=new-act.yml) or add it (below).
4. **Code.** Issues labelled `good first issue` or `p1`.

## Rules the project keeps

- **Official sources only.** These are the Държавен вестник (dv.parliament.bg), parliament.bg,
  constcourt.bg, and ministry or agency sites for their own acts. Never use lex.bg, Ciela, APIS,
  pravo.bg or another commercial database. A seed text whose origin is commercial is allowed only
  as a last resort. It is then labelled as such in the recipe and on the site, as ЗАНН is.
- **Every fact traces back to a fetched document.** Fetches are cached and hashed in
  `data/manifests/`. Do not hand-edit `data/export/`; it is generated.
- **Lean proves the rule, the pipeline proves the reading.** A finding never claims more than the
  kernel checked; the trust-boundary sentence says which is which.
- **No `sorry`, `admit` or `native_decide`** in `kernel/`, and only the standard axioms.
- **REUSE.** Every new file carries an SPDX header (`reuse lint` must pass). Licenses by
  path are in the README.

## Setup

```sh
pnpm install                      # web (Node 24, pnpm)
cd pipeline && uv sync            # pipeline (Python 3.13, uv)
make help                         # the common tasks
```

The site runs on `http://localhost:3020` (`make web`) and reads `data/export/`.

## Light and heavy work

Run these locally:
- the unit tests (`make test`)
- linters (`pnpm --filter web lint`, `cd pipeline && uv run ruff check && uv run mypy`)
- the dev server
- `murtvi export` for an act or two

### Heavy jobs

Lean certification, production builds and Lighthouse use many cores and gigabytes of memory.
**Run them on GitHub Actions, not on your machine.** The `heavy` workflow does it:

```sh
make certify-remote   # certify data/export, then push the certified export back to your branch
make web-remote       # next build, then Lighthouse (mobile) scores in the run summary
gh run watch          # follow it
```

Or start it from Actions → heavy → Run workflow, choosing your branch and `certify`, `web`,
`pipeline` or `all`. A data release (`data-v*` tag) is published only if the kernel re-certifies
the export byte for byte (`release-data.yml`). Its dry run is Actions → release-data → Run workflow.

## Adding an act

1. Add the act to `data/registry/acts.yaml`: slug, title, genitive, short name.
2. Write its recipe in `data/registry/consolidation.yaml`:
   - the base text (the ДВ material of the original act, or a pinned official seed);
   - every amending ДВ material (`murtvi discover <slug>` finds them from the history note);
   - Constitutional Court rulings;
   - the evidence that the list is complete.
3. Run `make export ACTS=<slug>` and read every op that was not applied, and every finding,
   against the ДВ text. A finding that is the parser's mistake is a bug: fix the extractor, with
   a test.
4. Add the lead committee in `data/registry/committees.json`, with the parliament.bg bill as
   evidence.
5. Push to a branch and run `make certify-remote`, then open a pull request.

## Commits and pull requests

- Write a short imperative subject with its area (`blast: …`, `corpus: …`, `web: …`), and give
  the issue as `Refs #n` or `Closes #n`.
- Keep a pull request to one change, with its tests; CI (`web`, `pipeline`, `kernel`, `reuse`)
  must pass.
- Data changes (`data/export`) come from the pipeline and are certified on Actions. Do not edit
  them by hand.

## Conduct

Be precise and kind. Criticise readings, not people. Maintainers may remove anything that is
not.
