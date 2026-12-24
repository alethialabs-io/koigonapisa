# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Конституционен съд (constcourt.bg): act index and act pages.

Verified 2026-12-10:

* ``robots.txt`` disallows only ``/control/``.
* ``GET /bg/search-acts`` returns **all** acts on one page (997 ``result-item``
  blocks, ~2 MB, UTF-8): 952 link an ``/bg/act-{id}`` page, 45 (mostly
  разпореждания) link only a file download ``/bg/dl-<sha1>``. Each item has
  the act type (``<h3>``), a date line
  ("№ 21 от 08.12.2026 г. по к.д. №17 / 2026 г."; the number is absent for
  определения and opinions), the rapporteur or judge, links to ``/bg/act-{id}``
  and ``/bg/case-{id}``, and for 272 of them a "Диспозитив" text block.
* ``GET /bg/act-{id}``: metadata in ``div.case-header`` (date as dd-mm-yyyy,
  case "17/2026", a PDF link ``/bg/dl-<sha1>``), full text in
  ``div.document-container``; the operative part follows "РЕШИ:" /
  "ОПРЕДЕЛИ:" and ends before "Председател:". Behind Cloudflare; e-mail
  addresses on the page are obfuscated by Cloudflare.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from lxml import etree
from lxml import html as lhtml

from murtvi.parse.normalize import normalize_inline, normalize_text
from murtvi.sources.dv import decode_html, material_lines
from murtvi.sources.fetcher import Fetched, Fetcher
from murtvi.sources.xml import elems, first, strs

BASE = "https://www.constcourt.bg/bg"
INDEX_URL = f"{BASE}/search-acts"


def act_url(act_id: int) -> str:
    return f"{BASE}/act-{act_id}"


@dataclass(frozen=True)
class CcIndexEntry:
    #: ``/bg/act-{id}`` page id; ``None`` when the index links only a file (``/bg/dl-…``).
    act_id: int | None
    url: str
    act_type: str
    number: int | None
    date: str | None  # ISO
    case_number: int | None
    case_year: int | None
    case_id: int | None
    judge: str | None
    judge_role: str | None
    dispositive: str | None


_DATE_LINE_RE = re.compile(
    r"(?:№\s*(?P<num>\d+)\s*)?от\s*(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.(?P<y>\d{4})\s*г\."
    r"(?:\s*по\s*к\.\s*д\.\s*№\s*(?P<cn>\d+)\s*/\s*(?P<cy>\d{4}))?"
)
_ACT_ID_RE = re.compile(r"/act-(\d+)")
_CASE_ID_RE = re.compile(r"/case-(\d+)")


def _iso(d: str, m: str, y: str) -> str:
    return f"{y}-{int(m):02d}-{int(d):02d}"


def parse_search_acts(text: str) -> list[CcIndexEntry]:
    doc = lhtml.fromstring(text)
    out: list[CcIndexEntry] = []
    for item in elems(doc, '//div[@class="result-item"]'):
        links = [
            a.get("href", "")
            for a in elems(item, ".//a[contains(@href, '/act-') or contains(@href, '/dl-')]")
        ]
        if not links:
            continue
        m_act = _ACT_ID_RE.search(links[0])
        h3 = first(item, ".//h3")
        act_type = normalize_inline(h3.text_content()) if h3 is not None else ""
        date_el = elems(item, './/div[@class="result-date"]')
        date_line = normalize_inline(date_el[0].text_content()) if date_el else ""
        md = _DATE_LINE_RE.search(date_line)
        case_links = [a.get("href", "") for a in elems(item, ".//a[contains(@href, '/case-')]")]
        m_case = _CASE_ID_RE.search(case_links[0]) if case_links else None
        judge_el = elems(item, './/div[@class="judge-info-result"]')
        judge = judge_role = None
        if judge_el:
            spans = [normalize_inline(s.text_content()) for s in elems(judge_el[0], "span")]
            if len(spans) >= 2:
                judge_role, judge = spans[0], spans[1]
        disp_el = elems(item, './/div[@class="result-text"]')
        dispositive = normalize_text(disp_el[0].text_content()) if disp_el else None
        out.append(
            CcIndexEntry(
                act_id=int(m_act.group(1)) if m_act else None,
                url=links[0],
                act_type=act_type,
                number=int(md.group("num")) if md and md.group("num") else None,
                date=_iso(md.group("d"), md.group("m"), md.group("y")) if md else None,
                case_number=int(md.group("cn")) if md and md.group("cn") else None,
                case_year=int(md.group("cy")) if md and md.group("cy") else None,
                case_id=int(m_case.group(1)) if m_case else None,
                judge=judge,
                judge_role=judge_role,
                dispositive=dispositive or None,
            )
        )
    return out


