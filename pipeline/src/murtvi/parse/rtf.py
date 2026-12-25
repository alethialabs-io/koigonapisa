# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Plain text of an RTF document (parliament.bg serves bills as RTF).

Enough of RTF for Word's output: groups, the destinations to skip (font and colour
tables, styles, document info, pictures, ``{\\*…}``), paragraph and line breaks,
``\\'hh`` bytes in the document's code page (``\\ansicpg``, Windows-1251 by default)
and ``\\uN`` characters with their ``\\ucN`` fallbacks.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(
    rb"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(.)|([{}])|[\r\n]+|([^\\{}\r\n]+)"
)
_SKIP = {
    b"fonttbl", b"colortbl", b"stylesheet", b"info", b"pict", b"listtable",
    b"listoverridetable", b"rsidtbl", b"generator", b"xmlnstbl", b"themedata",
    b"colorschememapping", b"datastore", b"latentstyles", b"header", b"footer",
    b"headerl", b"headerr", b"footerl", b"footerr", b"object", b"fldinst",
}  # fmt: skip
_BREAK = {
    b"par": "\n",
    b"line": "\n",
    b"sect": "\n",
    b"page": "\n",
    b"row": "\n",
    b"tab": "\t",
    b"cell": "\t",
}


def rtf_text(raw: bytes) -> str:
    m = re.search(rb"\\ansicpg(\d+)", raw[:4096])
    codepage = f"cp{int(m.group(1))}" if m else "cp1251"
    out: list[str] = []
    stack: list[tuple[bool, int]] = []
    skip, uc, pending = False, 1, 0
    star = False
    for t in _TOKEN.finditer(raw):
        word, num, hexb, sym, brace, text = t.groups()
        if brace == b"{":
            stack.append((skip, uc))
            star = False
            continue
        if brace == b"}":
            skip, uc = stack.pop() if stack else (False, 1)
            continue
        if sym is not None:
            if sym == b"*":
                star = True
                skip = True
            elif not skip and sym in (b"\\", b"{", b"}"):
                out.append(sym.decode())
            elif not skip and sym == b"~":
                out.append("\u00a0")
            elif not skip and sym in (b"-", b"_"):
                out.append("-" if sym == b"_" else "")
            continue
        if word is not None:
            if word in _SKIP:
                skip = True
            elif word == b"uc" and num is not None:
                uc = int(num)
            elif word == b"u" and num is not None:
                if not skip:
                    n = int(num)
                    out.append(chr(n + 65536 if n < 0 else n))
                pending = uc
            elif not skip and word in _BREAK:
                out.append(_BREAK[word])
            star = False
            continue
        if hexb is not None:
            if pending:
                pending -= 1
            elif not skip:
                out.append(bytes([int(hexb, 16)]).decode(codepage, errors="replace"))
            continue
        if text is not None and not skip:
            s = text.decode(codepage, errors="replace")
            if pending:
                drop = min(pending, len(s))
                s, pending = s[drop:], pending - drop
            out.append(s)
    del star
    return re.sub(r"[ \t]*\n[ \t]*", "\n", "".join(out))
