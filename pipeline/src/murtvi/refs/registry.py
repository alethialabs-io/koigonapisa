# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Act registry (``data/registry/acts.yaml``): names, acronyms and inflected forms."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from murtvi.config import registry_path


@dataclass(frozen=True)
class Promulgation:
    year: int
    number: int
    verified: bool = False
    evidence: str | None = None
    date: str | None = None


@dataclass(frozen=True)
class RegistryAct:
    slug: str
    kind: str
    title: str
    short: str
    aliases: tuple[str, ...] = ()
    forms: tuple[str, ...] = ()
    former: tuple[str, ...] = ()
    predecessors: tuple[str, ...] = ()
    basis: str | None = None
    promulgated: Promulgation | None = None

    @property
    def genitive(self) -> str:
        """The title as amending acts cite it ("В Данъчно-осигурителния процесуален
        кодекс (обн., …)"): the first hand-written inflected form, else the title."""
        return self.forms[0] if self.forms else self.title

    def names(self) -> list[str]:
        """Every surface form that cites *this* act (not its predecessors)."""
        return [self.title, *self.forms, self.short, *self.aliases, *self.former]


@dataclass(frozen=True)
class NameMatch:
    start: int
    end: int
    slug: str
    text: str


@dataclass
class Registry:
    acts: list[RegistryAct]
    _by_slug: dict[str, RegistryAct] = field(init=False, repr=False)
    _surface: dict[str, str] = field(init=False, repr=False)
    _rx: re.Pattern[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._by_slug = {a.slug: a for a in self.acts}
        self._surface = {}
        for a in self.acts:
            for name in a.names():
                prev = self._surface.setdefault(name, a.slug)
                if prev != a.slug:
                    raise ValueError(f"registry name {name!r} is ambiguous: {prev} / {a.slug}")
        alts = sorted(self._surface, key=len, reverse=True)
        self._rx = re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, alts)) + r")(?![\w-])")

    def get(self, slug: str) -> RegistryAct:
        return self._by_slug[slug]

    def __contains__(self, slug: object) -> bool:
        return slug in self._by_slug

    def match_at(self, text: str, pos: int) -> NameMatch | None:
        m = self._rx.match(text, pos)
        if not m:
            return None
        return NameMatch(m.start(), m.end(), self._surface[m.group(0)], m.group(0))

    def find_all(self, text: str) -> list[NameMatch]:
        return [
            NameMatch(m.start(), m.end(), self._surface[m.group(0)], m.group(0))
            for m in self._rx.finditer(text)
        ]

    def resolve(self, name: str) -> str | None:
        """Exact surface form → slug ("Гражданския процесуален кодекс" → "gpk")."""
        return self._surface.get(" ".join(name.split()))


def _titles(items: Any) -> tuple[str, ...]:
    out: list[str] = []
    for it in items or []:
        if isinstance(it, str):
            out.append(it)
        else:
            out.append(str(it["title"]))
            if it.get("short"):
                out.append(str(it["short"]))
    return tuple(out)


def load_registry(path: Path | None = None) -> Registry:
    data = yaml.safe_load((path or registry_path()).read_text(encoding="utf-8"))
    acts: list[RegistryAct] = []
    for a in data["acts"]:
        prom = a.get("promulgated")
        acts.append(
            RegistryAct(
                slug=a["slug"],
                kind=a["kind"],
                title=a["title"],
                short=a["short"],
                aliases=tuple(a.get("aliases") or ()),
                forms=tuple(a.get("forms") or ()),
                former=_titles(a.get("former")),
                predecessors=_titles(a.get("predecessors")),
                basis=a.get("basis"),
                promulgated=Promulgation(**prom) if prom else None,
            )
        )
    return Registry(acts)


__all__ = ["NameMatch", "Promulgation", "Registry", "RegistryAct", "load_registry"]
