<!--
SPDX-FileCopyrightText: 2026 Alethia Labs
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

Each finding in `Corpus/` is a ground theorem such as
`check corpus r d = .defect .repealed := by decide`. Through `check_sound` it becomes a
statement about the specification. See `Murtvi/Test/Fixtures.lean` for a worked,
fictional example.

## Trust boundary

Lean proves that **given the facts**, the rule yields the verdict. It does not prove that
the facts were read correctly from Държавен вестник. That is the pipeline's job: every
fact carries a source anchor (URL, sha256 and offsets), and human reviewers check samples.
Findings say which is which.

## Not yet modelled (next milestones)

- `misdirected`: renumbering silently retargets a citation.
- `ks-partial`: a phrase-level Constitutional Court invalidation.
- `expired-deadline`.
- `cycle`.
- Labyrinth depth certificates.
