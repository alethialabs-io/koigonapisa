<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: Apache-2.0
-->
# kernel: the Lean 4 verification core

```sh
lake build              # checks every proof
./scripts/guards.sh     # no sorry/admit/native_decide; standard axioms only
```

## What is proved, once, for every corpus, reference and day

| Theorem | Meaning |
|---|---|
| `check_sound` | Every defect `check` reports satisfies the declarative specification `Defect` (`Defects/Spec.lean`). |
| `check_complete` | On a well-formed corpus, every defect the specification admits is reported. Nothing defective is ever `ok`. |
| `check_ok` | `ok` means positively that the cited unit has an in-force record on that day. |
| `ok_iff_no_defect` | `ok` holds exactly when no defect holds. |
| `check_stable` | Verdicts change only on breakpoints, the days on which some relevant interval starts or ends. |
| `firstBreak_spec` | **Blame is exact.** The reported day is broken, and every earlier day since the citing text took effect was not. |
| `firstBreak_none` | If no break is found, there was none. |
| `map_check_member`, `map_check_absent` | A list of references that cite units of one group is judged against that group alone. |
| `ok_of_map` | An `ok` entry of a verdict list means no defect of `Defect` holds for that reference on that day, and the cited unit has a record in force. |
| `defect_of_map` | A defect entry of a verdict list satisfies `Defect`. |

Each finding in `Corpus/` is a ground theorem such as
`check corpus r d = .defect .repealed := by decide`. Through `check_sound` it becomes a
statement about the specification. See `Murtvi/Test/Fixtures.lean` for a worked,
fictional example.

Every other reference in scope is proved in a *verdict list* (`Defects/Refs.lean`):
`refs.map (fun r => check corpus r asOf) = [.ok, .inactive, …]`, at most 60 references of
one citing act that cite units of one group. The list is decided over its group alone, in
`Corpus/<Bucket>R.lean` next to the group's bucket (so it rebuilds only when that bucket, the
citing references or the day change), and restated about the whole corpus in
`Corpus/<Act>Refs<n>.lean`. A reference to an act outside the corpus, or to an act as a
whole, is judged by nothing and gets no theorem.

## Trust boundary

Lean proves that **given the facts**, the rule yields the verdict. It does not prove that
the facts were read correctly from Държавен вестник. That is the pipeline's job: every
fact carries a source anchor (URL, sha256 and offsets), and human reviewers check samples.
Findings say which is which.

## Not yet modelled (next milestones)

- `ambiguous`: two units in force hold the cited number (a numbering clash in ДВ).
- `misdirected`: renumbering silently retargets a citation.
- `ks-partial`: a phrase-level Constitutional Court invalidation.
- `expired-deadline`.
- `cycle`.
- Labyrinth depth certificates.
