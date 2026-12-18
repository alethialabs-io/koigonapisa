# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""The proposal cache: one JSON file per request key, in the repository (docs/AI-STEPS.md).

``data/ai-steps/proposals/<key[:2]>/<key>.json`` holds the request and every attempt the
model made on it: its structured answer, the model that served it, why it stopped, the
tokens and their cost, and the gate's verdict at the time. Files are content-addressed and
written once, so branches merge without conflicts and a build that finds a request's file
never calls the API: the build is reproducible without a key.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

#: Where the applier reads proposals (off when unset): ``scale.yml`` points it at the
#: checkout's ``data/ai-steps``.
ENV_STORE = "MURTVI_AI_STEPS"
#: Where the applier appends the requests it found no proposal for (JSON lines).
ENV_REQUESTS = "MURTVI_AI_REQUESTS"


class ProposalStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, key: str) -> Path:
        return self.root / "proposals" / key[:2] / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        p = self.path(key)
        if not p.is_file():
            return None
        doc: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
        return doc

    def put(self, record: dict[str, Any]) -> Path:
        p = self.path(record["key"])
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8")  # fmt: skip
        tmp.replace(p)
        return p

    def keys(self) -> list[str]:
        return sorted(p.stem for p in (self.root / "proposals").glob("*/*.json"))


def store_from_env() -> ProposalStore | None:
    root = os.environ.get(ENV_STORE)
    return ProposalStore(Path(root)) if root else None


def append_request(req: dict[str, Any], path: str | None = None) -> None:
    """Record a request the cache has no proposal for (``MURTVI_AI_REQUESTS``)."""
    target = path or os.environ.get(ENV_REQUESTS)
    if not target:
        return
    with open(target, "a", encoding="utf-8") as f:
        f.write(json.dumps(req, ensure_ascii=False, sort_keys=True) + "\n")


def read_requests(paths: list[Path]) -> list[dict[str, Any]]:
    """Requests from JSON-lines files, each key once, in key order."""
    seen: dict[str, dict[str, Any]] = {}
    for p in paths:
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                seen.setdefault(r["key"], r)
    return [seen[k] for k in sorted(seen)]
