# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The gated AI step applier (docs/AI-STEPS.md): for a step the engine could not apply, an
AI proposal written from the step's dossier and committed to the repository; a deterministic
gate decides. No API is called anywhere.

* :mod:`.gate` — the checks, versioned (``GATE_VERSION``);
* :mod:`.request` — the step dossier, its content key, the brief for the proposals' authors;
* :mod:`.store` — the proposal store (``data/review/applier/<act>.jsonl``);
* :mod:`.applier` — the engine's hook: stored proposal → gate → applied, or the dossier
  written out;
* :mod:`.dossiers` — dossiers for the authors, and the gate's dry run over the store;
* :mod:`.provenance` — superseded failures and the „За проверка“ cap on AI-written units.
"""
