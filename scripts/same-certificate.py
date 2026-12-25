#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Whether two exports are the same apart from when the kernel checked them (#82).

    same-certificate.py [--ignore KEY …] <committed export> <re-certified export>

Every JSON file is compared as data with the ``checked`` timestamps removed (and any other
key given with ``--ignore``, e.g. ``generatedAt`` for an export written again); anything else
that differs (a proof, an axiom list, a Lean version, a finding, a file) fails the release.
"""

import json
import sys
from pathlib import Path


IGNORED = {"checked"}


def strip(v: object) -> object:
    if isinstance(v, dict):
        return {k: strip(x) for k, x in v.items() if k not in IGNORED}
    if isinstance(v, list):
        return [strip(x) for x in v]
    return v


def main(a: Path, b: Path) -> int:
    fa = {p.relative_to(a) for p in a.rglob("*") if p.is_file()}
    fb = {p.relative_to(b) for p in b.rglob("*") if p.is_file()}
    bad = [f"only in {a}: {p}" for p in sorted(fa - fb)] + [f"only in {b}: {p}" for p in sorted(fb - fa)]
    for p in sorted(fa & fb):
        x, y = (a / p).read_bytes(), (b / p).read_bytes()
        if x == y:
            continue
        if p.suffix != ".json" or strip(json.loads(x)) != strip(json.loads(y)):
            bad.append(f"differs: {p}")
    for line in bad:
        print(line)
    print(f"{len(fa)} files, {len(bad)} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    argv = sys.argv[1:]
    while argv and argv[0] == "--ignore":
        IGNORED.add(argv[1])
        argv = argv[2:]
    sys.exit(main(Path(argv[0]), Path(argv[1])))
