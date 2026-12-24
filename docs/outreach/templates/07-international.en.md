# 07 · Note to the international Lean and legal-tech community (English)

For the Lean Zulip (post in a public stream, no DMs), the Lexifina repositories (a GitHub
discussion or issue only if the repo invites it), the Lean Law Map curator (through their public
GitHub or X only), and legal-informatics groups. Post on or after 10.01.2027, 10:00. Update
figures from `data/export.json`.

---

**Subject:** koigonapisa.bg: every Bulgarian law rebuilt from the State Gazette, each dead reference checked in Lean 4

Hello,

We have released koigonapisa.bg ("Where does the law lead?"), a free tool made by Borislav Borisov in partnership with Alethia Labs. It
rebuilds Bulgarian laws in force, point in time, from the official State Gazette (Държавен
вестник), resolves every cross-reference on every day, and flags the ones that lead to a repealed,
non-existent or unconstitutional provision. Each finding is one theorem, checked by the Lean 4
kernel (no `sorry`, standard axioms only), and every fact links to the gazette text it came from.

One example. Art. 189e(13) of the Road Traffic Act, in force since 1 January 2019, applies
Art. 189(13). The Constitutional Court struck Art. 189(13) down in 2012 (Decision No. 1 of
1 March 2012, State Gazette No. 20/2012). The reference was written six years later.
https://koigonapisa.bg/nahodka/zdvp-chl-189e-al-13--r4

This finding is at tier "Probable": machine-checked and checked against the gazette text, but not
yet confirmed by a lawyer. As of 19 Dec 2026 no finding is lawyer-confirmed; that review is under
way.

Data as of 19 Dec 2026: 340 acts, 151,374 references, 561 probable dead references.

What may interest you:

- Lean proves the rule; the pipeline proves the reading. We keep the two apart on every finding
  (method: https://github.com/alethialabs-io/koigonapisa/blob/main/docs/METHODOLOGY.md).
- Each finding also carries its kind in Lexifina's shared classification (`danglingRef`,
  `refToInactive`, `wrongReference`; STANDARDS.md §2) and a `basis` per §3.
- An MCP server (`https://koigonapisa.bg/mcp`, no key) and a REST API. In our benchmark,
  Claude Opus 5.5 alone got 36% of 174 Bulgarian citations right; with the `check_citation` tool,
  100% (`apps/web/bench/results.md`).
- Code: AGPL-3.0 (site), Apache-2.0 (pipeline, kernel). Data and docs: CC0.

Repo: https://github.com/alethialabs-io/koigonapisa

Comparisons with other jurisdictions, and corrections, are very welcome.

Borislav Borisov, koigonapisa.bg
