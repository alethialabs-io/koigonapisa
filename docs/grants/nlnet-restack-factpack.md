<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# NLnet Restack (2nd call): fact pack

**Deadline: 3 January 2027, 12:00 CET.** Form: https://nlnet.nl/propose/ (fund: *Restack*). Guide: https://nlnet.nl/restack/guideforapplicants/

> **Blocking: NLnet's Generative AI policy v2.0 (20 Oct 2026)**, https://nlnet.nl/foundation/policies/generativeAI/2.0/
> - Using generative AI to write a proposal is **not allowed**, even disclosed. This includes generating ideas, restructuring, shortening and translation. The only exception is accessibility needs, and then the logs must be submitted.
> - Inside a funded project, generative AI may **not produce artefacts of any kind** (code, design, documentation). Read-only use (e.g. review) is allowed if disclosed. AI costs are not reimbursable.
> - This project's codebase is largely AI-generated, which must be disclosed. Any grant-funded work would have to be written by people.
> - **Apply only if** the proposal is written by people without AI help, **and** the team commits to human-written work for the funded milestones.
>
> **Read first.** NLnet requires the proposal to be written by people, in plain-text English. Undisclosed use of generative AI is likely to lead to rejection (https://nlnet.nl/propose/, https://nlnet.nl/restack/faq/).
>
> This file is **not** a draft answer. It holds the verified facts, numbers and structure for the people writing the proposal. Write the answers yourselves, and answer the two AI questions truthfully (see §6).

## 1. Call facts (verified 2026-12-10)

- **Amount.** First grant €5,000–50,000. Above €50k needs a completed earlier project, and €150k is the maximum per proposal.
- **Payment.** Milestone-based, with nothing up front. Projects run about 12 months. The decision comes 3–5 months after the deadline.
- **Eligibility.** Companies (SME) are eligible. The European dimension is met: Bulgaria is in the EU, and at least 60% of funds must go to people from Horizon-eligible countries.
- **Licences.** Results must be free/open source. Ours are AGPL-3.0, Apache-2.0 and CC0-1.0.
- **Scoring (out of 7; must exceed 5.0).** Technical excellence/feasibility 30%, relevance/impact/strategic potential 40%, cost-effectiveness 30%.
- **Scope.** Covers "alternatives to closed online services with large user bases" and "trust-enhancing technologies". **Generative AI is out of scope.** Present the MCP/API as deterministic, formally checked ground-truth infrastructure, not as an AI product.
- **Fundable.** R&D, formal proofs, documentation, usability, packaging, events that serve the R&D (code sprints). Work done before the grant is not paid.
- **Support services worth asking for.** Accessibility audit (HAN University), security audit, reproducible packaging, licensing/governance help.

## 2. Form fields and limits

| # | Field | Limit | Material in this repo |
|---|---|---|---|
| 1 | Fund | dropdown | Restack |
| 2 | Proposal title | n/a | |
| 3 | Website / repositories | n/a | github.com/alethialabs-io/murtvichlenove |
| 4 | Summary | 1,000 chars | README.md, docs/VISION.md |
| 5 | Requested amount | € | §4 below |
| 6 | Budget breakdown | 4,000 chars | §4 below |
| 7 | Comparison with other efforts | 4,000 chars | §3 below; docs/RESEARCH.md §2–3 |
| 8 | Technical challenges | 4,000 chars | §5 below; docs/BLUEPRINT.md §2–3 |
| 9 | Ecosystem and dependencies | 2,000 chars | §5 below |
| 10 | Experience | 2,000 chars | your team |
| 11 | Other funding | 1,000 chars | none to date (confirm) |
| 12 | Attachments | optional, 50 MB | docs/BLUEPRINT.md, docs/METHODOLOGY.md as PDF |
| 13 | Generative AI used to write the proposal? | Yes/No (+ 8,000 chars if yes) | answer truthfully |
| 14 | Does the codebase contain AI-generated code? | Yes/No + 1,000 chars | **Yes**, see §6 |
| 15–22 | Contact, applicant type (SME), organisation, country (Bulgaria), security token | n/a | Request the token from token-request@nlnet.nl **early** |

## 3. Facts for "comparison with other efforts"

All facts below are from docs/RESEARCH.md, where they are sourced.

- **dg996/dvns-law** (Italy, MIT/CC BY):
  - Lean 4, with 1,658 ground theorems by `decide`.
  - No general soundness theorem.
  - One repeal date per unit; no amendment versions, renumbering or Constitutional Court annulments.
  - Scraper and corpus are not in the repo.
  - CI needs 16 GB of swap.
- **lexifina/bulgaria-law** (CC0): Bulgarian law as git history, about 17.4k acts as promulgated. Only the Constitution has a true version history, and the scrapers are not published.
- **Ansvar Bulgarian-law-mcp** (Apache-2.0): 1,997 as-adopted acts from parliament.bg, with no versions and no ал./т. structure.
- **vlados/lawdiff**: no licence; data from a commercial publisher (APIS).
- **Commercial: lex.bg, Ciela, APIS, Lakorda.** Closed, paywalled or ad-funded. The sites forbid crawling, and their consolidations carry database rights. **No open, point-in-time consolidation of Bulgarian law exists.**

**What only we do** (all in the repo today):
- `check_sound` / `check_complete` / `check_stable` / `firstBreak_spec`, proved once for all inputs.
- Renumbering detection by content lineage.
- Consolidation from the official ДВ amending acts, where a failed precondition marks the version partial instead of applying it silently.
- The pipeline predicts each verdict and the kernel independently confirms it.

## 4. Milestone and budget skeleton (to adjust)

Rates are yours to set. NLnet asks for tasks, effort and rate.

| Milestone | Deliverable (verifiable) | Effort (est.) |
|---|---|---|
| M1 Kernel completeness | ks-partial, expired deadlines and cycles specified and proved sound/complete; per-target restriction lemma; 20-act build ≤ 20 min / 4 GB in CI | |
| M2 20-act corpus | 20 acts consolidated from ДВ and certified; oracle diffs vs official ministry consolidations ≤ 0.5% | |
| M3 Constitutional Court | Диспозитив parser; dated invalidations in the kernel | |
| M4 ДВ watcher | Re-audit after every ДВ issue; public per-issue report and feed | |
| M5 Open statute browser | Point-in-time reader, diff between dates, search; accessibility audit fixes | |
| M6 Penalty-decree checker | Citation chain check on the violation date; verifiable report; privacy by default | |
| M7 Docs, packaging, data releases | Methodology, reproducible builds, versioned CC0 releases | |

**Exclude from the NLnet budget:** marketing, the launch report, the Sofia event (unless it is a code/review sprint), and the B2B Radar.

## 5. Facts for "technical challenges" and "ecosystem"

**Technical challenges:**
1. Parsing Bulgarian amendment idioms into typed edits, with preconditions.
2. Entry into force: per-§ overrides, deferred provisions.
3. Phrase-level Constitutional Court rulings.
4. Lineage across renumbering.
5. Kernel scalability: decide `+kernel`, certificates, per-act modules.
6. The trust boundary: the kernel checks the reasoning, not the reading. Human review is needed, with κ per class.

**Ecosystem:**
- Upstream: the Lean 4 toolchain; official sources (dv.parliament.bg, parliament.bg API, constcourt.bg).
- Users: citizens and small businesses facing fines; administrative lawyers; journalists; MPs.
- Machine users: open data reusers; AI systems through MCP/API.
- Upstream-contribution candidates: Cyrillic subsets in @alethialabs/brand; the dvns-law and lexifina communities.

## 6. AI disclosure: be exact

- **Field 14 (codebase): Yes.** Large parts of the code were written with an AI coding assistant (Claude Code) under human direction. They are verified by:
  - the Lean kernel (proofs are machine-checked);
  - CI guards (no sorry/admit/native_decide; axiom audit);
  - 158 pipeline tests and 66 web tests;
  - manual checks of findings against the official ДВ text.
- **Field 13 (proposal): depends on how you write it.** If you use this fact pack (prepared with AI assistance) or any AI help, answer Yes and describe it.
