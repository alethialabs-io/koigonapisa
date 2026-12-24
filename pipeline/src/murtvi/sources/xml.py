# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Typed XPath helpers (lxml's ``xpath()`` returns a broad union)."""

from __future__ import annotations

from lxml import html as lhtml


def elems(node: lhtml.HtmlElement, path: str) -> list[lhtml.HtmlElement]:
    return [e for e in node.xpath(path) if isinstance(e, lhtml.HtmlElement)]


def first(node: lhtml.HtmlElement, path: str) -> lhtml.HtmlElement | None:
    found = elems(node, path)
    return found[0] if found else None


def strs(node: lhtml.HtmlElement, path: str) -> list[str]:
    return [str(x) for x in node.xpath(path) if isinstance(x, str)]


def text(node: lhtml.HtmlElement) -> str:
    return str(node.text_content())
