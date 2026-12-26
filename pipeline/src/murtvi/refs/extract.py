# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Reference extractor v0 over normalized unit text.

Recognized:

* explicit paths, with enumerations and ranges: "чл. 12, ал. 3, т. 2",
  "ал. 1 и 3", "чл. 5–8", optionally followed by an act designation
  "от/на/по <act>": a registry name, acronym or inflected title
  ("от Закона за задълженията и договорите", "от ГПК", "от Конституцията");
* self-designations: "от този закон", "на настоящия кодекс", "този правилник",
  "тази наредба" — with a path (kind ``self``) or alone (whole act, ``self``);
* ДР definitions: "по смисъла на § 1, т. 5 от допълнителните разпоредби"
  (kind ``definition``);
* whole-act mentions of registry acts without a path ("по реда на
  Административнопроцесуалния кодекс", kind ``explicit``, empty path).

Relative citations without an act designation are completed from the citing
unit: inside чл. 2, ал. 3, "по ал. 1" → чл. 2, ал. 1 and "т. 4" → чл. 2, ал. 3,
т. 4. Unknown acts (not in the registry) get act slug ``unresolved`` and keep
the name in the label, so nothing is dropped silently.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from murtvi.legal.alphabet import letter_index
from murtvi.legal.paths import (
    Target,
    format_path,
    in_annex,
    is_subletter,
    parse_citation,
    path_slug,
    seg_rank,
)
from murtvi.model import Interval, Path, Reference, ReferenceKind, Segment, UnitRef
from murtvi.refs.registry import Registry

UNRESOLVED = "unresolved"

_KW_START = re.compile(
    r"(?<![\w.])(?:чл\.|член|ал\.|алинея|алинеи|т\.|точка|точки|б\.|буква|букви|подб\.|подбуква"
    r"|подбукви|§|параграф)"
    # "по смисъла на§ 1,ал. 1, т. 2 от допълнителните разпоредби на Закона за пазарите на
    # финансови инструменти" (ЗДКИСДПКИ § 1, т. 47 ДР): a space left out before the sign
    r"|(?<=[а-я])§(?=\s*\d)"
    # "извън тези, посоченивчл. 100, ал. 2 и 3 и чл. 101" (ЗАПСМП чл. 102, ал. 1, a scan): the
    # preposition run into the designator
    r"|(?<=[а-я]в)чл\.(?=\s*\d)",
    re.IGNORECASE,
)
#: „30 – 36 точки 33 – 40 точки“ (ППЗНСО чл. 78, ал. 1, a table of scores): „точки“ after a bare
#: number is a quantity, not a designator — unless that number follows one („чл. 5 точки 1 и 2“)
_QUANTITY_RE = re.compile(
    r"(?<!чл\.)(?<!ал\.)(?<!т\.)(?<!§)(?<![\w.])(?<!\.\s)(?<!чл\.\s)(?<!ал\.\s)(?<!т\.\s)(?<!§\s)"
    r"\d+\s+$"
)
_SELF_RE = re.compile(
    r"(?:този|тази|това|настоящия|настоящият|настоящата|настоящото)\s+"
    r"(?:закон|кодекс|правилник|наредба|наредбата|постановление|устав|акт)\b",
    re.IGNORECASE,
)
#: "… и 393 от особената част на Наказателния кодекс" (НПК чл. 172, ал. 2): the act still
_ZONES = ("dr", "pr", "zr", "pzr", "pdr", "dzr")
_LINK_RE = re.compile(
    # "т. 19 (3) от Насоките за регионална държавна помощ" (ЗКПО чл. 189, т. 4): an EU
    # text's own sub-number between the citation and the act
    r"(?:\s*\(\d+\))?"
    r"\s*,?\s*(?:от|на|по|съгласно|към)\s+(?:(?:общата|особената)\s+част\s+(?:на\s+)?"
    # "по т. 2, буква „а“ от раздел „Б“ на приложението към Регламент (ЕС) № 909/2014"
    # (ЗППЦК чл. 115в, ал. 8): a part of an EU act's annex, then the act
    r"|(?:раздел\s+„[^„“]{1,4}“\s+(?:на|от)\s+)?[Пп]риложението\s+(?:към|на)\s+)?"
)
_PREP_RE = re.compile(
    r"(?:по|съгласно|съобразно|на основание|при условията на|по реда на)\s+$", re.IGNORECASE
)
_DEFINITION_RE = re.compile(r"по\s+смисъла\s+на\s+$", re.IGNORECASE)
#: Act-like names outside the registry: capture up to punctuation.
_UNKNOWN_ACT_RE = re.compile(
    # "по чл. 11 от Делегиран регламент (ЕС) 2017/565" (ЗППЦК, § 1, т. 27 от ДР)
    # "документите по чл. 2 от Делегиран Регламент (ЕС) № 492/2014" (ЗЗВВХВС чл. 17ж)
    r"(?:(?:Делегиран(?:ия)?\s+[Рр]егламент|Делегирана(?:та)?\s+[Дд]иректива|"
    # "на основание чл. 15, ал. 1, буква „в“ от съответните регламенти по ал. 1" (ЗПРПМ чл.
    # 72к, ал. 5): the EU acts the article named before
    r"съответни(?:те|я|ата)\s+(?:регламент|директив)\w*|"
    # "Точка 5 от Решението на Парламентарната комисия …" (ЗПГРРЛ ДЗР § 1, т. 2): a decision,
    # not a unit of the citing act
    r"Решението|Решение|"
    # "по смисъла на член 1, буква „в“ от посочения регламент" (ЗЗО ДР § 1б, т. 2, б. „а“): the
    # act named before, never the citing one
    r"посочени(?:я|ят)\s+(?:регламент|закон|кодекс)|посочената\s+(?:директива|конвенция)|"
    r"Закона|Кодекса|Правилника|Наредбата|Наредба|Регламент|Регламента|Директива|"
    # „по чл. 10, ал. 3 от Тарифа № 4 за таксите, които се събират в системата на МВР“ (ППЗЧРБ
    # чл. 28): a tariff or an instruction, never the citing act
    r"Тарифа|Тарифата|Инструкция|Инструкцията|Методика|Методиката|"
    # "декларацията по чл. 62а, ал. 2, т. 2 от наредбата по чл. 31" (ЗТРРЮЛНЦ чл. 13, ал.
    # 10): a наредба named by the article it is issued under, never the citing act
    r"наредбата(?=\s+по\s+(?:чл\.|член|ал\.|алинея)|\s*,\s*(?:издадена|приета|утвърдена))|"
    r"Директивата|Договора|Конвенцията|Устава|Постановление|Указа|Указ|"
    # "по смисъла на чл. 1, ал. 3 от Конвенция FUND’92" (ЗЗМФОЩПЗН, § 1, т. 1 ДР)
    r"Конвенция|Договор|Споразумение|Протокол|"
    # "член 226 от Митническия кодекс на Съюза" (ЗЕКПСОИТДУ, § 2, т. 7а ДР): a code not in
    # the registry (the registry's codes are matched before this)
    r"[А-Я][а-я]+(?:ия|ния)\s+кодекс(?:\s+на\s+Съюза)?|"
    # "т. 111 – 118 от Насоките за регионална държавна помощ" (ЗКПО чл. 189, т. 1)
    r"Насоките|Насоки|"
    # "по чл. 2 от посочената директива" (an EU act named before), "чл. 8 от Хагския акт от
    # 1960 г." (AI review round 1)
    r"посочен(?:ата|ия|ото)\s+(?:директива|регламент|решение|конвенция|споразумение)|"
    # "по буква „й“ от същия параграф" (ЗДКИСДПКИ чл. 161а): a paragraph of an EU act
    r"същия\s+(?:параграф|член)|"
    r"Хагск(?:ия|ата)\s+(?:акт|спогодба|конвенция)(?:\s+от\s+\d{4}\s*г\.)?|"
    # "от Комбинираната номенклатура" (Регламент (ЕИО) № 2658/87, ЗЗНН ДР § 1, т. 29)
    r"Комбинираната\s+номенклатура|Комбинирана\s+номенклатура|"
    # "чл. 28, точки 1 и 4 от Наказателния закон от 1951 г." (НК чл. 421)
    r"[А-Я][а-я]+ия\s+закон(?:\s+от\s+\d{4}\s*г\.)?)"
    r"(?:\s*\((?:ЕС|ЕО|ЕИО|Евратом)\)\s*(?:№\s*)?\d+/\d+(?:/[А-Я]+)?"
    # "Директива 2006/112/ЕО" (ЗДДС, § 1а, т. 5 от ДР)
    r"|\s+\d+/\d+/(?:ЕС|ЕО|ЕИО|Евратом)\b)?"
    # the name stops before "или"/"се" and before the word that leads into the next
    # citation ("… от Закона за пътищата или на наредбата по чл. 139, ал. 3")
    r"(?:\s+(?:№|(?:за|на|относно)(?=\s))"
    r"(?:(?!\s+(?:или|се|не|както)\s)(?!\s+\w+\s+(?:чл\.|ал\.|т\.|§|член\s))[^,;.()])*)?"
    r"|[А-Я]{2,}[а-я]?[А-Я]+(?![\w-])"
    # "на FATCA споразумението", "от Многостранното споразумение", "от спогодбата"
    r"|(?:[A-ZА-Я][\w-]*\s+){0,2}(?i:споразумени|спогодба|спогодбата|конвенция|договора|"
    r"регламента|директивата|протокола)\w*)"
)
#: After "предложение първо" or "във връзка с", an алинея is of the article just cited
#: ", с изключение на " right after a citation: what follows is inside the unit it named
_EXCEPT_RE = re.compile(r"\s*,?\s*с\s+изключение\s+на\s+")
_SAME_ART_AFTER_RE = re.compile(
    r"(?:(?:предложение|изречение)\s+\w+\s*(?:,|и)|във\s+връзка\s+с)\s*$"
)
#: An act named by its title earlier in the sentence ("по Указа за засилване на …")
_ACT_NAMED_BEFORE_RE = re.compile(
    r"\b(?:по|на|от|в|съгласно)\s+(?P<name>(?:Указа|Закона|Наредбата|Правилника)\s+за\s+[^,;.()]+)"
)
#: "от същия закон" names the act cited just before.
_SAME_SECTION_RE = re.compile(r"\s*,?\s*(?:от|на)\s+същия\s+раздел\b")
_SAME_ACT_RE = re.compile(r"(?:\s+(?:от|на)\s+(?:особените|общите)\s+разпоредби)?"
                          # "Закона за брака, с изключение на § 5-9 от особените разпоредби
                          # от същия закон" (ЗЛС чл. 165): a part of that act, then the act
                          r"\s*,?\s*(?:от|на)\s+(?:същия|същата|същото)\s+(?:закон|кодекс|наредба|"
                          r"правилник|акт|регламент|директива)\b", re.IGNORECASE)  # fmt: skip
#: "… изискванията, определени в глави IV и V, чл. 50 и глава VII от същия регламент" (ЗКИ
#: чл. 152в, ал. 1, after "Регламент (ЕС) 2019/1238"): a list that goes on with parts other
#: than articles (глава, раздел, дял, част, приложение) and closes with "от същия …" names
#: the act cited before for each of its members
_LATER_SAME_ACT_RE = re.compile(
    r"(?:\s*(?:,|\bи\b|\bили\b)\s*(?:глава|глави|раздел|раздели|дял|дялове|част|части|"
    r"приложение|приложения)\s+(?:№\s*)?[IVXLCІ\d]+[а-я]?"
    r"(?:\s*(?:,|\bи\b|\bили\b|–|-)\s*(?:№\s*)?[IVXLCІ\d]+[а-я]?)*)+"
    r"\s*,?\s*(?P<same>(?:от|на)\s+(?:същия|същата|същото)\s+(?:закон|кодекс|наредба|правилник|"
    r"акт|регламент|директива)\b)",
    re.IGNORECASE,
)
#: "от отменения Граждански процесуален кодекс": the act this one replaced, which may
#: share its title; never the citing act, and not in the registry.
_FORMER_ACT_RE = re.compile(
    # "по чл. 26, ал. 1, т. 3 от отменения Закон за народната просвета могат да се
    # преобразуват в обединени училища по чл. 38, ал. 1, т. 4 от този закон" (ЗПУО, ПЗР § 8,
    # ал. 4): the name stops before the next citation, as _UNKNOWN_ACT_RE's does
    r"(?:отменения|отменената|отмененото|отменените|досегашния|предишния)\s+[А-Я]"
    r"(?:(?!\s+(?:или|се|не|както|могат|може)\s)(?!\s+\w+\s+(?:чл\.|ал\.|т\.|§|член\s))[^,;.()])*"
    # "в чл. 91 и 92 и в приложение № 10 от отменения правилник" (ППЗДДС ПЗР § 4, ал. 3)
    r"|(?:отменения|отменената|отмененото|досегашния|предишния)\s+"
    r"(?:правилник|закон|кодекс|наредба|указ)\b[^,;.()]*"
)
#: "от действуващия Наказателен кодекс" (ЗАНН, § 2 of 1969): the act in force, named
#: after an adjective, as against "отменения" above.
_CURRENT_ACT_RE = re.compile(r"(?:сега\s+)?(?:действуващия|действащия)\s+")
#: An instruction that amends an act ("Член 271 от Наказателния кодекс се изменя …. В чл.
#: 424, ал. 1, думите … се заличават"): its bare citations are of the act it amends.
_AMEND_CTX_RE = re.compile(
    r"\bсе\s+(?:изменя|изменят|заличава|заличават|заменя|заменят|отменя|отменят|"
    r"създава|създават|добавя|добавят)\b"
)
_BEFORE_ACT_RE = re.compile(
    # "член 143, букви б) и в) от Директива 2006/112/ЕО": letters written "б)", as EU acts do
    r"(?:\)(?:\s*(?:,|и|или)\s*[а-я]\))*)?"
    # "чл. 4, буква б), подточка i) от Делегиран регламент (ЕС) 2016/161" (ЗЛПХМ чл. 217,
    # т. 6): an EU act's Roman sub-point
    r"(?:,?\s*подточк[аи]\s*\(?[ivx]{1,5}\)(?:\s*(?:,|и|или)\s*\(?[ivx]{1,5}\))*)?"
    # "т. 2, буква „е“ от допълнителните забележки на глава 27 от Комбинираната
    # номенклатура" (ЗЗНН ДР § 1, т. 29): the notes of a chapter of another act
    r"(?:\s+от\s+(?:допълнителните\s+)?забележки(?:те)?\s+(?:на|към)\s+(?:глава|раздел)\s+"
    r"[\dIVX]+)?"
    # "съгласно чл. 5, точка 16, буква „б“, с изключение на пасивно усъвършенстване, съгласно
    # Регламент (ЕС) № 952/2013" (ЗФ чл. 53а, ал. 8): a short exception before the act
    r"(?:,\s*с\s+изключение\s+на\s+(?![^,;]*\b(?:чл\.|ал\.|т\.|§))[^,;„“()]{1,60}(?=,))?"
    r"(?:,?\s*(?:изр\.|изречение)\s+\w+)?(?:,?\s*подбуква\s*„\w{1,4}“)?(?:\s*„[а-я]{1,2}“)*"
    # "по чл. 130, ал. 8, т. 4, предложение първо от Конституцията" (ЗСВ, чл. 312, ал. 3)
    r"(?:,?\s*(?:предл\.|предложение)\s+\w+)?"
)
#: "при условията на чл. IV, буква „а“ от него": "от него" names an act cited before in
#: words, never the citing act.
#: "в чл. 299 от този договор" (ЗДДС, § 1, т. 2 от ДР): "this" treaty, directive or
#: regulation is one the sentence named, never the citing act.
#: "т. 1, буква „а“ и т. 3, буква „а“ от раздел I на приложение № 1 от Кодекса за
#: застраховането" (ЗДДФЛ, § 1, т. 14 ДР): points of an annex, whatever act it belongs to;
#: annexes are not units of the act
_OF_ANNEX_RE = re.compile(
    r"\s*,?\s*(?:от|на|в|към)\s+(?:(?:раздел|част)\s+[IVXLCDM\d]+[А-Яа-я]?\s*,?\s+(?:от|на|към)\s+)?"
    # "т. 3 – 10 от Приложение І на Регламент (ЕО) № 110/2008" (ЗВСН чл. 129): an EU act's
    # annex, capitalised and numbered in Roman
    # "по т. 2 – 8 от същото приложение" (ЗДКИСДПКИ чл. 24ж, ал. 1): the annex cited before
    r"(?:същото\s+|същите\s+)?"
    r"(?:[Пп]риложение|[Пп]риложения)(?:\s+№\s*\d+[а-я]?|\s+[IVXІ]+[A-ZА-Я]?(?![\w-]))?"
    r"(?:\s+(?:от|към|на)\s+[^,;.()]*?(?=[,;.()]|$))?"
)
#: "задълженията по приложение № 2, раздел IV, буква „а“" (ЗИДПУ, ПЗР § 4, ал. 4): parts of
#: an annex named before them; annexes are not units of the act
_ANNEX_BEFORE_RE = re.compile(
    r"[Пп]риложение\s+(?:№\s*\d+[а-я]?|[IVXІ]+)"
    r"(?:\s*,\s*(?:раздел|част|глава)\s+[\wІ„“]+)*\s*,\s*$"
)
#: "параграф 16, т. 2, буква „в“ … относно ал. 8": a unit an amending § of this act deals
#: with, named after "относно"
_ABOUT_SEC_RE = re.compile(r"(?:§|[Пп]араграф)\s*\d+[а-я]?\b[^;]{0,160}?\s+относно\s+$")
#: "чл. 4 (1), (2) и (3)": the paragraphs of an EU article, numbered in brackets
_EU_PAREN_RE = re.compile(r"\s*,?\s*\(\d{1,3}\)(?:\s*(?:,|и|или)\s*\(\d{1,3}\))*")
_RESPECTIVELY_RE = re.compile(r"(?<=[\dа-я],)\s*съответно(?=\s+(?:ал\.|т\.)\s*\d)")
_AND_OR_RE = re.compile(r"(?<=[\dа-я“])\s*\bи/или\b(?=\s+(?:\d|чл\.|ал\.|т\.))")
#: "по т. 3 – 70 на сто за сметка на бюджета" (ЗОВСРБ чл. 226д, ал. 2, т. 1), "а по ал. 1, т. 2
#: – 4000 лв." (КЗ чл. 638, ал. 2): a whole rate or an amount too
_RATE_AFTER_DASH_RE = re.compile(
    r"(?<=[–-] )\d+(?:[ \u00a0]\d{3})*(?:,\d+)?"
    # "по ал. 2, т. 2 – 20 000 до 10 000 000 лв." (КЗ чл. 646а, ал. 3, т. 4): a range of amounts
    r"(?=(?:\s+до\s+\d+(?:[ \u00a0]\d{3})*(?:,\d+)?)?\s*"
    # "на сто" as words: "по ал. 5, т. 1 – 3 на стока" (ЗДДС чл. 14а, ал. 6) is a range
    r"(?:на\s+сто(?![а-я])|%|процент|лв\.|лева(?![а-я])|евро(?![а-я])))"
)
#: An annex of another act named a few words after the citation, the words between being
#: the annex's own parts and titles ("…, раздел I, буква „б“ – „анюитети“, от приложение № 1
#: към Кодекса за застраховането"): no other article is cited in between
_LATER_ANNEX_RE = re.compile(
    r"(?:(?!чл\.|член|;|\.\s)(?:[^;„“()]|„[^“]{0,60}“)){0,90}?\s(?:от|на|към)\s+"
    r"(?P<annex>приложение\s+№\s*\d+[а-я]?\s+(?:към|от|на)\s+(?!този|настоящия)[А-Я][^,;.()]*)"
)
#: "по т. 10 – 15, раздел ІІ, буква „А“ от приложение № 1, освен …" (КЗ чл. 16, т. 4): points
#: of the act's own annex; only the annex's parts stand between them and the annex
_OWN_ANNEX_PARTS_RE = re.compile(
    # (or "по т. 1 и/или 2 от раздел II, буква „А“ от приложение № 1", КЗ чл. 24, ал. 1)
    r"(?:\s*(?:,|\bот\b|\bна\b)\s*(?:(?:раздел|част)\s+[IVXLCІ\d]+[а-я]?|буква\s+„[^“]{1,3}“))+"
    r"\s*,?\s+(?:от|на|към)\s+(?P<annex>приложение\s+№\s*\d+[а-я]?)"
)
#: "прилагат се разпоредбите на Търговския закон, с изключение на чл. 607, 608, … и 743" (КЗ
#: чл. 622, ал. 2): the articles excepted are the named act's
_EXCEPT_OF_ACT_RE = re.compile(
    r"(?:разпоредбите|правилата)\s+на\s+(?P<name>[А-Я][^,;:()]{2,120}?)\s*,?\s+"
    r"с\s+изключение\s+на\s+(?=чл\.|член|$)"
)
_LATER_BASIS_RE = re.compile(
    r"(?:(?!чл\.|ал\.|т\.|;|\.\s|\bот\s|\bпо\s)[^;]){1,40}?\sот\s+закона(?![\w-])"
)
_LATER_FORMER_RE = re.compile(
    r"(?:(?!чл\.|член|;|\.\s|\bот\s+(?!отмен))[^;]){0,90}?\sот\s+"
    r"(?P<former>(?:отменения|отменената|отмененото|досегашния|предишния)\s+"
    r"(?:[Пп]равилник|[Зз]акон|[Кк]одекс|[Нн]аредба|[Уу]каз)\b[^,;.()]*)"
)
_THIS_OTHER_RE = re.compile(
    r"\s*,?\s*(?:от|на)\s+(?:този|тази|това|настоящия|настоящата|настоящото)\s+"
    r"(?:договор|директива|регламент|конвенция|споразумение|протокол)\b",
    re.IGNORECASE,
)
_ANAPHOR_RE = re.compile(r"\s*,?\s*от\s+(?:него|нея|тях)\b")
#: A redirect rule addressed to other acts: "Препращането във всички нормативни актове към
#: чл. 207, ал. 1 … от действуващия Наказателен кодекс, се заменя с препращане към чл. 31
#: …" (ЗАНН, § 2 ДР). What it redirects from are citations in those acts, not of this one.
_REDIRECT_RE = re.compile(
    r"\b(?:[Пп]репращан(?:е|ето|ия|ията)|[Пп]репратк(?:а|ата|и|ите)|[Пп]озоваван(?:е|ето|ия|ията))"
    r"\b(?P<from>(?:[^.;]|\.(?!\s+[А-Я]|\s*$))*?)\bсе\s+(?:заменя|заменят|счита|считат)\b"
)
#: A parenthetical aside after a citation, the list of articles going on after it: "по чл.
#: 6, ал. 3 (включително …), чл. 7, ал. 4 и чл. 9, ал. 3 от закона"
_ASIDE_IN_LIST_RE = re.compile(r"\s*\([^()]{1,120}\)\s*(?:,|\bи\b|\bили\b)\s*(?=чл\.|член\b)")
#: (or "чл. 44, втори параграф, буква „б“", ЗББР, ПЗР § 5, of Регламент (ЕО) № 1083/2006)
_EU_PARAGRAPH_RE = re.compile(r"(?:чл\.|член)\s*\d+\w*,\s*(?:[а-я]+\s+)?параграф")
_BARE_ART_RE = re.compile(r"(?:(?<=съгласно )|(?<=по )|(?<=на ))(\d+[а-я]\d*),\s*$")
#: "по чл. 387, ал. 3, предложение първо, 388, ал. 1 и 391" (НК чл. 396): after a
#: "предложение" or "изречение" the list of articles goes on without "чл."
_BARE_ART_AFTER_RE = re.compile(r"(?:предложение|изречение)\s+\w+,\s*(\d+[а-я]?),\s*$")
#: "по смисъла на т. 60, раздел 2.4, глава втора от „Насоки …“": a foreign numbering
#: "с буква „д“ след буквения индекс" (ЗУЗСО чл. 15, ал. 1): a letter of an index or a code
_INDEX_LETTER_RE = re.compile(r"\s+(?:след|пред|към|в)\s+(?:\w+\s+){0,2}(?:индекс|код|означени)")
_FOREIGN_PART_RE = re.compile(r"\s*,\s*(?:раздел|глава|част)\s+\d+\.\d")
#: "В част V, буква „а“, т. 1 кредиторът следва да посочи …" (ЗПК, приложения № 2 и 3): a
#: part of a form the annex sets out; its points and letters are no units of the act
_FORM_PART_BEFORE_RE = re.compile(r"(?<![\w])(?:[Чч]аст|[Рр]аздел)\s+[IVXLCІ]+[А-Я]?\s*,\s*$")
#: "букви е) и ж) от т. 4" (ЗЗДН ДР § 1, т. 5): letters of a point named after them
_LETTERS_OF_POINT_RE = re.compile(
    r"\s+(?:от|на)\s+(?:т\.|точка)\s*(?P<n>\d+)(?P<s>[а-я]?)(?![\dа-я])"
    r"(?!\s*,?\s*(?:ал\.|алинея|т\.|б\.|буква|§|чл\.))(?!\s+(?:от|на)\s)"
)
#: A double letter ("буква „гг“") after a citation that names no буква: no подбуква of a
#: unit we know ("чл. 1, ал. 1, буква „гг“ на FATCA споразумението"). The citation is
#: kept, as unresolved, not misread.
_DOUBLE_LETTER_RE = re.compile(r",?\s*(?:буква|б\.)\s*„[а-я]{2}“")


@dataclass(frozen=True)
class RefMatch:
    start: int
    end: int
    quote: str
    kind: ReferenceKind
    act: str  # registry slug, the citing act's slug (self), or UNRESOLVED
    act_text: str | None
    path: Path


#: The zones of §§; one law numbers its §§ in one sequence across them (ПР and ЗР; ДР and
#: ПЗР)
_ALL_ZONES = ("dr", "pr", "zr", "pzr", "pdr", "dzr")


def _in_form_list(src: Path) -> bool:
    """A unit of a form's list: a row without a number of the annex, and a point under it
    (``pril-7a/red-1/t-8``), no table's (its rows hold no lists of their own but notes)."""
    return (
        len(src) >= 3
        and src[0].t == "annex"
        and src[1].t == "row"
        and src[2].t == "item"
        and not any(s.t == "col" for s in src)
    )


def _complete(src: Path, cited: Path) -> Path:
    """Complete a same-act relative citation from the citing unit's path."""
    if not cited or not src:
        return cited
    r = seg_rank(cited[0])
    if cited[0].t == "sec" and cited[0].zone is None and src[0].t == "sec" and src[0].zone:
        # a bare "§ 2, т. 1" inside the ПЗР is that zone's § 2 (each zone numbers its own §§)
        return (cited[0].model_copy(update={"zone": src[0].zone}), *cited[1:])
    if r <= 0:
        return cited
    if in_annex(src):
        # "… разходи по т. 5" (ППЗОП, приложение № 1, т. 1): a point of the annex; its
        # paths nest fully, through its части and раздели
        keep = [s for s in src if seg_rank(s) < r]
        # "… посочено(и) в точка 1" in приложение № 1, буква „е“, т. 2 (ЗПИИАНМППРМИЗ): a
        # point beside the citing one, under the буква that holds them both
        if cited[0].t == "item" and len(src) > 1 and src[-1].t == "item" and src[-2].t == "letter":
            keep = list(src[:-1])
        if cited[0].t == "item" and _in_form_list(src):
            # "… в недопустимите сектори, посочени в т. 1 – 11 от настоящата декларация"
            # (ППЗФИ, приложение № 7а): a point of the form's list that holds the citing one
            # (murtvi.parse.structure._form_lists)
            keep = list(src[:2])
        return (*keep, *cited)
    prefix = [s for s in src if 0 <= seg_rank(s) < r]
    if not prefix:
        return cited
    return (*prefix, *cited)


_NO_DOT_CIT_RE = re.compile(r"(?<![а-яА-Я])(ал|чл)\s(?=\d)")
_NOTE_BEFORE_ACT_RE = re.compile(r"\s*\((?:отм|изм|нов|доп|обн|ДВ)\.?[^()]*\)")


_PROMULGATED_RE = re.compile(r"\s*\(обн\.,?\s*ДВ,?\s*бр\.\s*(\d+)\s+от\s+(\d{4})\s*г")


def _by_promulgation(
    text: str, tail: tuple[str, str | None, int, bool], registry: Registry
) -> tuple[str, str | None, int, bool]:
    """The act a citation names with its promulgation: "чл. 34 от Административнопроцесуалния
    кодекс (обн., ДВ, бр. 90 от 1979 г.; …)" (ЗМ 1998, ПЗР § 7, as ДВ бр. 30/2006 renamed
    every „Закона за административното производство“): the issue is of the act cited, the
    name of its successor (AI review round 4). The act cited is then not one we hold."""
    m = _PROMULGATED_RE.match(text, tail[2])
    named = registry.get(tail[0]) if tail[0] in registry else None
    if m is None or named is None or named.promulgated is None or not named.promulgated.verified:
        return tail
    issue = (int(m.group(1)), int(m.group(2)))
    if (named.promulgated.number, named.promulgated.year) == issue:
        return tail
    # not another act of that issue: one ДВ issue promulgates several (бр. 112/1995: the
    # ЗОВСРБ and the ЗВО; ЗДСл ПЗР § 13); the act the name stood for then is not known
    return (UNRESOLVED, tail[1], tail[2], False)


#: "… от Общите принципи по приложение № 2": a document named, then the annex that holds it
_OF_ANNEX_DOC_RE = re.compile(
    r"\s*,?\s*(?:от|на)\s+(?P<doc>[А-Я][а-я]+(?:\s+[а-я]+){0,6}?\s+(?:по|към|в|съгласно)\s+"
    r"[Пп]риложение(?:то)?(?:\s+№\s*\d+[а-я]?)?)"
)
#: A run of citations that ends in an EU act: "чл. 43 (1), (3) и (4), чл. 44 (1) и (2) и чл.
#: 46 (1) и (2) от Регламент (ЕС) № 528/2012"
_EU_RUN_RE = re.compile(
    r"((?:(?:чл\.|членове)\s*\d+[а-я]?(?:\s*\(\d+\))*(?:\s*(?:,|\bи\b|\bили\b|–|-)\s*"
    r"(?:\(\d+\))?)*)+)\s*(?:от|на)\s+(?P<act>(?:Регламент|Директива|Регламента|Директивата)"
    r"\b[^,;]*)"
)


def _act_before_exception(
    text: str, pos: int, registry: Registry, self_slug: str
) -> tuple[str, str | None] | None:
    """The act named right before ", с изключение на" that leads into a citation: "глава ХV
    „Дружество“ от Закона за задълженията и договорите, с изключение на чл. 359, ал. 2"
    (ЗДКИСДПКИ): its articles, not the citing act's."""
    m = re.search(r",\s*с\s+изключение\s+на\s+$", text[:pos])
    if m is None:
        return None
    # "за който се прилага Законът за задълженията и договорите, с изключение на чл. 359"
    # (ЗДКИСДПКИ чл. 194а, ал. 1, т. 2): the act's name in the nominative, with no "от"
    for mn in re.finditer(
        r"(?<!\w)(?=(?:Законът|Кодексът)\s)", text[max(0, m.start() - 160) : m.start()]
    ):
        at = max(0, m.start() - 160) + mn.start()
        nm = registry.match_at(text, at)
        if nm is not None and nm.end == m.start() and nm.slug != self_slug:
            return nm.slug, nm.text
    for lk in reversed(list(re.finditer(r"\s+(?:от|на)\s+(?=[А-Я])", text[: m.start()]))):
        if re.search(r"по\s+смисъла$", text[: lk.start()]):
            # "за туристически пакети по смисъла на Закона за туризма, с изключение на чл. 47,
            # ал. 7" (ЗЗП чл. 46, т. 7): an act named for a term, not for its provisions
            break
        t = _act_tail(text, lk.start(), registry, self_slug)
        if t is not None and t[2] == m.start() and not t[3]:
            return t[0], t[1]
        if m.start() - lk.start() > 160:
            break
    return None


#: "… и Регламент (ЕС) 2016/679", ", Закона за …": another act named after one
_ANOTHER_ACT_RE = re.compile(
    r"\s*(?:,|\bи\b|\bили\b)\s*(?:Закона|Кодекса|Регламент|Директива|Наредба|Правилника|"
    r"Конвенция|Договора)\b"
)


def _act_tail(
    text: str, pos: int, registry: Registry, self_slug: str
) -> tuple[str, str | None, int, bool] | None:
    """Act designation right after a citation: (slug, text, end, is_self)."""
    m = _LINK_RE.match(text, pos)
    if not m:
        # "съгласно чл. 346 ДФЕС": an acronym straight after the citation
        ma = re.match(r"\s+(?=[А-Я]{2,}[а-я]?[А-Я]*(?![\w-]))", text[pos:])
        if ma is None:
            # "наредбата по чл. 28, ал. 8 Закона за насърчаване на заетостта" (ЗТМТМ чл. 59,
            # ал. 2): the act's name straight after the citation, its "от" left out
            mg = re.match(r",?\s+(?=(?:Закона|Кодекса)\s+(?:за|на)\s)", text[pos:])
            if mg is not None:
                at = pos + mg.end()
                got: tuple[str, str | None, int, bool] | None = None
                if nm := registry.match_at(text, at):
                    got = nm.slug, nm.text, nm.end, nm.slug == self_slug
                elif (on := registry.match_outside(text, at)) is not None:
                    got = on[1] or UNRESOLVED, on[0], at + len(on[0]), False
                elif mu := _UNKNOWN_ACT_RE.match(text, at):
                    got = UNRESOLVED, mu.group(0).strip(), at + len(mu.group(0).rstrip()), False
                if (
                    got is not None
                    and mg.group(0).startswith(",")
                    and _ANOTHER_ACT_RE.match(text, got[2])
                ):
                    # "при условията на чл. 251б – 251и, Закона за защита на личните данни
                    # и Регламент (ЕС) 2016/679" (ЗЕС чл. 73, ал. 4, т. 1, б. „г“; AI
                    # review round 5): a list of what applies, the act one more member
                    return None
                if got is not None:
                    return got
            return None
        at = pos + ma.end()
        if nm := registry.match_at(text, at):
            return nm.slug, nm.text, nm.end, False
        mu = re.match(r"[А-Я]{2,}[а-я]?[А-Я]*", text[at:])
        assert mu is not None
        return UNRESOLVED, mu.group(0), at + mu.end(), False
    at = m.end()
    if ms := _SELF_RE.match(text, at):
        return self_slug, ms.group(0), ms.end(), True
    if (mb := _BASIS_LAW_RE.match(text, at)) is not None:
        # "по чл. 79, ал. 8 от закона" in a правилник (ППЗДДС чл. 67, ал. 1): the law it
        # implements, the registry's basis
        basis = next((a.basis for a in registry.acts if a.slug == self_slug), None)
        if basis:
            return basis, mb.group(0), mb.end(), False
    if mf := _FORMER_ACT_RE.match(text, at):
        return UNRESOLVED, mf.group(0).strip(), at + len(mf.group(0).rstrip()), False
    if (mc := _CURRENT_ACT_RE.match(text, at)) and (nm := registry.match_at(text, mc.end())):
        return nm.slug, nm.text, nm.end, False
    if nm := registry.match_at(text, at):
        if (
            re.match(r"(?:Закона?|Кодекса?)\s+(?:за|на)\s", nm.text)
            and (ml := _LONGER_TITLE_RE.match(text, nm.end)) is not None
            and ml["w"] not in _NOT_TITLE
        ):
            # "по смисъла на чл. 1, ал. 4 от Закона за статистиката на вътресъюзната търговия
            # със стоки" (ЗЗМФОЩПЗН ДР § 1, т. 6): a longer title the registry does not hold,
            # not the Закона за статистиката
            return UNRESOLVED, nm.text + ml.group(0), ml.end(), False
        if (my := _ACT_YEAR_RE.match(text, nm.end)) is not None:
            p = registry.get(nm.slug).promulgated
            if p is not None and int(my.group(1)) != p.year:
                # "по чл. 33, ал. 2 – 4 от Кодекса на труда от 1951 г." (КТ чл. 352, ал. 1,
                # т. 8): an earlier act with the same title, not the one in the registry
                return UNRESOLVED, nm.text + my.group(0), my.end(), False
        return nm.slug, nm.text, nm.end, False
    if (on := registry.match_outside(text, at)) is not None:
        # "… и глава шеста на Закона за концесиите" (ЗУЧК чл. 8м, ал. 4): a law in force the
        # corpus does not hold, by its full name; or a registry act spelt otherwise
        # ("Наказателнопроцесуалния кодекс")
        return on[1] or UNRESOLVED, on[0], at + len(on[0]), False
    if mu := _UNKNOWN_ACT_RE.match(text, at):
        return UNRESOLVED, mu.group(0).strip(), at + len(mu.group(0).rstrip()), False
    if (mn := re.match(r"наредбата(?![\w-])", text[at:])) is not None and next(
        (a.kind for a in registry.acts if a.slug == self_slug), "zakon"
    ) not in ("naredba",):
        # "чл. 28а, 28б и 28в от наредбата – с глоба …" (ЗЧАВ чл. 34е, т. 6): in a law, „от
        # наредбата“ names a наредба the text spoke of, never the law
        return UNRESOLVED, "наредбата", at + mn.end(), False
    return None


#: a lower-case word after a registry title that goes on with the title ("… на вътресъюзната
#: търговия със стоки"); the words that do not
_LONGER_TITLE_RE = re.compile(
    r"\s+на\s+(?P<w>[а-я]{3,})(?:\s+(?!(?:се|са|е|и|или|както|по|при|от)\s)[а-я]+){0,4}(?=[\s,;.)]|$)"
)
_NOT_TITLE = frozenset({"територията", "основание", "срок", "сила", "лицата", "лице"})


_ACT_YEAR_RE = re.compile(r"\s+от\s+(\d{4})\s+г\.")
#: "закона" in lower case after a citation, in an act made under a law ("правилник за
#: прилагане"): "по чл. 176в, ал. 7 от закона за освобождаване …" is that law's article
#: (an act's own name starts with a capital, "от Закона за …")
_BASIS_LAW_RE = re.compile(r"закона(?![\w-])")
_REPEAL_CTX_RE = re.compile(r"\bотмяна(?:та)?\s+на\b", re.IGNORECASE)
#: "по досегашния ред": a transitional provision on the order before this act
_OLD_ORDER_RE = re.compile(r"\bпо\s+досегашния\s+ред\b", re.IGNORECASE)
_COMMA_ABBR_RE = re.compile(r"(?<=\d,\s)(ал|т),(?=\s\d)")
#: "параграф 17, т. 37 относно чл. 264а и т. 39 относно чл. 273б, които влизат в сила …"
#: (ЗПФИ, ПЗР § 42, т. 4): the article a point of an amending § is "about" is one of the act
#: that § amends
_ABOUT_RE = re.compile(
    r"(?:параграф\s+\d+[а-я]?(?:,\s*т\.\s*\d+[а-я]?)?|\bт\.\s*\d+[а-я]?)\s+относно\s+$"
)
#: "делата за престъпления от общ характер по чл. 201 – 205, чл. 212, ал. 1 – 4, чл.
#: 212а, 226, …" (НПК чл. 35, ал. 3): crimes are defined only in the Наказателния кодекс,
#: so an article cited after "престъпление(я) … по", with no act named, is an article of НК
#: НК's special part ("Особена част", чл. 95 onward) defines the crimes
_NK_SPECIAL_PART = 95
_CRIME_CTX_RE = re.compile(
    r"\bпрестъплени(?:е|я|ето|ята)\b(?:\s+(?!по\b|списъ)[^\s.;:,]+){0,5}\s+по\s+"
    # possessive: a long list ("по чл. 95 - 110, 115, 116, …", НПК чл. 35, ал. 2) must not
    # be tried every way its numbers and spaces can be split
    r"(?:чл\.|ал\.|т\.|б\.|буква\b|букви\b|или\b|и\b|\d+[а-я]?(?![\dа-я])|„[а-я]“|[–-]|,|\s+)*+$",
    re.IGNORECASE,
)
_CRIMINAL_CODE = "Наказателния кодекс"


def _clause_start(text: str, pos: int) -> int:
    """Start of the clause holding ``pos``: after the last ";" or sentence end."""
    return max(_sentence_start(text, pos), text.rfind(";", 0, pos) + 1)


def _sentence_start(text: str, pos: int) -> int:
    ends = [m.end() for m in re.finditer(r"[;:]|\.\s+(?=[А-Я])", text[:pos])]
    return ends[-1] if ends else 0


#: Parts of an act listed with the articles of a list ("…, чл. 231, ал. 3 и 4, разпоредбите
#: относно преобразуване съгласно глава шестнадесета, раздел II и раздел V от Търговския
#: закон", ЗВПКИИП ДР § 3; "с изключение на чл. 116 и чл. 117, ал. 2 и 3, и глава шеста на
#: Закона за концесиите", ЗУЧК чл. 8м, ал. 4): the act after them closes the list
#: "Този закон отменя чл. 1 – 24, чл. 48 – 115, допълнителните разпоредби и преходните и
#: заключителните разпоредби на Закона за закрила при безработица …" (ЗНЗ ПЗР § 5, ДВ бр.
#: 112/2001): zones of an act close the list too
_ZONES_OF = (
    r"(?:допълнителн|преходн|заключителн)\w*(?:\s+и\s+(?:допълнителн|преходн|заключителн)\w*)?"
    r"\s+разпоредб\w*"
)
_PARTS_THEN_ACT_RE = re.compile(
    r"\b(?:(?:глава|глави|раздел|раздели|дял|дялове|част|части)\s+(?:№\s*)?[\wІ„“-]+"
    r"(?:\s*(?:,|\bи\b|\bили\b|–|-)\s*(?:(?:глава|глави|раздел|раздели|дял|част)\s+)?"
    r"(?:№\s*)?[\wІ„“-]+)*|" + _ZONES_OF + r"(?:\s*(?:,|\bи\b)\s*" + _ZONES_OF + r")*)"
    r"(?=\s*,?\s+(?:от|на)\s)"
)


#: What may stand between a citation and the parts that close its list: "и", a comma,
#: "разпоредбите относно преобразуване съгласно"
_LIST_GAP_RE = re.compile(
    r"(?:\s|,|\bи\b|\bили\b)*"
    r"(?:(?:разпоредбите|правилата)\s+(?:относно|за)\s+[^,;:]{0,80}?\s+(?:съгласно|по|на|в|от)\s+)?"
)
_DECIMALS_RE = re.compile(r"(?:\.\d+)+")
#: "Системата за транслитерацията на българските букви с латински букви е, както следва:"
#: (ЗТ чл. 4): "букви" before a lone unquoted letter that starts no list is the word
_LONE_LETTER_RE = re.compile(
    r"букви\s+[а-я](?![а-яА-Я)])(?!\s*(?:,|\bи\b|\bили\b|[–-])\s*[„\"]?[а-я](?![а-яА-Я]))"
)


_KINDS = ("закон", "кодекс", "наредба", "правилник", "регламент", "директива")


def _same_kind(
    other: tuple[str, str | None] | None, same: str, registry: Registry
) -> tuple[str, str | None] | None:
    """The act cited before, when "от същия закон/същата наредба" can name it: "… от
    Наредбата за условията … по чл. 30а от Закона за медицинските изделия …, чл. 34, ал. 1,
    т. 2 от същата наредба" (ЗМДВИПОРНСМГ чл. 14) is the наредба's, not the law's."""
    if other is None:
        return None
    word = same.rsplit(maxsplit=1)[-1].lower()
    if word not in _KINDS:
        return other  # "акт": any act
    name = other[1] or ""
    if other[0] in registry and other[0] != UNRESOLVED:
        name = registry.get(other[0]).title
    if any(w.lower().startswith(word) for w in name.split()[:4]):
        return other
    # a law cited by its acronym ("ЗОП") is a закон or a кодекс; trust it for those
    if word in ("закон", "кодекс") and re.fullmatch(r"[А-Я]{2,}[а-я]?[А-Я]*", name):
        return other
    return None


#: what a list of article numbers is made of: "чл. 48 – 115, "
_LIST_ONLY_RE = re.compile(r"(?:\s++|,|\bи\b|\bили\b|[–-]|\d++[а-я]?|чл\.|ал\.|т\.|б\.|§)*+")


def _closed_by_parts(text: str, pos: int) -> bool:
    """Whether the list a citation ends at ``pos`` is closed by parts of an act named
    right after them, nothing but more numbers in between: "Този закон отменя чл. 1 – 24,
    чл. 48 – 115, допълнителните разпоредби и преходните и заключителните разпоредби на
    Закона за закрила при безработица …" (ЗНЗ ПЗР § 5): every number is that act's, even
    where the citing act has an article of that number. Only in a repeal: a law does not
    repeal its own articles by naming another act after them."""
    if not _REPEALS_RE.search(text, _sentence_start(text, pos), pos):
        # "… с изключение на чл. 116 и чл. 117, ал. 2 и 3, и глава шеста на Закона за
        # концесиите" (ЗУЧК чл. 8м, ал. 4): outside a repeal an own unit stays own
        return False
    mp = _PARTS_THEN_ACT_RE.search(text, pos)
    return mp is not None and _LIST_ONLY_RE.fullmatch(text, pos, mp.start()) is not None


_REPEALS_RE = re.compile(r"\b(?:отменя(?:т)?|се\s+отменят|отменят\s+се)\b", re.IGNORECASE)


def _next_act(
    text: str,
    pos: int,
    registry: Registry,
    self_slug: str,
    same: tuple[str, str | None] | None = None,
) -> tuple[str, str | None] | None:
    """The foreign act that closes the list a citation is part of, in the same sentence:
    named after the next citation that names an act, "от същия закон" after it (``same``,
    the act cited before), or named after parts of it ("глава шеста на Закона за …") with
    no citation in between: (slug, text)."""
    stop = len(text)
    if (ms := re.compile(r"[;:]|\.(?:\s+[А-Я]|$)").search(text, pos)) is not None:
        stop = ms.start()

    def parts_act(a: int, b: int) -> tuple[str, str | None] | None:
        for mp in _PARTS_THEN_ACT_RE.finditer(text, a, b):
            if not _LIST_GAP_RE.fullmatch(text, a, mp.start()):
                # "… нарушения по чл. 30, ал. 2, т. 1 – 4, за влезли в сила актове … по реда
                # на глава седма от Административнопроцесуалния кодекс" (ЗРАСРБ чл. 32, ал.
                # 10): the list ended before; the parts are of another sentence part
                return None
            tail = _act_tail(text, mp.end(), registry, self_slug)
            if tail is None:
                continue
            if tail[3] or tail[0] == self_slug:
                return None
            return tail[0], tail[1]
        return None

    k = _KW_START.search(text, pos, stop)
    at = pos
    while k is not None:
        cm = parse_citation(text, k.start())
        if cm is None:
            k = _KW_START.search(text, k.end(), stop)
            continue
        if (got := parts_act(at, k.start())) is not None:
            return got
        at = cm.end
        tail = _act_tail(text, cm.end, registry, self_slug)
        # "по чл. 4, ал. 2, т. 1.1.2 от същия закон" (ЗХУ, ПЗР § 7, ал. 4): a foreign
        # decimal numbering before the act
        after = cm.end + (md.end() - md.start() if (md := _DECIMALS_RE.match(text, cm.end)) else 0)
        if tail is None and (msa := _SAME_ACT_RE.match(text, after)) is not None:
            # "… по чл. 5, ал. 2, т. 1 – 6, т. 7, предложение първо, т. 10 – 13 и 17 от същия
            # закон" (ЗЕЕ чл. 30а, ал. 1, after a citation of the ЗОП); with no act cited
            # before, an act the sentence named ("приетите със Закона за бюджета …")
            return _same_kind(same, msa.group(0), registry) or (
                UNRESOLVED,
                msa.group(0).strip(" ,"),
            )
        if tail is None and (
            (ma := _OWN_ANNEX_PARTS_RE.match(text, cm.end)) is not None
            or (ma := _OF_ANNEX_RE.match(text, cm.end)) is not None
            or (ma := _LATER_ANNEX_RE.match(text, cm.end)) is not None
        ):
            # "… по т. 2 или по т. 1 и 2 от раздел ІІ, буква „А“ на приложение № 1 към Кодекса
            # за застраховането" (ЗЗО чл. 83, ал. 1): the list closes with an annex; its first
            # point is the annex's too, never the citing act's
            annex = ma.groupdict().get("annex") or ma.group(0)
            return UNRESOLVED, annex.strip(" ,")
        if tail is None:
            k = _KW_START.search(text, cm.end, stop)
            continue
        if tail[3] or tail[0] == self_slug:
            return None
        return tail[0], tail[1]
    return parts_act(at, stop)


#: A unit named relative to another after the citation: "по буква „б“ на предходната
#: алинея", "по ал. 1 на предходния член", "по букви „а“ и „б“ на алинеи 3 и 4" (НК)
_REL_AFTER_RE = re.compile(
    r"\s+(?:на|от)\s+(?:(?:предходн(?:ия|ата))\s+(?P<unit>член|алинея)\b|"
    r"(?:алинеи|алинея|ал\.)\s*(?P<paras>\d+[а-я]?(?:\s*(?:,|и)\s*\d+[а-я]?)*)\b"
    # "по т. 3 на ал. 1 от предходния член" (Конституция чл. 150, ал. 1)
    r"(?P<prev>\s+(?:на|от)\s+предходния\s+член\b)?|"
    # "след вземанията по т. 6 на чл. 136", "съгласно ал. 3 на чл. 244" (ЗЗД, 1950)
    r"(?P<kw>чл\.|член|§)\s*(?P<art>\d+)(?P<art_s>[а-я])?(?![а-я\d])(?!\s*,?\s*(?:ал\.|т\.|б\.|буква|алинея|точка))"
    r"(?!\s+(?:от|на)\s+(?:[А-Я]|същ)))"
)
#: "Ако деецът след деянието по предходния член …, наказанието е:" (НК чл. 343а, ал. 1)
PREVIOUS_ARTICLE_RE = re.compile(r"\b(?:по|на)\s+предходния\s+член\b")


def previous_article(art: Segment, exists: Callable[[Path], bool]) -> Path | None:
    """The article before ``art`` among those that ever existed (чл. 343 before 343а)."""
    for s in range(art.s - 1, -1, -1):
        if exists(p := (Segment(t="art", n=art.n, s=s),)):
            return p
    for n in range(art.n - 1, max(art.n - 50, 0), -1):
        for s in range(30, -1, -1):
            if exists(p := (Segment(t="art", n=n, s=s),)):
                return p
    return None


#: "… (само размерът на капитала) и точка 6 на чл. 115": the article of a list of points
_POINTS_LIST_OF_RE = re.compile(
    r"\s*(?:\([^()]{0,80}\))?\s*и\s+(?:т\.|точка|точки)\s*\d+[а-я]?\s+(?:на|от)\s+"
    r"(?:чл\.|член)\s*(?P<art>\d+)(?P<art_s>[а-я])?(?![а-я\d])(?!\s*,?\s*(?:ал\.|алинея))"
)


def _relative_bases(
    m: re.Match[str], src: Path, exists: Callable[[Path], bool] | None
) -> list[Path]:
    if m.group("art"):
        s = letter_index(m.group("art_s")) if m.group("art_s") else 0
        if m.group("kw") == "§":
            # "Точки 1 – 4 на § 9 влизат в сила …" (КТ, ЗР § 17): a § of the citing § zone
            if not src or src[0].t != "sec":
                return []
            return [(Segment(t="sec", n=int(m.group("art")), s=s, zone=src[0].zone),)]
        return [(Segment(t="art", n=int(m.group("art")), s=s),)]
    if not src or src[0].t != "art":
        return []
    art = src[0]
    if m.group("prev"):
        got = previous_article(art, exists) if exists is not None else None
        if got is None:
            return []
        art = got[0]
    if m.group("paras"):
        nums = re.findall(r"(\d+)([а-я]?)", m.group("paras"))
        return [(art, Segment(t="para", n=int(n), s=letter_index(x) if x else 0)) for n, x in nums]
    if m.group("unit") == "член":
        prev = previous_article(art, exists) if exists is not None else None
        return [prev] if prev is not None else []
    if len(src) > 1 and src[1].t == "para" and src[1].n > 1:
        return [(art, Segment(t="para", n=src[1].n - 1))]
    return []


def _lost_dash_arts(quote: str, n: int, exists: Callable[[Path], bool]) -> list[Path] | None:
    """The articles a – b of a list member „ab“ whose dash was lost, when the act has both,
    and the members before and after it in the list lie below a and above b."""
    m = re.search(rf"(\d+)[а-я]?\s*,\s*{n}\s*,\s*(\d+)", quote)
    if m is None:
        return None
    digits = str(n)
    for k in range(1, len(digits)):
        a, b = int(digits[:k]), int(digits[k:])
        if digits[k] == "0" or not int(m.group(1)) < a < b < int(m.group(2)) or b - a > 30:
            continue
        arts = [(Segment(t="art", n=x),) for x in range(a, b + 1)]
        if exists(arts[0]) and exists(arts[-1]):
            return [q for q in arts if exists(q)]
    return None


def _same_number(a: Segment, b: Segment) -> bool:
    """The same article, or the same § whatever part of its act it was placed in."""
    return (a.t, a.n, a.s, a.sup) == (b.t, b.n, b.s, b.sup) and (a.t == "sec" or a == b)


#: A run of words in capitals that cites an article ("… ПО ЧЛ. 96, АЛ. 2 И 3 ОТ ЗАКОНА ЗА …")
_CAPS_CITING_RE = re.compile(
    r"(?<![А-Яа-я])(?:[А-Я„“][А-Я„“\-]*[,.]?\s+|\d+[а-я]?[,.]?\s+)*"
    r"ЧЛ\.\s*\d+(?:[,.]?\s+(?:[А-Я„“][А-Я„“\-]*|\d+[а-я]?)[,.;]?)*"
)


_COMMA_AND_ART_RE = re.compile(r"(\bал\.\s*\d+[а-я]?), и (\d+[а-я]?,\s*ал\.)")


def extract_refs(
    text: str,
    *,
    act: str,
    src: Path,
    registry: Registry,
    exists: Callable[[Path], bool] | None = None,
    bases: tuple[Path, ...] = (),
    names_crimes: Callable[[Path], bool] | None = None,
    sibling: tuple[str, str | None] | None = None,
    basis_has: Callable[[Path], bool] | None = None,
    crimes_of: tuple[str, str | None] | None = None,
) -> list[RefMatch]:
    """All references in one unit's normalized text, in order of appearance.

    ``bases`` are the units the enclosing lead-in cites ("5. член 67: а) алинея 4 …",
    "Контролът по ал. 1, т. 2, букви „г“ и „д“ …: 1. … по буква „г“"): an elliptical
    citation that names no unit from the citing unit is read against them, when exactly
    one reading names a unit that ever existed.

    ``names_crimes`` (optional) tells whether a unit of this act names crimes itself
    ("престъпление по чл. 114а – 114с, …"): a crime cited by a paragraph of such a unit
    is cited through this act, not as a crime of the Наказателния кодекс.

    ``sibling`` (optional) is the other act the previous sibling point names: a citation
    naming no act whose units this act never had is that act's.

    ``crimes_of`` (optional) is the act of the crimes the lead-in of the citing point lists
    ("… обвиняем за престъпление по: 1. членове 114а – 114т; …"): an article cited without
    an act is that act's, whether or not this act has an article of that number.

    ``exists`` (optional) tells whether a unit of this act ever existed. It settles
    elliptical continuations: in "мерките по ал. 1, т. 1 и 2 …, мерките по т. 3"
    the bare "т. 3" continues "ал. 1" rather than the citing unit, when only that
    reading names a real unit.

    ``basis_has`` (optional) tells whether the law a правилник implements has a unit on
    the day of the citing text. "чл. 99, ал. 7" of a правилник whose own чл. 99 never had
    an ал. 7 is the law's, when the law's чл. 99 has one that day.
    """
    original = text
    # "ЧАСТ Ж ИНФОРМАЦИЯ, КОЯТО ПРЕДОСТАВЯТ ЦЕНТРАЛНИТЕ ОРГАНИ ЗА ПОКУПКИ ПО ЧЛ. 96, АЛ. 2 И 3 ОТ
    # ЗАКОНА ЗА ОБЩЕСТВЕНИТЕ ПОРЪЧКИ" (ППЗОП, приложение № 3): a heading set in capitals cites
    # as the same words in lower case would; the same length, so every offset stays
    text = _CAPS_CITING_RE.sub(lambda m: m.group(0).lower(), text)
    # "в нарушение на чл. 12, ал. 3, и 13, ал. 1 от Закона за събранията …" (НК чл. 174а, ал.
    # 2): the comma before „и“ joins two articles as „и“ alone does
    text = _COMMA_AND_ART_RE.sub(r"\1 и  \2", text)
    # "по чл. 90, ал 2, т. 4" (ЗЕС чл. 93, ал. 1): the dot of „ал.“ left out; the same
    # length, so every offset into the text stays
    text = _NO_DOT_CIT_RE.sub(r"\1.", text)
    basis = next((a.basis for a in registry.acts if a.slug == act), None)

    def law_para(path: Path) -> bool:
        """An алинея (or a точка under it) the правилник's own article never had, which
        its law's article of that number has on the citation's day; also a точка or буква
        its own алинея never had: "вписани в регистъра по чл. 19, ал. 1, т. 3 и 4" (ППЗФИ чл.
        19а, ал. 1, т. 4, ДВ бр. 67/2021): the правилник's чл. 19, ал. 1 has no points, the
        register of ЗФИ чл. 19, ал. 1 has."""
        if (
            basis is None
            or exists is None
            or basis_has is None
            or len(path) < 2
            or path[0].t != "art"
            or path[1].t != "para"
            or not exists(path[:1])
        ):
            return False
        missing = next((k for k in range(2, len(path) + 1) if not exists(path[:k])), None)
        return missing is not None and basis_has(path)

    # "за лицата по чл. 69а – 15,8 на сто" (КСО чл. 6, ал. 1, т. 2, б. „а“): a rate after a
    # dash is no range end; masked, offsets kept
    text = _RATE_AFTER_DASH_RE.sub(lambda m: "#" * len(m.group(0)), text)
    # "по чл. 154 и/или 156 и/или 157а от закона" (ППЗДДС чл. 113, ал. 19): a list
    text = _AND_OR_RE.sub(lambda m: m.group(0).replace("и/или", "и    "), text)
    # "по чл. 69, ал. 2, т. 1, съответно ал. 3, т. 1 и 6" (КЗ чл. 31, ал. 3, т. 4): the
    # алинея after "съответно" is of the article cited before; masked, offsets kept
    text = _RESPECTIVELY_RE.sub(lambda m: " " * len(m.group(0)), text)
    # "по чл. 6, ал, 2, т. 3" (ЗПФИ чл. 9, ал. 2, ДВ бр. 99/2025): a comma typed for the
    # abbreviation's full stop between two designators; read as "ал. 2", offsets kept
    text = _COMMA_ABBR_RE.sub(r"\1.", text)
    # „Националната компания „Железопътна инфраструктура“ (НК „ЖИ“)“, „по ал. 1 на НК „ЖИ““
    # (ЗЖТ): an abbreviation followed by a quoted name is a company's, not an act's (НК);
    # masked, offsets kept
    for nm in registry.find_all(text):
        if nm.text.isupper() and re.match(r"\s*„", text[nm.end :]):
            text = text[: nm.start] + "#" * (nm.end - nm.start) + text[nm.end :]
    out: list[RefMatch] = []
    #: citations whose list went on with articles after an алинея („по чл. 15г, ал. 2, 15б,
    #: 15в и 16“): the start of each
    art_runs: set[int] = set()
    prev_same: Path | None = None
    prev_same_at = 0
    same_hist: list[tuple[Path, int]] = []  # this act's units cited so far, with their start
    last_art: Segment | None = None  # the article of the last citation, of any act
    last_cited_act: str | None = None
    last_path: Path | None = None  # the last unit the previous citation named
    last_other: tuple[str, str | None] | None = None
    #: the article last cited from another act, with that act
    last_other_art: tuple[Segment, str, str | None] | None = None
    covered: list[tuple[int, int]] = []
    redirected = [m.span("from") for m in _REDIRECT_RE.finditer(text)]
    eu_runs = [(m.start(), m.start("act"), m.group("act")) for m in _EU_RUN_RE.finditer(text)
               if re.search(r"\d[а-я]?\s*\(\d+\)", m.group(1))]  # fmt: skip
    pos = 0
    while (k := _KW_START.search(text, pos)) is not None:
        if any(a <= k.start() < b for a, b in redirected):
            pos = next(b for a, b in redirected if a <= k.start() < b)
            continue
        cm = parse_citation(text, k.start())
        if (
            cm is None
            or _LONE_LETTER_RE.match(text, k.start())
            or (
                _QUANTITY_RE.search(text, max(0, k.start() - 24), k.start())
                and text.startswith("точки", k.start())
            )
            or (
                is_subletter(cm.targets[0].start[0])
                and not any(s.t == "letter" and not is_subletter(s) for s in src)
            )
        ):
            # "по букви „аа“ и „бб“" (ДОПК, § 1, т. 3, б. „н“ ДР) names подбукви of the буква
            # that cites them; outside a буква, whose they are is not known
            pos = k.end()
            continue
        if (ma := _BARE_ART_AFTER_RE.search(text[: k.start()])) and cm.targets[0].start[
            0
        ].t == "para":
            synth = "чл. " + text[ma.start(1) :]
            shift = ma.start(1) - len("чл. ")
            if (cs := parse_citation(synth, 0)) is not None and (
                kd := re.compile(r"\d").search(text, ma.start(1))
            ) is not None:
                cm = replace(cs, end=cs.end + shift)
                k = kd
        elif (
            last_art is not None
            and cm.targets[0].start[0].t == "para"
            and _SAME_ART_AFTER_RE.search(text[: k.start()])
        ):
            # "чл. 162, ал. 3, предложение първо и ал. 4"; "чл. 294, ал. 4 във връзка с ал. 2"
            # (НПК чл. 35, ал. 2; чл. 194, ал. 6): an алинея of the article just cited
            cm = replace(cm, targets=tuple(
                Target((last_art, *t.start), (last_art, *t.end) if t.end else None)
                if t.start and t.start[0].t == "para" else t
                for t in cm.targets
            ))  # fmt: skip
        elif (
            last_path is not None
            and covered
            and last_cited_act == act
            and cm.targets[0].start
            and cm.targets[0].start[0].t in ("item", "letter")
            and _EXCEPT_RE.fullmatch(text[covered[-1][1] : k.start()])
            and any(seg_rank(x) < seg_rank(cm.targets[0].start[0]) for x in last_path)
        ):
            # "по чл. 18, ал. 4, т. 4, с изключение на буква „б“, подбукви „аа“ и „бб“"
            # (ЗПООПЗПЕС чл. 64, ал. 3, т. 1): the буква of the point just cited
            up = tuple(x for x in last_path if seg_rank(x) < seg_rank(cm.targets[0].start[0]))

            # only the units below it: "по ал. 1, с изключение на т. 11, 12, 15 и 16 и ал. 1а –
            # 1г" (ЗЗО чл. 45, ал. 2, ДВ бр. 115/2026): ал. 1а – 1г are the article's
            def above(t: Target, up: Path = up) -> Path:
                return tuple(x for x in up if seg_rank(x) < seg_rank(t.start[0]))

            cm = replace(cm, targets=tuple(
                Target((*above(t), *t.start), (*above(t), *t.end) if t.end else None)
                for t in cm.targets
            ))  # fmt: skip
        elif (mb := _BARE_ART_RE.search(text[: k.start()])) and cm.targets[0].start[0].t == "para":
            # "съгласно 143я10, ал. 9 и 10": an article number without "чл." (a drafting
            # slip); read it as the article rather than completing from the citing unit
            art = parse_citation("чл. " + mb.group(1), 0)
            if art is not None and art.targets[0].start[0].t == "art":
                k = mb
                aseg = art.targets[0].start
                # only the units under an article: "по 123р, ал. 17, чл. 123с, ал. 8, чл. 170,
                # ал. 9 …" (КСО чл. 123ч, ал. 2, т. 3, ДВ бр. 27/2026) names other articles too
                cm = replace(cm, targets=tuple(
                    Target((*aseg, *t.start), (*aseg, *t.end) if t.end else None)
                    if t.start and seg_rank(t.start[0]) > seg_rank(aseg[-1]) else t
                    for t in cm.targets
                ))  # fmt: skip
        end = cm.end
        if re.match(r"\.(?:\d|[A-ZА-Я]\.\d)", text[end : end + 4]) or _FOREIGN_PART_RE.match(
            text, end
        ):
            # "приложение I, част А, точки 5.2": a foreign numbering; so "т. 21.Б.325 от
            # Регламент (ЕС) № 748/2012" (ЗГВ чл. 19, ал. 6) and "по смисъла на т. 60, раздел
            # 2.4, глава втора от „Насоки …“" (ЗПЗП ДР § 1, т. 54)
            pos = end + 2
            continue
        if cm.targets[-1].start[-1].t == "letter" and _INDEX_LETTER_RE.match(text, end):
            # "… се означават с буква „д“ след буквения индекс на устройствената зона" (ЗУЗСО
            # чл. 15, ал. 1): a letter written into a zone's index, not a буква of a provision
            pos = end
            continue
        if md := _DOUBLE_LETTER_RE.match(text, end):
            end = md.end()
        # "съгласно чл. 4 (1), (2) и (3) и … чл. 5 (1) от Регламент (ЕС) 2017/852"; "чл. 65 (3)
        # от същия регламент" (ЗЗВВХВС чл. 35, ал. 1, т. 44; чл. 19а): an EU article's
        # paragraphs in brackets; Bulgarian acts write "ал." (precision sample, seed 20261230)
        eu_paren = None
        if cm.targets[-1].start[-1].t == "art" and (eu_paren := _EU_PAREN_RE.match(text, end)):
            end = eu_paren.end()
        # "чл. 80, ал. 7, изречение второ от ЗОП"; "букви „г“ „ж“ от ЗОП" (a dropped "и"):
        # the act named after them is still the act of the citation
        if (mskip := _BEFORE_ACT_RE.match(text, end)) and _LINK_RE.match(text, mskip.end()):
            tail = _act_tail(text, mskip.end(), registry, act)
            if tail is not None:
                end = mskip.end()
        if (mnote := _NOTE_BEFORE_ACT_RE.match(text, end)) and _act_tail(
            text, mnote.end(), registry, act
        ) is not None:
            # "по чл. 76г, ал. 1 (отм. – ДВ, бр. 95 от 2015 г.) от Закона за акцизите и
            # данъчните складове" (ЗВНАУА чл. 3, т. 2): a note on the unit before its act
            end = mnote.end()
        tail = _act_tail(text, end, registry, act)
        if tail is not None and tail[0] != UNRESOLVED:
            tail = _by_promulgation(text, tail, registry)
        if (
            tail is not None
            and cm.targets[0].start[0].t in ("para", "item")
            and re.match(r"\s*съгласно\s", text[end:])
        ):
            # "до регистъра по ал. 2 съгласно Закона за електронното управление" (ЗОАРАКСД
            # чл. 11, ал. 4): „съгласно <act>“ after a bare алинея names the procedure, not
            # the unit's act (AI review round 3)
            tail = None
        target_act, act_text, is_self = act, None, False
        if tail is None and (named := _act_before_exception(text, k.start(), registry, act)):
            target_act, act_text = named
            tail = (target_act, act_text, end, False)
        if tail is None and (run := next((r for r in eu_runs if r[0] <= k.start() < r[1]), None)):
            # "съгласно чл. 40 (4), чл. 41 (4), чл. 46 (2), чл. 49 и чл. 50 (2) и (3) от
            # Регламент (ЕО) № 1907/2006 (REACH)" (ЗЗВВХВС чл. 35, ал. 1, т. 34; AI review,
            # sample 11): a list in an EU act's numbering („чл. 40 (4)“), all of that act
            target_act, act_text = UNRESOLVED, run[2]
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and covered
            and _EXCEPT_RE.fullmatch(text[covered[-1][1] : k.start()])
            and (prev := next((x for x in reversed(out) if x.end == covered[-1][1]), None))
            is not None
            and prev.act != act
        ):
            # "определенията по чл. 3 от Регламент (ЕС) 2017/625, с изключение на т. 16, 17 …"
            # (ЗВД ДР § 1а); "глава ХV „Дружество“ от Закона за задълженията и договорите, с
            # изключение на чл. 359, ал. 2 …" (ЗДКИСДПКИ): the exception is in the act just
            # named (AI sample of seed 20261223, 7 false)
            target_act, act_text = prev.act, prev.act_text
            tail = (target_act, act_text, end, False)
        mab = _ANNEX_BEFORE_RE.search(text, 0, k.start())
        if (
            mab is not None
            and tail is not None
            and not tail[3]
            and cm.targets[0].start[0].t in ("item", "letter")
        ):
            # "… държавни ловни стопанства по приложение № 2, т. 1 – 25 от Закона за лова и
            # опазване на дивеча" (ЗГ ПЗР § 9, ал. 2): points of that act's annex, not its own
            target_act, act_text = UNRESOLVED, mab.group(0).strip(" ,") + " " + (tail[1] or "")
            tail = (target_act, act_text, tail[2], False)
        if tail is None and mab is not None:
            target_act, act_text = UNRESOLVED, mab.group(0).strip(" ,")
            tail = (target_act, act_text, end, False)
        elif (
            tail is None
            and cm.targets[0].start[0].t in ("item", "letter")
            and (mfp := _FORM_PART_BEFORE_RE.search(text, 0, k.start())) is not None
        ):
            target_act, act_text = UNRESOLVED, mfp.group(0).strip(" ,")
            tail = (target_act, act_text, end, False)
        elif tail is None and (mx := _OF_ANNEX_RE.match(text, end)) is not None:
            target_act, act_text = UNRESOLVED, mx.group(0).strip(" ,")
            tail = (target_act, act_text, mx.end(), False)
        elif tail is None and (md := _OF_ANNEX_DOC_RE.match(text, end)) is not None:
            # "в т. 14 - 16 от Общите принципи по приложение № 2" (ЗЕЗ чл. 7, ал. 3; sample
            # 11): points of a document the act sets out in an annex
            target_act, act_text = UNRESOLVED, md.group("doc")
            tail = (target_act, act_text, md.end(), False)
        elif tail is None and _LATER_BASIS_RE.match(text, end) is not None and basis:
            # "Количествените прагове по чл. 58, ал. 7 за непенливо вино и бира от закона са:"
            # (ППЗДДС чл. 51а, ал. 8): "от закона" a few words on
            target_act, act_text = basis, "закона"
            tail = (target_act, act_text, end, False)
        elif tail is None and (mf := _LATER_FORMER_RE.match(text, end)) is not None:
            # "в чл. 91 и 92 и в приложение № 10 от отменения правилник" (ППЗДДС ПЗР § 4,
            # ал. 3): the units of the repealed act named at the end of the list
            target_act, act_text = UNRESOLVED, mf.group("former")
            tail = (target_act, act_text, end, False)
        elif tail is None and (mo := _OWN_ANNEX_PARTS_RE.match(text, end)) is not None:
            target_act, act_text = UNRESOLVED, mo.group("annex")
            tail = (target_act, act_text, mo.end(), False)
        elif tail is None and (ml := _LATER_ANNEX_RE.match(text, end)) is not None:
            # "по т. 1, раздел I, буква „б“ – „анюитети“, от приложение № 1 към Кодекса за
            # застраховането" (КСО чл. 343в, ал. 1, т. 3): the annex is named after the parts
            target_act, act_text = UNRESOLVED, ml.group("annex")
            tail = (target_act, act_text, end, False)
        if tail is not None:
            target_act, act_text, end, is_self = tail
        elif (mto := _THIS_OTHER_RE.match(text, end)) is not None:
            target_act, act_text = UNRESOLVED, mto.group(0).strip(" ,")
            end = mto.end()
            tail = (target_act, act_text, end, False)
        elif (msr := _SAME_SECTION_RE.match(text, end)) is not None:
            # "по т. 1, 2 или 3 от същия раздел" (КЗ чл. 458, ал. 1, after "раздел I от
            # приложение № 1"): points of an annex's section, not units of the act
            target_act, act_text = UNRESOLVED, msr.group(0).strip(" ,")
            end = msr.end()
            tail = (target_act, act_text, end, False)
        elif (man := _ANAPHOR_RE.match(text, end)) is not None:
            target_act, act_text = UNRESOLVED, man.group(0).strip(" ,")
            end = man.end()
            tail = (target_act, act_text, end, False)
        elif (msa := _SAME_ACT_RE.match(text, end)) is not None:
            # "… от същия регламент": the act cited just before, or, when that act was
            # named without a citation ("Регламент (ЕС) 2016/679 …"), an act not ours
            target_act, act_text = _same_kind(last_other, msa.group(0), registry) or (
                UNRESOLVED,
                msa.group(0).strip(" ,"),
            )
            end = msa.end()
            tail = (target_act, act_text, end, False)
        elif (mls := _LATER_SAME_ACT_RE.match(text, end)) is not None:
            # "… глави IV и V, чл. 50 и глава VII от същия регламент" (ЗКИ чл. 152в, ал. 1):
            # the act the list closes with, a few parts on; the citation itself ends here
            target_act, act_text = _same_kind(last_other, mls.group("same"), registry) or (
                UNRESOLVED,
                mls.group("same"),
            )
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and (
                eu_paren is not None
                or _EU_PARAGRAPH_RE.search(text, k.start(), end)
                or _EU_PARAGRAPH_RE.match(text, k.start())
                # "…, втори параграф, буква „б“": a part of the EU article just named
                or re.search(r"\bпараграф\s*,\s*$", text[max(0, k.start() - 40) : k.start()])
                or (
                    re.match(r"параграф", text[k.start() :], re.I)
                    and _EU_PARAGRAPH_RE.search(text[_sentence_start(text, k.start()) : k.start()])
                )
            )
        ):
            # "чл. 14, параграф 1": Bulgarian acts number алинеи, EU acts and treaties
            # number "параграфи"; the act is named further on ("… от Регламент (ЕС) …")
            target_act, act_text = UNRESOLVED, "акт на ЕС или международен договор"
            tail = (target_act, act_text, end, False)
        if md is not None and tail is None:
            target_act, act_text = UNRESOLVED, text[k.start() : end] + " (двойна буква)"
            tail = (target_act, act_text, end, False)
        if tail is None and cm.targets[0].start and cm.targets[0].start[0].t == "art":
            before = text[_sentence_start(text, k.start()) : k.start()]
            excepts = list(_EXCEPT_OF_ACT_RE.finditer(before))
            mex = excepts[-1] if excepts else None
            if mex is not None and not re.search(r"\b(?:този|настоящия)\b|;", before[mex.end() :]):
                other = registry.resolve(mex.group("name"))
                if other is not None and other != act:
                    target_act, act_text = other, mex.group("name")
                    tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and cm.targets[0].start
            and cm.targets[0].start[0].t == "art"
            and not exists(cm.targets[0].start[:1])
            and basis
        ):
            # "по чл. 167а, т. 4 – по реда на чл. 87, ал. 11 от ДОПК" (ППЗДДС чл. 49а, ал. 2,
            # т. 2): an article the правилник never had is its law's, before any act named
            # further on
            target_act, act_text = basis, None
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and cm.targets[0].start
            and cm.targets[0].start[0].t == "art"
            and (ma := _ASIDE_IN_LIST_RE.match(text, end)) is not None
            and (ahead := _next_act(text, ma.end(), registry, act, last_other)) is not None
        ):
            # "доставчик на стоки и услуги по чл. 6, ал. 3 (включително за безвъзмездни
            # вътреобщностни доставки), чл. 7, ал. 4 и чл. 9, ал. 3 от закона" (ППЗДДС чл. 81,
            # ал. 1, т. 3): an aside inside a list of articles; the act that closes the list
            # is the act of each of its members
            target_act, act_text = ahead
            tail = (target_act, act_text, end, False)
        if tail is None and exists is not None:
            # "производства по чл. 126, ал. 2, чл. 127а, и чл. 130, ал. 3 от Семейния
            # кодекс": a list the act name closes further on in the sentence. Read it so
            # only when the self-reading names a unit that never existed.
            ahead = _next_act(text, end, registry, act, last_other)
            if ahead is not None and (
                not all(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
                or _closed_by_parts(text, end)
            ):
                target_act, act_text = ahead
                tail = (target_act, act_text, end, False)
        if (
            tail is None
            and cm.targets[0].start
            and cm.targets[0].start[0].t == "art"
            # crimes are defined in НК's special part, чл. 95 onward: "престъпленията по чл.
            # 3, ал. 3" (ЗПФКПП чл. 4) is the citing act's own list
            and cm.targets[0].start[0].n >= _NK_SPECIAL_PART
            and _CRIME_CTX_RE.search(text[_clause_start(text, k.start()) : k.start()])
            # "престъплението по чл. 83а, ал. 1 или 2" (ЗАНН чл. 83б), "престъпление по чл.
            # 172, ал. 2" (НПК чл. 177): a paragraph of this act that itself names crimes
            and not (
                names_crimes is not None
                and len(cm.targets[0].start) > 1
                and names_crimes(cm.targets[0].start)
            )
        ):
            # НК if registered, else an act out of scope; the citing act only if it is НК
            nk = registry.resolve(_CRIMINAL_CODE)
            target_act, act_text = (nk, None) if nk else (UNRESOLVED, _CRIMINAL_CODE)
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and (
                _REPEAL_CTX_RE.search(text[_sentence_start(text, k.start()) : k.start()])
                # "… с цена на иска над размера по чл. 218а, ал. 1, буква „а“, подадени до
                # влизането в сила на този кодекс, се разглеждат … по досегашния ред" (ГПК,
                # ПЗР § 2, ал. 5): the order of the act this one replaced
                or (
                    bool(src)
                    and src[0].zone in ("pzr", "pr")
                    and _OLD_ORDER_RE.search(text, _sentence_start(text, k.start()))
                )
            )
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
        ):
            # "параграф 3 относно отмяната на глава тридесет и втора „а“ … с чл. 307а -
            # 307д" (ГПК, § 61): units of the act being repealed, which this act never had
            target_act, act_text = UNRESOLVED, "отменен акт"
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and _ABOUT_RE.search(text[max(0, k.start() - 60) : k.start()])
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
        ):
            # see _ABOUT_RE: units this act never had, of the act the § amends
            target_act, act_text = UNRESOLVED, "акта, който параграфът изменя"
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and last_other_art is not None
            and _same_number(cm.targets[0].start[0], last_other_art[0])
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
        ):
            # "… по чл. 574, ал. 11 от Кодекса за застраховането. … по реда на чл. 574,
            # ал. 6" (ЗДвП, чл. 143, ал. 10): the article just cited from another act,
            # which this act does not have; so with a §: "В случаите на § 46 от преходните
            # и заключителните разпоредби на Закона за изменение и допълнение на Закона за
            # банките (обн., …) … по реда на § 46, ал. 7." (ЗБН, ПЗР § 6, ал. 1)
            target_act, act_text = last_other_art[1], last_other_art[2]
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and last_other is not None
            and last_other[0] != act
            and _AMEND_CTX_RE.search(text)
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
        ):
            # "Член 271 от Наказателния кодекс се изменя …. В чл. 424, ал. 1, думите „и 271,
            # ал. 1 и 3“ се заличават. Заличава се и буква „б“ на ал. 2." (ЗАНН, § 3): a unit
            # that amends another act cites that act's units, which this act never had
            target_act, act_text = last_other
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
            and (
                mn := _ACT_NAMED_BEFORE_RE.search(text, _sentence_start(text, k.start()), k.start())
            )
            and registry.resolve(mn.group("name")) in (None, act)
            and mn.group("name").split()[0] in ("Указа", "Закона", "Наредбата", "Правилника")
        ):
            # "Мерките, наложени … по Указа за засилване на борбата …, се изпълняват по
            # установения от него ред, като … мерки по чл. 1, ал. 1, буква „б“ …" (НК чл.
            # 423): a unit this act never had, of the act the sentence named before
            target_act, act_text = UNRESOLVED, mn.group("name")
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and cm.targets[0].start
            and cm.targets[0].start[0].t in ("para", "item", "letter")
            and _ABOUT_SEC_RE.search(text[: k.start()]) is not None
        ):
            # "параграф 16, т. 2, буква „в“ от преходните и заключителните разпоредби относно
            # ал. 8, която влиза в сила от 1 януари 2019 г." (ЗПУПС ПЗР § 28, т. 3; sample
            # 11): the ал. 8 that § 16 creates in the act it amends, not this act's
            target_act, act_text = UNRESOLVED, "относно (единица, създадена в друг акт)"
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and crimes_of is not None
            and cm.targets[0].start
            and cm.targets[0].start[0].t == "art"
        ):
            # "Проверката … започва …, когато лице е привлечено като обвиняем за престъпление
            # по: … 3. член 142; … 25. … от Наказателния кодекс." (ЗОНПИ чл. 108, ал. 1;
            # sample 11): НК's articles, though ЗОНПИ has a чл. 142 of its own
            target_act, act_text = crimes_of
            tail = (target_act, act_text, end, False)
        if (
            tail is None
            and exists is not None
            and sibling is not None
            and not any(exists(_complete(src, p)) for t in cm.targets for p in t.expand())
            # "по чл. 13, ал. 1, т. 6 – 9, …, дневните командировъчни пари по т. 23, …"
            # (ЗДДФЛ чл. 73, ал. 1, т. 4): points that continue this act's citation before
            # them stay this act's
            and not (
                prev_same is not None
                and all(exists(_complete(prev_same, p)) for t in cm.targets for p in t.expand())
            )
            and not any(
                exists(_complete(b, p)) for b in bases for t in cm.targets for p in t.expand()
            )
            # "§ 66. В Закона за публичното предлагане … § 67. (1) … приемат наредбите по
            # § 2, ал. 6 …" (ЗПКОНПИ, ДВ бр. 7/2018): a § named without its zone that one of
            # this act's zones has is this act's
            and not any(
                p
                and p[0].t == "sec"
                and p[0].zone is None
                and any(exists((p[0].model_copy(update={"zone": z}), *p[1:])) for z in _ZONES)
                for t in cm.targets
                for p in t.expand()
            )
        ):
            # "1. … чл. 182, ал. 1, т. 1 от ЗОП …; 2. чл. 79, ал. 1, т. 7 и 8 …" (ППЗОП чл.
            # 65, ал. 1): units this act never had, after a point whose citations named
            # another act, are that act's
            target_act, act_text = sibling
            tail = (target_act, act_text, end, False)
        art_before = last_art  # the article cited before this citation
        act_before = last_cited_act
        path_before = last_path
        if cm.targets[-1].start and cm.targets[-1].start[0].t == "art":
            last_art = cm.targets[-1].start[0]
        last_cited_act = target_act
        if target_act != act:
            last_other = (target_act, act_text)
            if cm.targets[0].start and cm.targets[0].start[0].t in ("art", "sec"):
                last_other_art = (cm.targets[0].start[0], target_act, act_text)
        before = text[: k.start()]
        start = k.start()
        if mp := _PREP_RE.search(before):
            start = mp.start()
        definition = bool(_DEFINITION_RE.search(before))
        kind: ReferenceKind
        if definition:
            kind = "definition"
            start = _DEFINITION_RE.search(before).start()  # type: ignore[union-attr]
        elif is_self:
            kind = "self"
        else:
            kind = "explicit"
        same_act = target_act == act
        rel: list[Path] = []
        if same_act and tail is None and (mr := _REL_AFTER_RE.match(text, end)) is not None:
            rel = _relative_bases(mr, src, exists)
            if rel:
                end = mr.end()
        elif (
            same_act
            and tail is None
            and src
            and all(t.start and t.start[0].t == "letter" for t in cm.targets)
            and (mlp := _LETTERS_OF_POINT_RE.match(text, end)) is not None
        ):
            # "„Контрол“ по смисъла на букви е) и ж) от т. 4 е налице, когато …" (ЗЗДН ДР § 1,
            # т. 5): the letters of the point named after them, beside the citing one
            pt = Segment(t="item", n=int(mlp["n"]), s=letter_index(mlp["s"]) if mlp["s"] else 0)
            rel = [_complete(src, (pt,))]
            end = mlp.end()
        elif (
            same_act
            and tail is None
            and all(t.start and t.start[0].t == "item" for t in cm.targets)
            and (ml := _POINTS_LIST_OF_RE.match(text, end)) is not None
        ):
            # "по точки 1, 2, 3, 4 (само размерът на капитала) и точка 6 на чл. 115" (ТЗ чл.
            # 119, ал. 2): the points listed before "и точка 6 на чл. 115" are that article's
            sl = letter_index(ml.group("art_s")) if ml.group("art_s") else 0
            rel = [(Segment(t="art", n=int(ml.group("art")), s=sl),)]
        # "промяна в имуществото по ал. 1 …, като по т. 3 – 6 се посочват наличностите" (ЗСВ
        # чл. 175б, ал. 2, т. 2): points the citing алинея lacks, after "ал. N" of the same
        # article earlier in the sentence, are that алинея's — all of them, as one citation
        under: Path | None = None

        own_act = same_act and tail is None

        def members(t: Target, own: bool = own_act) -> list[Path]:
            # "чл. 388с – 388ч" (#33): the units this act has between the ends
            got = t.expand()
            if not (own and exists is not None and t.end is not None
                    and got == [t.start, t.end]) or t.start[:-1] != t.end[:-1]:  # fmt: skip
                return got
            a, b = t.start[-1], t.end[-1]
            if a.t != b.t or b.n - a.n > 60:
                return got
            inner = [
                (*t.start[:-1], Segment(t=a.t, n=n, s=k, zone=a.zone))
                for n in range(a.n, b.n + 1)
                for k in range(31)
                if (a.n, a.s) < (n, k) < (b.n, b.s)
            ]
            assert exists is not None
            return [t.start, *[x for x in inner if exists(_complete(src, x))], t.end]

        expanded = [p for t in cm.targets for p in members(t)]
        if (
            same_act
            and tail is None
            and exists is not None
            and prev_same is not None
            and len(prev_same) == 2
            and prev_same[1].t == "para"
            and src
            and prev_same[0] == src[0]
            and prev_same_at >= _sentence_start(text, k.start())
            and all(p[0].t == "item" for p in expanded)
            and not all(exists(_complete(src, p)) for p in expanded)
            and all(exists(_complete(prev_same, p)) for p in expanded)
        ):
            under = prev_same
        for t in cm.targets:
            for p in members(t):
                if under is not None:
                    out.append(
                        RefMatch(start, end, text[start:end], kind, act, None, _complete(under, p))
                    )
                    continue
                if rel:
                    for b in rel:
                        got = (*b, *p)
                        if (
                            exists is not None
                            and not exists(got)
                            and len(b) == 1
                            and p[0].t == "item"
                        ):
                            # "по т. 6 на чл. 136" where ал. 1 of чл. 136 holds the points
                            alts = {c for k in range(1, 30)
                                    if exists(c := (b[0], Segment(t="para", n=k), *p))}  # fmt: skip
                            got = alts.pop() if len(alts) == 1 else got
                        out.append(RefMatch(start, end, text[start:end], kind, act, None, got))
                    prev_same = (*rel[-1], *p)
                    continue
                # "органът по ал. 1 съгласно този закон" (ЗВПКИИП чл. 98, ал. 3): "this act"
                # names the act, the алинея is still of the citing article
                path = _complete(src, p) if same_act and (tail is None or is_self) else p
                if (
                    same_act
                    and tail is None
                    and exists is not None
                    and in_annex(src)
                    and p
                    and p[0].t == "art"
                    and (at := next((i for i, s in enumerate(src) if s.t == "art"), None))
                    and exists(own := (*src[:at], *p))
                ):
                    # "… с изключение на населените места, посочени в чл. 6, ал. 5." in
                    # приложение № 2, чл. 14, ал. 5 of the ЗМДТ (ДВ бр. 105/2005): an article of
                    # an annex made of articles cites the annex's own article
                    path = own
                if (
                    not (same_act and tail is None)
                    and p
                    and p[0].t == "para"
                    and art_before is not None
                    and (
                        target_act == act_before
                        # "по чл. 96, ал. 1, включително и с оборот, формиран по реда на ал.
                        # 10, чл. 100, ал. 1 и чл. 132а от закона" (ППЗДДС чл. 74, ал. 2, т.
                        # 1): the article was read as the правилник's own, but its ал. 10 is
                        # only the law's
                        or (
                            target_act == basis and act_before == act and law_para((art_before, *p))
                        )
                    )
                ):
                    # a bare алинея of another act is of the article cited last
                    path = (art_before, *p)
                if (
                    not (same_act and tail is None)
                    and p
                    and p[0].t in ("item", "letter")
                    and path_before
                    and target_act != act
                    and target_act == act_before
                ):
                    # "… по чл. 5, ал. 2, т. 1 – 6, т. 7, предложение първо, т. 10 – 13 и 17 от
                    # същия закон" (ЗЕЕ чл. 30а, ал. 1); "чл. 165, т. 1, т. 3 – относно …, т. 4 и
                    # 8 – 10 от Търговския закон" (ЗДСИЦДС чл. 9, ал. 1): points of another act
                    # are of the unit of that act cited just before
                    path = _complete(path_before, p)
                if (
                    same_act
                    and tail is None
                    and p
                    and p[0].t == "art"
                    and basis is not None
                    and law_para(path)
                ):
                    # "лицата по чл. 99, ал. 7" (ППЗДДС чл. 73, ал. 2): the правилник's чл. 99
                    # never had an ал. 7; the law's has
                    out.append(RefMatch(start, end, text[start:end], kind, basis, None, path))
                    continue
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and path
                    and path[0].t == "art"
                    and not exists(path[:1])
                    and basis
                ):
                    # "като посредник в тристранна операция по чл. 141" (ППЗДДС чл. 79, ал. 2,
                    # т. 1): an article the правилник never had is its law's
                    out.append(RefMatch(start, end, text[start:end], kind, basis, None, p))
                    continue
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and path != p
                    and path[0].t == "sec"
                    and path[0].zone is not None
                    and not exists(path)
                ):
                    # "§ 31. Законът влиза в сила …, с изключение на § 16, ал. 3 и § 17" (ЗУТ,
                    # ЗР): the act's ПР and ЗР number their §§ in one sequence, so a § the
                    # citing zone lacks is the other zone's
                    # so do ДР and ПЗР, mostly: "§ 19. (1) Законът влиза в сила …, във връзка с
                    # § 3" (ЗПО, ДВ бр. 25/2022: § 3 is the ДР's)
                    zalts = [
                        q
                        for z in _ALL_ZONES
                        if z != path[0].zone
                        and exists(q := (path[0].model_copy(update={"zone": z}), *path[1:]))
                    ]
                    path = zalts[0] if len(zalts) == 1 else path
                last = path[-1] if path else None
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and last is not None
                    and last.s == letter_index("и")
                    and not exists(path)
                    and exists(un := (*path[:-1], last.model_copy(update={"s": 0})))
                    and re.match(r"\s+(?:ал\.|т\.|чл\.)", text[end:])
                ):
                    # "по чл. 4, ал. 1, т. 5 и 10и ал. 3, т. 5" (КСО чл. 9, ал. 1, т. 2, МТСП's
                    # print): the conjunction glued to the number, not a point "10и"
                    path = un
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and len(path) == 2
                    and path[0].t == "art"
                    and path[1].t == "para"
                    and (path[1].s or start in art_runs)
                    and not exists(path)
                    and exists(art_p := (Segment(t="art", n=path[1].n, s=path[1].s),))
                ):
                    # "Сведенията по чл. 15г, ал. 2, 15б, 15в и 16 …" (ЗДОИ чл. 42, ал. 3): a
                    # number with a letter after an алинея is an article, an алинея has none;
                    # the list goes on with articles
                    path = art_p
                    art_runs.add(start)
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and path[0].t == "sec"
                    and path[0].zone is not None
                    and not exists(path)
                    and not any(
                        exists((Segment(t="sec", n=k, zone=path[0].zone),)) for k in range(1, 400)
                    )
                ):
                    # "по § 123, ал. 1 от преходните и заключителните разпоредби" (ЗУТ чл. 232б,
                    # ал. 1): the act has no such zone; it is that of an amending act
                    out.append(
                        RefMatch(
                            start, end, text[start:end], kind, UNRESOLVED, "ПЗР на изменящ закон", p
                        )
                    )
                    continue
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and prev_same is not None
                    and path != p
                    and not exists(path)
                    and exists(alt := _complete(prev_same, p))
                ):
                    path = alt
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and path != p
                    and p[0].t in ("item", "letter")
                    and not exists(path)
                ):
                    # "Актовете за нарушенията по чл. 200, ал. 1, т. 13а, 18, 22 и 43 в случаите
                    # на … контрола по чл. 190, ал. 4, и по т. 38 – 42 …" (ЗВ чл. 201, ал. 11):
                    # points the citing unit lacks continue a citation earlier in the sentence,
                    # the latest one under which they exist
                    since = _sentence_start(text, k.start())
                    for q, at in reversed(same_hist):
                        if at < since:
                            break
                        if exists(alt := _complete(q, p)):
                            path = alt
                            break
                if (
                    exists is not None
                    and same_act
                    and not exists(path)
                    and len(path) >= 2
                    and path[0].t == "art"
                    and path[1].t == "item"
                ):
                    # "по чл. 25, т. 5" where only ал. 1 of чл. 25 has points (НПК чл. 24,
                    # ал. 4; ДВ бр. 63/2017 made the old text ал. 1): the elided алинея
                    alts = {
                        c for k in range(1, 30)
                        if exists(c := (path[0], Segment(t="para", n=k), *path[1:]))
                    }  # fmt: skip
                    if len(alts) == 1:
                        path = alts.pop()
                if (
                    exists is not None
                    and same_act
                    and not exists(path)
                    and len(path) >= 3
                    and path[0].t == "art"
                    and path[1] == Segment(t="para", n=1)
                    and not exists(path[:2])
                    and exists(flat := (path[0], *path[2:]))
                ):
                    # "по чл. 27, ал. 1, т. 3" where чл. 27 has no алинеи, only points (ЗКС
                    # чл. 26, ал. 3, ДВ бр. 108/2006)
                    path = flat
                if (
                    exists is not None
                    and same_act
                    and len(path) == 2
                    and path[0].t == "art"
                    and path[1] == Segment(t="para", n=1)
                    and not exists(path)
                    and exists(path[:1])
                    and not exists((path[0], Segment(t="para", n=2)))
                ):
                    # "срокът по чл. 278, ал. 1" where чл. 278 never had алинеи (ЗИНЗС чл.
                    # 280; ЗХ чл. 103, ал. 4 on чл. 104): its whole text is its ал. 1
                    path = path[:1]
                if (
                    exists is not None
                    and same_act
                    and not exists(path)
                    and len(path) == 2
                    and path[0].t == "art"
                    and path[1].t == "item"
                    and src[:1]
                    and src[0].t == "sec"
                    and len(src) >= 2
                    and src[1].t == "item"
                    and exists(dsib := (src[0], path[1]))
                ):
                    # "„Приложима данъчна ставка“ за целите на чл. 260х1 и т. 134а" (ЗКПО ДР
                    # § 1, т. 134б): a point of the citing definitions list, not of чл. 260х1
                    path = dsib
                if (
                    exists is not None
                    and len(bases) == 1
                    and same_act
                    and tail is None
                    and p[0].t in ("item", "letter")
                    and src
                    and src[-1].t == "item"
                    # ("… обучението; З.по т. 8 и 9 – …", ЗНЗ чл. 30а, ал. 2, т. 2: the next
                    # point run on, its „3.“ read as „З.“; AI review round 5)
                    and re.search(r"(?:^|[\s.])по\s+$", text[: k.start()])
                    # "… следните документи: … 10. … проектното решение … по т. 9 …" (ЗУТ чл.
                    # 147, ал. 2, under „Разрешението за строеж по ал. 1“): an anchor in the
                    # same article owns only the points a list item opens with
                    and (bases[0][:1] != src[:1] or re.match(r"„?по\s+(?:т\.|точк|букв)", text))
                    and exists(b0 := _complete(bases[0], p))
                ):
                    # "Лицата … могат да ползват правата по чл. 17, ал. 1, както следва: … 2.
                    # заетите … - по т. 1, 3, 4 и 5" (ЗНЗ чл. 19, ал. 2; AI review round 4):
                    # so too a point the list names further on
                    # "(3) На контролиращо лице, което не изпълни … задължение по чл. 23, ал. 1, се
                    # налага имуществена санкция: 1. по т. 2, т. 4, с изключение на буква „б“ …"
                    # (ЗПООПЗПЕС чл. 64, ал. 3; ДВ бр. 106/2018, § 56): the points a sanction's
                    # list names are the obligation's the lead-in cites (AI review round 3)
                    path = b0
                if (
                    exists is not None
                    and bases
                    and same_act
                    and tail is None
                    and path != p
                    and not exists(path)
                ):
                    alts = {c for b in bases if exists(c := _complete(b, p))}
                    if len(alts) == 1:
                        path = alts.pop()
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and path != p
                    and not exists(path)
                    and p[0].t in ("item", "letter")
                    and src
                    and src[-1].t == "para"
                ):
                    # "(2) Ръководителите по буква „а“ …" (ЗАНН, чл. 47): the letter of an
                    # earlier алинея of the same article, when exactly one has it
                    alts = {
                        c
                        for k in range(1, src[-1].n + 1)
                        if (sib := (*src[:-1], Segment(t="para", n=k))) != src
                        and exists(c := _complete(sib, p))
                    }
                    if len(alts) == 1:
                        path = alts.pop()
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and len(path) == 1
                    and path[0].t == "art"
                    and not path[0].s
                    and not exists(path)
                    and (lost := _lost_dash_arts(text[start:end], path[0].n, exists)) is not None
                ):
                    # "с изключение на разпоредбите на чл. 1, 2, чл. 3, ал. 2, чл. 9, 13, 2024,
                    # 37 - 44, 46 …" (ЗПК чл. 4, ал. 3, ДВ бр. 18/2010): „20 – 24“ with its dash
                    # lost, between 13 and 37; no article is numbered 2024
                    for q in lost:
                        out.append(
                            RefMatch(start, end, text[start:end], kind, target_act, act_text, q)
                        )
                    continue
                if (
                    same_act
                    and in_annex(path)
                    and path != p
                    and (
                        len(src) == 1
                        # a form's list (ППЗФИ, приложение № 16а, ред 2, т. 3: „т. 8“): a
                        # point the form's lists do not have, as in a form read as one unit
                        or (_in_form_list(src) and exists is not None and not exists(path))
                    )
                ):
                    # "… т. 6, 9 и 11" in the text of an annex read as one unit (ЗОП,
                    # приложение № 5, a table): points of it we do not have, not missing ones
                    continue
                out.append(RefMatch(start, end, text[start:end], kind, target_act, act_text, path))
                if same_act:
                    prev_same, prev_same_at = path, start
                    same_hist.append((path, start))
        covered.append((start, end))
        mine = [r.path for r in out if r.start == start and r.end == end]
        last_path = mine[-1] if mine else None
        pos = end

    covered += redirected  # nor are the acts named there, as wholes

    def free(a: int, b: int) -> bool:
        return all(b <= x or a >= y for x, y in covered)

    for ms in _SELF_RE.finditer(text):
        if free(ms.start(), ms.end()):
            out.append(RefMatch(ms.start(), ms.end(), ms.group(0), "self", act, ms.group(0), ()))
            covered.append(ms.span())
    for nm in registry.find_all(text):
        if free(nm.start, nm.end) and nm.slug != act:
            out.append(RefMatch(nm.start, nm.end, nm.text, "explicit", nm.slug, nm.text, ()))
            covered.append((nm.start, nm.end))
    out.sort(key=lambda r: (r.start, r.end))
    if text != original:  # quotes are the act's own words, not the masked ones
        out = [replace(r, quote=original[r.start : r.end]) for r in out]
    return out


def unit_ref(act: str, path: Path, *, act_label: str | None = None) -> UnitRef:
    label = format_path(path)
    if act_label:
        label = f"{label} от {act_label}" if label else act_label
    return UnitRef(act=act, path=list(path), label=label, slug=path_slug(path))


def to_references(
    matches: list[RefMatch],
    *,
    act: str,
    src: Path,
    live: Interval,
    registry: Registry,
) -> list[Reference]:
    """RefMatch → schema ``Reference`` (ids ``<src-slug>--r<i>``)."""
    src_ref = unit_ref(act, src)
    base = src_ref.slug or "act"
    refs: list[Reference] = []
    for i, m in enumerate(matches, start=1):
        if m.act == act:
            label = None
        elif m.act == UNRESOLVED:
            label = m.act_text
        else:
            label = registry.get(m.act).short
        refs.append(
            Reference(
                id=f"{base}--r{i}",
                src=src_ref,
                tgt=unit_ref(m.act, m.path, act_label=label),
                kind=m.kind,
                quote=m.quote,
                start=m.start,
                end=m.end,
                live=live,
            )
        )
    return refs


__all__ = ["UNRESOLVED", "RefMatch", "extract_refs", "to_references", "unit_ref"]
