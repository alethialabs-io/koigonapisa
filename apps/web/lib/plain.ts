// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * A finding in plain words for a non-lawyer: one sentence on what is wrong, one on why it
 * matters. Used as the lede of the finding page and the claim on its share card. The precise
 * wording (facts, consolidation caveats) stays in `Finding.explanation`.
 */

import type { DefectKind, Finding } from "@murtvi/schema";
import type { Lang } from "./trust";

type Parts = { src: string; tgt: string };
type Line = (p: Parts) => string;

const WHAT: Record<DefectKind, Record<Lang, Line>> = {
  dangling: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, но такава разпоредба няма в нито една редакция на акта.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, but no version of the act has ever contained such a provision.`,
  },
  absent: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, но към днешна дата такава разпоредба няма.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, but no such provision exists today.`,
  },
  repealed: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, която е отменена.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, which has been repealed.`,
  },
  "act-repealed": {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, но целият акт е отменен.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, but the whole act has been repealed.`,
  },
  pending: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, която още не е влязла в сила.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, which is not yet in force.`,
  },
  "ks-voided": {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, която Конституционният съд е обявил за противоконституционна.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, which the Constitutional Court has struck down.`,
  },
  "ks-partial": {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, част от която е обявена за противоконституционна.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, part of which the Constitutional Court has struck down.`,
  },
  misdirected: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, но след преномериране там вече стои друг текст.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, but after renumbering a different text now sits there.`,
  },
  ambiguous: {
    bg: ({ src, tgt }) => `${src} препраща към ${tgt}, но два закона са дали този номер на две различни разпоредби и в сила са и двете.`,
    en: ({ src, tgt }) => `${src} points to ${tgt}, but two laws gave that number to two different provisions and both are in force.`,
  },
  "orphan-delegation": {
    bg: ({ src, tgt }) => `${src} се опира на ${tgt} като основание, но то вече не действа.`,
    en: ({ src, tgt }) => `${src} relies on ${tgt} as its legal basis, which no longer holds.`,
  },
  "expired-deadline": {
    bg: ({ src }) => `${src} зависи от срок, който вече е изтекъл.`,
    en: ({ src }) => `${src} depends on a deadline that has already passed.`,
  },
  cycle: {
    bg: ({ src }) => `${src} препраща в кръг: веригата от препратки се връща в началото си.`,
    en: ({ src }) => `${src} points in a circle: the chain of references leads back to where it started.`,
  },
};

const WHY: Record<DefectKind, Record<Lang, Line>> = {
  dangling: {
    bg: ({ src }) => `Препратката води наникъде, така че който прилага ${src}, трябва да гадае какво е имал предвид законодателят.`,
    en: ({ src }) => `The reference leads nowhere, so anyone applying ${src} has to guess what the legislator meant.`,
  },
  absent: {
    bg: ({ src }) => `Препратката води наникъде, така че правилото в ${src} е трудно приложимо.`,
    en: ({ src }) => `The reference leads nowhere, so the rule in ${src} is hard to apply.`,
  },
  repealed: {
    bg: ({ src }) => `Препратката води до текст, който вече не е закон, така че правилото в ${src} може да се окаже неприложимо или спорно.`,
    en: ({ src }) => `The reference leads to text that is no longer law, so the rule in ${src} may be unenforceable or open to dispute.`,
  },
  "act-repealed": {
    bg: ({ src }) => `Препратката води до текст, който вече не е закон, така че правилото в ${src} може да се окаже неприложимо или спорно.`,
    en: ({ src }) => `The reference leads to text that is no longer law, so the rule in ${src} may be unenforceable or open to dispute.`,
  },
  pending: {
    bg: ({ src }) => `Докато целта не влезе в сила, правилото в ${src} води до текст, който още не е закон.`,
    en: ({ src }) => `Until the target takes effect, the rule in ${src} leads to text that is not yet law.`,
  },
  "ks-voided": {
    bg: ({ src }) => `Целта не може да се прилага, така че правилото в ${src} може да се окаже неприложимо или спорно.`,
    en: ({ src }) => `The target cannot be applied, so the rule in ${src} may be unenforceable or open to dispute.`,
  },
  "ks-partial": {
    bg: ({ src }) => `Част от целта не може да се прилага, така че правилото в ${src} може да е спорно.`,
    en: ({ src }) => `Part of the target cannot be applied, so the rule in ${src} may be open to dispute.`,
  },
  misdirected: {
    bg: () => `Читателят попада на друг текст, а не на този, който законодателят е имал предвид.`,
    en: () => `Readers land on a different text from the one the legislator meant.`,
  },
  ambiguous: {
    bg: () => `Не може да се каже коя от двете разпоредби се прилага; спорът се решава от тълкуване.`,
    en: () => `It cannot be told which of the two provisions applies; only interpretation can settle it.`,
  },
  "orphan-delegation": {
    bg: () => `Без валидно основание подзаконовият акт може да бъде оспорен в съда.`,
    en: () => `Without a valid legal basis, the secondary act can be challenged in court.`,
  },
  "expired-deadline": {
    bg: () => `Правилото зависи от срок, който вече не може да бъде спазен.`,
    en: () => `The rule depends on a deadline that can no longer be met.`,
  },
  cycle: {
    bg: () => `Който следва препратките, никога не стига до самото правило.`,
    en: () => `Anyone following the references never reaches the actual rule.`,
  },
};

export interface PlainFinding {
  what: string;
  why: string;
}

export function plainFinding(f: Pick<Finding, "kind" | "src" | "tgt">, lang: Lang): PlainFinding {
  const parts = { src: f.src.label, tgt: f.tgt.label };
  return { what: WHAT[f.kind][lang](parts), why: WHY[f.kind][lang](parts) };
}
