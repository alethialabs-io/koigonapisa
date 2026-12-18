# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""The gated AI step applier (docs/AI-STEPS.md): a model proposes the edit for a step the
engine could not apply, a deterministic gate decides, every proposal is cached by content.

* :mod:`.gate` — the checks, versioned (``GATE_VERSION``);
* :mod:`.request` — what the model is shown, the content key, the prompt;
* :mod:`.store` — the proposal cache (``data/ai-steps``);
* :mod:`.applier` — the engine's hook: cached proposal → gate → applied, or the request
  recorded for the next propose run;
* :mod:`.propose` — the only code that calls the API (Actions, ``scale.yml`` ``job=ai``);
* :mod:`.provenance` — superseded failures and the „За проверка“ cap on AI-written units.
"""
