# The gated AI step applier

Milestone M7 (#137), decision 3 and 4 of `docs/research-heldback.md` § 5. An amendment step the
deterministic engine cannot apply may be applied from a language model's proposal, but only
when a deterministic gate accepts it. Code: `pipeline/src/murtvi/amend/ai/`. Cache:
`data/ai-steps/`.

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

1. **Build** (`scale.yml` export stages, `MURTVI_AI_STEPS` set to `data/ai-steps`). The engine
   fails a step and asks the applier (`ActState.ai`). The applier builds the step's **request**:
   the instruction, the engine's reading of it, the resolved unit and the texts of it and its
   units on the step's in-force day, and the words this instruction already put in. Its **key**
   is the sha256 of the canonical JSON of those fields with the model id and the prompt's
   version (`request.KEY_FIELDS`; the engine's reason and the day are not part of it). With no
   cache file for the key the step stays failed, its log entry says `ai.outcome: "pending"`, and
   the request is written to `ai-requests-<shard>.jsonl` (artifact `ai-requests`).
2. **Propose** (`scale.yml job=ai from_run=<that run> budget=<USD>`, the only code that calls the
   API). For each request without a cache file: one Messages API call to `claude-opus-5-5`,
   adaptive thinking at effort `high`, a structured output (`{applicable, edits: [{unit, old,
   new}], note}`), the server-side refusal fallback (`fallbacks: "default"`); `stop_reason` is
   checked (a refusal or a cut-off answer is recorded, with no proposal). The gate runs on the
   answer; a refused proposal is asked once more with the gate's reason, in the same
   conversation. Every attempt — the proposal, the model that served it, why it stopped, the
   request id, tokens per attempt (`usage.iterations` when a fallback ran), cost — goes into
   `data/ai-steps/proposals/<key[:2]>/<key>.json`, and the job pushes the new files to the
   branch. A cost cap stops the run before it is passed; `budget=0`, or no `ANTHROPIC_API_KEY`
   secret, is a dry run (counts and an estimate). A request with a file is never asked again.
3. **Build again.** The applier finds the file, runs the gate on the attempts in order, and
   applies the first one it accepts: all edits at once, each unit written marked
   `consolidation: "ai"`. Nothing else in the build depends on the API, so a batch is
   reproducible from the repository alone.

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
`GATE_VERSION`; `python -m murtvi.amend.ai audit` re-runs the current gate on every cached
proposal and lists those whose verdict changed.

## Provenance and what it changes

- **Step log** (`consolidation/<act>.json`, `$defs/StepLogEntry` of the schema): an applied AI
  step has `ok: true`, `by: "ai"` and `ai` (`$defs/AiStep`: outcome, key, model asked and model
  that answered, prompt version and sha256, gate version, the engine's reason, the proposal,
  the gate's checks). A step the applier was asked about and did not apply keeps `ok: false`
  and its `ai` record: `refused` (the gate), `declined` (the model said it cannot be done
  faithfully), `no-answer` (a refusal or a cut-off) or `pending`.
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
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=batch -f from_run=<bulk run>   # requests
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=ai -f from_run=<that scale run> -f budget=40
gh workflow run scale.yml --ref <branch> -f ref=<branch> -f job=batch -f from_run=<bulk run>   # applied
```

The key is the Actions secret `ANTHROPIC_API_KEY` (`gh secret set ANTHROPIC_API_KEY`); it is read
by the SDK from the environment of the `ai` job only and never printed. Prices for the cap are
in `propose.PRICES` (Claude API list price, $4 / $20 per million input / output tokens for
`claude-opus-5-5`); a fallback bills at the fallback model's rates.
