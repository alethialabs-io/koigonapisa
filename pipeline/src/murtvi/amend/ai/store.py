# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The proposal store: committed JSON lines, one file per act (docs/AI-STEPS.md).

``data/review/applier/<act>.jsonl`` holds the proposals written for the step dossiers, one
per line, each keyed by its dossier's content hash::

    {"key": "<sha256>", "act": "zpk", "author": "claude-code", "model": "claude-opus-5-5",
     "date": "2026-12-19", "brief": "1", "proposal": {"applicable": true,
     "edits": [{"unit": "chl-38/al-2", "old": "…", "new": "…"}], "note": "…"}}

Several lines with one key are attempts, in file order (a second one after the gate refused
the first). The store is the cache: a build reads it and nothing else, so it is
reproducible from the repository alone and never calls an API.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

#: Where the applier reads proposals (off when unset): ``scale.yml`` points it at the
#: checkout's ``data/review/applier``.
ENV_STORE = "MURTVI_AI_STEPS"
#: Where the applier appends the dossiers of failed steps it found no proposal for.
ENV_REQUESTS = "MURTVI_AI_REQUESTS"

#: The fields a proposal line must have
LINE_FIELDS = ("key", "act", "author", "model", "date", "brief", "proposal")


class ProposalStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._by_key: dict[str, list[dict[str, Any]]] | None = None

    def _load(self) -> dict[str, list[dict[str, Any]]]:
        if self._by_key is None:
            by: dict[str, list[dict[str, Any]]] = {}
            for p in sorted(self.root.glob("*.jsonl")) if self.root.is_dir() else []:
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        d = json.loads(line)
                        by.setdefault(d["key"], []).append(d)
            self._by_key = by
        return self._by_key

    def get(self, key: str) -> dict[str, Any] | None:
        """The record of a dossier: its proposals as attempts, in order (None: none yet)."""
        lines = self._load().get(key)
        if not lines:
            return None
        return {"key": key, "attempts": list(lines)}

    def append(self, line: dict[str, Any]) -> Path:
        missing = [k for k in LINE_FIELDS if k not in line]
        if missing:
            raise ValueError(f"proposal line lacks {', '.join(missing)}")
        self.root.mkdir(parents=True, exist_ok=True)
        p = self.root / f"{line['act']}.jsonl"
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
        self._by_key = None
        return p

    def keys(self) -> list[str]:
        return sorted(self._load())


def store_from_env() -> ProposalStore | None:
    root = os.environ.get(ENV_STORE)
    return ProposalStore(Path(root)) if root else None


def append_request(req: dict[str, Any], path: str | None = None) -> None:
    """Record the dossier of a step the store has no proposal for (``MURTVI_AI_REQUESTS``)."""
    target = path or os.environ.get(ENV_REQUESTS)
    if not target:
        return
    with open(target, "a", encoding="utf-8") as f:
        f.write(json.dumps(req, ensure_ascii=False, sort_keys=True) + "\n")


def read_requests(paths: list[Path]) -> list[dict[str, Any]]:
    """Dossiers from JSON-lines files, each key once, in key order."""
    seen: dict[str, dict[str, Any]] = {}
    for p in paths:
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                seen.setdefault(r["key"], r)
    return [seen[k] for k in sorted(seen)]
