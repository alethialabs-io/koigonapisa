// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Cause, DvIssue } from "@murtvi/schema";
import type { Lang } from "./trust";

/** 2022-03-07 → 07.03.2022 (Bulgarian) or 7 Mar 2022 (English). */
export function formatDate(iso: string, lang: Lang): string {
  const [y, m, d] = iso.split("-");
  if (lang === "bg") return `${d}.${m}.${y}`;
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${Number(d)} ${months[Number(m) - 1]} ${y}`;
}

/** „ДВ, бр. 18 от 2022 г.“ / "SG No. 18/2022". */
export function formatDv(dv: DvIssue, lang: Lang): string {
  return lang === "bg" ? `ДВ, бр. ${dv.number} от ${dv.year} г.` : `SG No. ${dv.number}/${dv.year}`;
}

const CAUSE_LABEL: Record<Cause["type"], Record<Lang, string>> = {
  enacted: { bg: "обнародване", en: "enactment" },
  amended: { bg: "изменение", en: "amendment" },
  inserted: { bg: "създаване", en: "insertion" },
  renumbered: { bg: "преномериране", en: "renumbering" },
  repealed: { bg: "отмяна", en: "repeal" },
  "ks-voided": { bg: "решение на КС", en: "Constitutional Court ruling" },
  lapsed: { bg: "изтичане", en: "lapse" },
  seed: { bg: "начален текст", en: "seed text" },
};

/** "отмяна · ДВ, бр. 18 от 2022 г. · § 2 от ЗИД на ЗПП". */
export function formatCause(cause: Cause, lang: Lang): string {
  const parts = [CAUSE_LABEL[cause.type][lang]];
  if (cause.dv) parts.push(formatDv(cause.dv, lang));
  if (cause.by) parts.push(cause.by.label);
  if (cause.ruling) parts.push(cause.ruling);
  return parts.join(" · ");
}

export function causeLabel(type: Cause["type"], lang: Lang): string {
  return CAUSE_LABEL[type][lang];
}

export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "https://koigonapisa.bg").replace(/\/$/, "");
export const REPO_URL = "https://github.com/alethialabs-io/koigonapisa";

/** Locale-aware public path: bg has no prefix. */
export function localePath(lang: Lang, p: string): string {
  const clean = p.startsWith("/") ? p : `/${p}`;
  if (lang === "bg") return clean;
  return clean === "/" ? "/en" : `/en${clean}`;
}

/** A readable example URL („/api/v1/search?q=срок за обжалване“) as a valid href: spaces and Cyrillic percent-encoded, ?&= kept. */
export function exampleHref(p: string): string {
  return encodeURI(p);
}
