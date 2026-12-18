# The gated AI step applier

Milestone M7 (#137), decisions 3 and 4 of `docs/research-heldback.md` § 5. An amendment step the
deterministic engine cannot apply may be applied from an AI proposal, but only when a
deterministic gate accepts it. **No API is called, anywhere**: proposals are written by Claude
Code from step dossiers, the way the AI review rounds work (`docs/REVIEW-AI.md`), and committed
to the repository. The build reads them and nothing else, so it is reproducible from the
repository alone. Code: `pipeline/src/murtvi/amend/ai/`. Store: `data/review/applier/`.

## What it may touch

Only a step the engine already failed, of an **automatic** act (a curated act is checked by a
person: never), and only two kinds of failure:

- a words instruction (`replace-words`, `delete-words`, `insert-words`, …) whose quoted words
  the engine could not find in the unit it resolved („в левове и чуждестранна валута“ for
  „в левове и в чуждестранна валута“; „19.00 ч.“ for „19,00 ч.“; a ministry's later name);
- an instruction the parser could not read (`unparsed`) that names one unit.

Never: a missing target (the input is missing; a model would invent it), a renumbering,
insertion, replacement or repeal of units, an annex, a heading, a КС ruling, an act-wide change,
an act whose earliest text is unknown, a unit whose words are unknown. The edits change the
words of the resolved unit and of its own units only; they never create, move or number a unit.

## How a step goes

1. **Build** (every `scale.yml` export or batch; `MURTVI_AI_STEPS` points at
   `data/review/applier`). The engine fails a step and asks the applier (`ActState.ai`). The
   applier builds the step's **dossier**: the instruction, its quotes, the engine's reading of
   it and why it failed, the resolved unit and the texts of it and its own units on the step's
   in-force day, the unit above it as context, the words this instruction already put in. Its
   **key** is the sha256 of the canonical JSON of the fields a proposal depends on
   (`request.KEY_FIELDS`: the instruction's label, text and reading, the unit, the texts, the
   words put in). Not the act's slug or the amending law's id: a census may name them afresh
   (ЗВСГЗГФ became ЗВСВГЗГФ between two batches of one bulk run). Quotes, context, the act,
   the engine's reason and the day are for the reader. With no proposal
   in the store for the key the step stays failed (`ai.outcome: "pending"`) and the dossier is
   written out.
2. **Dossiers.** The judge stage gathers them into the artifact `step-dossiers`
   (`step-dossiers.tar.gz`: `BRIEF.md`, `batch-NNN.md` of 25 rendered dossiers, the laws held
   back that proposals could bring under the bar first, `dossiers.jsonl`, `manifest.json`, and
   `check.md`, the gate's dry run over the store). `scale.yml job=step-dossiers
   from_run=<run>` attaches it to the export release as `step-dossiers-<run>.tar.gz`.
3. **Proposals.** Claude Code (the session, and up to six subagents) reads the dossiers and
   follows the brief (`request.BRIEF`, versioned): one JSON line per proposal, appended to
   `data/review/applier/<act>.jsonl` —
   `{"key", "act", "author": "claude-code", "model", "date", "brief", "proposal": {applicable,
   edits: [{unit, old, new}], note}}`. Before it is committed, `python -m murtvi.amend.ai check
   dossiers.jsonl` runs the gate on it exactly as the build will (the dry run); a refused
   proposal may be followed by one corrected line with the same key, or `applicable: false`.
4. **Build again.** The applier finds the lines for the key, runs the gate on them in file
   order, and applies the first one it accepts: all edits at once, each unit written marked
   `consolidation: "ai"`. A dossier whose texts changed (an engine fix, a new base) has a new
   key and is written out again; the old lines stay, unused.

## The gate (`gate.py`, `GATE_VERSION`)

All must hold; the names are the ones a refusal reports.

| check | what it demands |
|---|---|
| `unit` | each edit is on the unit the engine resolved or one of its own units: the model never picks the target |
| `once` | each `old` span occurs exactly once in that scope (with „навсякъде“: at least once, and every unit of the scope that has it is edited) |
| `quote` | each `old` span is the instruction's quoted words: similarity ≥ 0.80, or it holds the quote (and not much more), or the quote holds it for ≥ 60 % of the quote |
| `numbers` | every number in an `old` span is a number the instruction quotes (5 000 000 = 5000000; 19,00 = 19.00) |
| `words` | every word an edit adds (not in its `old` span) is a word of the instruction's quotes |
| `together` | edits do not overlap and none touches words this instruction already put in: one instruction's edits apply at once, never one on another's result |
| `tidy` | the unit keeps its closing punctuation; no new „ ,“, „,,“, „, .“, double space; quotes and brackets stay balanced |
| `quotes-used` | each quoted new text is in the result; each quote of the instruction is the old words, an anchor still there, or in the result |
| `reparse` | each changed unit, read by the engine's payload parser where it stands, reads as the same unit structure as before: no designator put in or taken out, so numbering and the act's structure are what the engine built |

The prototype's 12 real steps (`docs/research-heldback/`) are a test fixture
(`pipeline/tests/fixtures/ai-steps/prototype.json`): 11 accepted, the base error of № 12
refused, № 3 refused for its lost closing dot and accepted as 3b. A change to any check bumps
`GATE_VERSION`; `python -m murtvi.amend.ai check` re-runs the current gate on every stored
proposal against the dossiers of a batch.

## Provenance and what it changes

- **Step log** (`consolidation/<act>.json`, `$defs/StepLogEntry` of the schema): an applied AI
  step has `ok: true`, `by: "ai"` and `ai` (`$defs/AiStep`: outcome, the dossier's key, the
  proposal's author, model, date and brief, the gate's version, the engine's reason, the
  proposal, the gate's checks). A step the applier was asked about and did not apply keeps
  `ok: false` and its `ai` record: `refused` (the gate), `declined` (the author found it cannot
  be done faithfully) or `pending` (no proposal yet).
- **Units**: every version an AI step wrote has `consolidation: "ai"`; later changes of words
  keep the mark, a later step that replaces the unit whole ends it.
- **The 10 % bar**: an accepted AI step counts as applied (`coverage.aiSteps`,
  `heldBack.aiSteps`).
- **Findings**: a finding whose citing or cited unit, or a unit above or below either, was
  written by an AI step is at most „За проверка“, with a sentence saying why; neither the finer
  rule nor the AI review (`docs/REVIEW-AI.md`) ever lifts it.

## Superseded failures

A failed step whose unit (or a unit above it) a later step that applied **replaced whole** („…
се изменя така“) or **repealed** no longer reaches the current text: only the versions in
between are partial, and stay so marked. It stays in the log as failed, with `superseded`
(`$defs/SupersededBy`: the later instruction, its ДВ issue, day and unit), counts in
`coverage.failedSteps` and `coverage.supersededSteps`, and **does not count toward the 10 %
bar** (`heldBack.failedSteps` counts what does). A renumbering of the unit, or of a unit above
or below it, between the two breaks the chain (the later step may name another unit by the same
number). A failed step that names no unit is never superseded.

## Running it

```
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=batch -f from_run=<bulk run>
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=step-dossiers -f from_run=<that run>
# proposals: data/review/applier/<act>.jsonl, checked with
cd pipeline && python -m murtvi.amend.ai check <dossiers.jsonl> --store ../data/review/applier
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=batch -f from_run=<bulk run>
```

## First round (18.12.2026)

Batch of scale run 50317514004 (bulk run 49656831806): **552 step dossiers** (replace-words
297, unparsed 106, delete-words 83, insert-words 66) in 105 acts. Proposals by Claude Code
(the session and six subagents, `claude-opus-5-5`), every one checked with the dry run before
it was committed: **239 accepted by gate v1, 313 declined** by their authors (the quoted words
are not in the text, mostly because an earlier amendment was missed; numbers differ; another
unit; already applied; a deletion „до края“ whose words are not quoted, which the gate cannot
check). On review seven accepted proposals were withdrawn (a declining line after them: not
literal, or a part of the instruction assumed done). A hand check of 20 accepted steps drawn
at random (seed 20261218) found all 20 to do what the instruction says.

Published batch: scale run 50341443231, `export-2026-12-18-50341443231`. The judge counts
227 steps applied from proposals (12 accepted proposals were not reached: an earlier AI step
changed the text a later dossier saw, so its key changed; 22 such new dossiers are pending),
287 declined, and **249 failed steps superseded**. Held back: 92 → 90. **ЗВСГЗГФ** (9 of 84,
10.7 %, needed one step: one AI step and one superseded failure) and **ЗБДС** (superseded
failures) are published; ЗБДС is a census duplicate of ЗБЛД (`docs/research-heldback.md`
class A), which the census round takes out. ЗЗКИ 37 → 33, ЗУЗСО 70 → 67, ЗЗВВХВС 113 → 110,
ЗИ 21 → 20, ЗПСК 135 → 134 failed steps; ЗННД stays (13 dossiers, none faithful on the texts
given). Against main's export (compare run 50359148868): 0 findings new, 0 healed, 1 changed
— ЗЕС чл. 261а, ал. 4, т. 1 → чл. 251г, ал. 5 (misdirected) is „За проверка“ instead of the
AI review's „Вероятно“: a unit it rests on has new words in this batch (AI steps in ЗЕС), so
the review's verdict is no longer lifted until it is read again.

Precision sample of that batch (scale run 50359701797, seed 20261226, pool finer; read by an
AI reader against the ДВ lines, no lawyer; unsettled counts as false): **35 of 40** „Вероятно“
under the finer rule hold (1 false: ЗИСС чл. 13, a renumbering followed through a whole-article
replacement; 4 unsettled: the ДВ text shown is cut off), **12 of 20** „За проверка“ (5 range
members, 2 rebuild or parse faults, 1 unsettled). No false finding rests on an AI-applied step
(the finer pool cannot hold one: those findings are capped). The cap stays as it is.

## On held-back round 1 (19.12.2026)

Rebased on main b513706 (held-back round 1's code, ЗСч). Of the 579 stored keys only 5 dossiers
were new on that base (2 accepted, 3 declined); the 22 left over from batch 50341443231 got
proposals (13 accepted, 9 declined). Published batch: scale run 50374380106,
`export-2026-12-19-50374380106`, as of 19.12.2026: 242 steps applied from proposals, 276
declined, 0 pending, 240 failed steps superseded. **Held back 92 → 81** (round 1's batch alone,
50338893673: 92 → 81; the applier adds no law on top of it, ЗВСГЗГФ being published by round 1
already, and lowers ЗУЗСО 70 → 67 and ЗПСК 134 → 132). 226 automatic and 49 curated acts.
Against main's export (compare run 50391403578): curated acts no finding new, healed or
changed; automatic 7 new (round 1's: 3 into ЗБЛД § 9а ПЗР, 4 into ЗЗВВХВС), the ЗЕС one changed
as above. Precision sample (run 50391414417, seed 20261229): **33 of 40** „Вероятно“ under the
finer rule (5 ЗЕЗ citations of „т. … от Общите принципи по приложение № 2“ read as the
article's points, 1 range member, 1 unsettled), **10 of 20** „За проверка“ (4 ЗЗВВХВС citations
of REACH articles read as its own, 4 range members, 1 parse fault, 1 unsettled). None rests on
an AI-applied step; the new misses are in the laws round 1 published.