@dataclass(frozen=True)
class CcAct:
    act_type: str | None
    number: int | None
    date: str | None
    case_number: int | None
    case_year: int | None
    case_id: int | None
    pdf_url: str | None
    lines: list[str]
    dispositive: str | None


_OPERATIVE_RE = re.compile(r"^(РЕШИ|ОПРЕДЕЛИ|РАЗПОРЕДИ)\s*:?$")
_SIGN_RE = re.compile(r"^(Председател|ПРЕДСЕДАТЕЛ)\s*:")


def _block_lines(root: lhtml.HtmlElement) -> list[str]:
    return material_lines(root)


def parse_act_page(text: str) -> CcAct:
    doc = lhtml.fromstring(text)
    etree.strip_elements(doc, etree.Comment, "script", "style", with_tail=False)
    info: dict[str, lhtml.HtmlElement] = {}
    headers = elems(doc, '//div[contains(@class, "case-header")]')
    if headers:
        for item in elems(headers[0], './/div[@class="case-detail-info"]'):
            small = elems(item, './/div[@class="case-detail-small-info"]')
            big = elems(item, './/div[@class="case-detail-big-info"]')
            if small and big:
                info.setdefault(normalize_inline(small[0].text_content()), big[0])
    act_type = (
        normalize_inline(info["Вид на акта"].text_content()) if "Вид на акта" in info else None
    )
    date = None
    if "Дата" in info and (
        m := re.search(r"(\d{1,2})-(\d{1,2})-(\d{4})", info["Дата"].text_content())
    ):
        date = _iso(m.group(1), m.group(2), m.group(3))
    case_number = case_year = case_id = None
    if "Към дело" in info:
        el = info["Към дело"]
        if mc := re.search(r"(\d+)\s*/\s*(\d{4})", el.text_content()):
            case_number, case_year = int(mc.group(1)), int(mc.group(2))
        for a in el.iter("a"):
            if mi := _CASE_ID_RE.search(a.get("href", "")):
                case_id = int(mi.group(1))
    pdf = strs(doc, '//a[contains(@href, "/dl-")]/@href')
    containers = elems(doc, '//div[contains(@class, "document-container")]')
    lines = _block_lines(containers[0]) if containers else []
    number = None
    for line in lines[:10]:
        if mn := re.match(r"^(?:решение|определение|разпореждане)\s*№\s*(\d+)", line, re.I):
            number = int(mn.group(1))
            break
    return CcAct(
        act_type=act_type,
        number=number,
        date=date,
        case_number=case_number,
        case_year=case_year,
        case_id=case_id,
        pdf_url=str(pdf[0]) if pdf else None,
        lines=lines,
        dispositive=extract_dispositive(lines),
    )


def extract_dispositive(lines: list[str]) -> str | None:
    """Text after the last "РЕШИ:"/"ОПРЕДЕЛИ:" line, up to "Председател:"."""
    starts = [i for i, ln in enumerate(lines) if _OPERATIVE_RE.match(ln)]
    if not starts:
        return None
    out: list[str] = []
    for ln in lines[starts[-1] + 1 :]:
        if _SIGN_RE.match(ln):
            break
        out.append(ln)
    return " ".join(out).strip() or None


def fetch_index(fetcher: Fetcher) -> tuple[Fetched, list[CcIndexEntry]]:
    f = fetcher.get(INDEX_URL)
    return f, parse_search_acts(decode_html(f.content, f.content_type))


def fetch_act(fetcher: Fetcher, act_id: int) -> tuple[Fetched, CcAct]:
    f = fetcher.get(act_url(act_id))
    return f, parse_act_page(decode_html(f.content, f.content_type))
