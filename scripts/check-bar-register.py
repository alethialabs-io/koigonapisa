#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Check one lawyer against the Висш адвокатски съвет's public register (bar-register.bg).

Usage: python3 scripts/check-bar-register.py --number 1100012345 --name "Анна Иванова"

One lookup per registration and nothing else (docs/REVIEW-LAWYERS.md §3): it opens the search
page once (for its form token), asks for the one „личен номер“, and says whether the answer lists
that number under that name. It never pages through or stores the register.

Exit status: 0 the name is listed under the number; 1 it is not (no result, or another name);
2 the register could not be read (try again later, or check by hand)."""

from __future__ import annotations

import argparse
import html
import http.cookiejar
import re
import sys
import unicodedata
import urllib.parse
import urllib.request

SEARCH = "https://bar-register.bg/search"
NO_RESULTS = "Няма намерени резултати"
UA = "koigonapisa-register-check/1 (one lookup per registration)"


def norm(text: str) -> str:
    """Lower case, letters and spaces only, Latin homoglyphs read as Cyrillic.

    >>> norm("  Анна   ИВАНОВА-Петрова ")
    'анна иванова петрова'
    >>> norm("Aнна")  # a Latin A
    'анна'
    """
    latin = str.maketrans("aceopxyiABCEHKMOPTXY", "асеорхуіАВСЕНКМОРТХУ")
    t = unicodedata.normalize("NFC", text).translate(latin).lower().replace("і", "и")
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


def page_text(raw: str) -> str:
    """The visible text of a page, without scripts and the long option lists of the form."""
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    t = re.sub(r"<option\b.*?</option>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return " ".join(html.unescape(t).split())


def listed(text: str, number: str, name: str) -> bool:
    """Whether the result text lists ``name`` and ``number`` (every word of the name, in order).

    >>> listed("Адвокати Анна Петрова Иванова Личен номер 1100012345 САК", "1100012345", "Анна Иванова")
    True
    >>> listed("Няма намерени резултати", "1100012345", "Анна Иванова")
    False
    >>> listed("Борис Иванов 1100012345", "1100012345", "Анна Иванова")
    False
    """
    if NO_RESULTS in text or number not in text:
        return False
    words = norm(name).split()
    hay = norm(text)
    pattern = r"\b" + r"\b.*?\b".join(map(re.escape, words)) + r"\b"
    return bool(words) and re.search(pattern, hay) is not None


def lookup(number: str) -> str:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", UA)]
    with opener.open(SEARCH, timeout=30) as r:
        form = r.read().decode("utf-8", "replace")
    m = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', form) or re.search(
        r'value="([^"]+)"[^>]*name="__RequestVerificationToken"', form
    )
    if not m:
        raise RuntimeError("no form token on the search page")
    data = urllib.parse.urlencode(
        {"__RequestVerificationToken": m.group(1), "IdentityNumber": number, "Name": "", "Page": "1"}
    ).encode()
    with opener.open(urllib.request.Request(SEARCH, data=data, method="POST"), timeout=30) as r:
        return page_text(r.read().decode("utf-8", "replace"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--number", required=True, help="личен номер in the Единен регистър на адвокатите")
    ap.add_argument("--name", required=True, help="the name the lawyer gave")
    args = ap.parse_args(argv)
    number = re.sub(r"\D", "", args.number)
    if not number:
        print("no digits in --number", file=sys.stderr)
        return 1
    try:
        text = lookup(number)
    except Exception as e:  # noqa: BLE001 - any failure to read is "try again"
        print(f"register not read: {e}", file=sys.stderr)
        return 2
    ok = listed(text, number, args.name)
    print("listed" if ok else "not listed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
