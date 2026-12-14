// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The trust boundary (BLUEPRINT §2.6), in both languages, carried with every finding: on the
 * page, in Markdown twins, in the JSON API notes and in every MCP tool result.
 */

import type { DefectKind, Finding, Tier } from "@murtvi/schema";

export type Lang = "bg" | "en";

/** The verdict word the rule returns for each defect kind, as quoted in the trust boundary. */
export const VERDICT: Record<DefectKind, Record<Lang, string>> = {
  dangling: { bg: "несъществуваща цел", en: "nonexistent target" },
  absent: { bg: "липсваща цел", en: "absent target" },
  repealed: { bg: "отменен", en: "repealed" },
  "act-repealed": { bg: "отменен акт", en: "act repealed" },
  pending: { bg: "още не е в сила", en: "not yet in force" },
  "ks-voided": { bg: "обявен за противоконституционен", en: "declared unconstitutional" },
  "ks-partial": { bg: "частично обявен за противоконституционен", en: "partly declared unconstitutional" },
  misdirected: { bg: "пренасочен", en: "misdirected" },
  "orphan-delegation": { bg: "делегация без основание", en: "orphaned delegation" },
  "expired-deadline": { bg: "изтекъл срок", en: "expired deadline" },
  cycle: { bg: "цикъл", en: "cycle" },
};

export const TIER_LABEL: Record<Tier, Record<Lang, string>> = {
  proven: { bg: "Доказано", en: "Proven" },
  probable: { bg: "Вероятно", en: "Probable" },
  signal: { bg: "Сигнал", en: "Signal" },
};

export const TIER_DEFINITION: Record<Tier, Record<Lang, string>> = {
  proven: {
    bg: "Проверено от ядрото на Lean; всеки входен факт е закотвен в официален текст от ДВ или КС; класът находки има измерена точност ≥ 98% при независим човешки преглед.",
    en: "Kernel-checked in Lean; every input fact is anchored to an official ДВ or Constitutional Court text; the finding's class has measured precision ≥ 98% in independent human review.",
  },
  probable: {
    bg: "Проверено от ядрото на Lean, но поне един факт е изведен от нашата консолидация, а не прочетен дословно, или точността на класа е под прага.",
    en: "Kernel-checked in Lean, but at least one fact is derived from our consolidation rather than read verbatim, or the class precision is below the threshold.",
  },
  signal: {
    bg: "Само евристика, не е проверено в Lean: неявни препратки, вероятно пренасочен текст, предполагаеми цикли без сертификат.",
    en: "Heuristic only, not checked in Lean: implicit references, likely misdirected text, suspected cycles awaiting a certificate.",
  },
};

export interface TrustBoundary {
  proves: string;
  doesNotProve: string;
}

/**
 * The exact §2.6 wording with the finding's verdict filled in. A signal without a Lean proof
 * says so; a proved signal (a member inside a working range) says what the kernel checked.
 */
export function trustBoundary(kind: DefectKind, tier: Tier, lang: Lang, proved = false): TrustBoundary {
  const v = VERDICT[kind][lang];
  if (tier === "signal" && proved) {
    // A member inside a range that still leads somewhere: the kernel proves the member's state,
    // the tier says the range as a whole still works.
    return lang === "bg"
      ? {
          proves: `Lean доказва: при тези факти правилото дава „${v}“ за тази разпоредба от диапазона.`,
          doesNotProve: "Lean не доказва: че фактите са прочетени вярно, нито че препратката като цяло е дефектна: диапазонът още води до действащи разпоредби, затова това е сигнал.",
        }
      : {
          proves: `Lean proves: given these facts, the rule returns "${v}" for this member of the range.`,
          doesNotProve: "Lean does not prove: that the facts were read correctly, nor that the reference as a whole is defective: the range still leads to provisions in force, so this is a signal.",
        };
  }
  if (tier === "signal") {
    return lang === "bg"
      ? {
          proves: "Lean доказва: нищо. Това е сигнал от евристика, без доказателство.",
          doesNotProve: "Lean не доказва: че препратката е дефектна. Проверете източниците (линк към ДВ) преди да разчитате на този сигнал.",
        }
      : {
          proves: "Lean proves: nothing. This is a heuristic signal with no proof.",
          doesNotProve: "Lean does not prove: that the reference is defective. Check the sources (link to ДВ) before relying on this signal.",
        };
  }
  return lang === "bg"
    ? {
        proves: `Lean доказва: при тези факти правилото дава „${v}“.`,
        doesNotProve: "Lean не доказва: че фактите са прочетени вярно. Тях проверяват източниците (линк към ДВ) и човешкият преглед (κ = …).",
      }
    : {
        proves: `Lean proves: given these facts, the rule returns "${v}".`,
        doesNotProve: "Lean does not prove: that the facts were read correctly. That is checked against the sources (link to ДВ) and by human review (κ = …).",
      };
}

/** The boundary as one sentence pair, for plain-text and tool outputs. */
export function trustSentence(f: Pick<Finding, "kind" | "tier" | "proof">, lang: Lang): string {
  const t = trustBoundary(f.kind, f.tier, lang, Boolean(f.proof));
  return `${t.proves} ${t.doesNotProve}`;
}

/**
 * The boundary for a „Провери препратка“ answer. When a certified finding backs the verdict it
 * is that finding's boundary; otherwise nothing about this input was checked by Lean, and the
 * sentence says so whether the answer is "in order" or a defect.
 */
export function checkTrustBoundary(
  check: { verdict: "ok" | DefectKind; finding?: Pick<Finding, "kind" | "tier" | "proof">; kernel?: { theorem: string; agrees: boolean } },
  lang: Lang,
): TrustBoundary {
  if (check.finding) return trustBoundary(check.finding.kind, check.finding.tier, lang, Boolean(check.finding.proof));
  const ok = check.verdict === "ok";
  if (check.kernel?.agrees) {
    const v = check.verdict === "ok" ? (lang === "bg" ? "в сила" : "in force") : VERDICT[check.verdict][lang];
    return lang === "bg"
      ? {
          proves: `Lean доказва: при фактите в корпуса правилото дава „${v}“ за тази разпоредба на тази дата (теорема ${check.kernel.theorem}).`,
          doesNotProve: "Lean не доказва: че фактите са прочетени вярно от ДВ. Проверете източника.",
        }
      : {
          proves: `Lean proves: given the corpus facts, the rule returns “${v}” for this provision on this day (theorem ${check.kernel.theorem}).`,
          doesNotProve: "Lean does not prove: that the facts were read correctly from ДВ. Check the source.",
        };
  }
  return lang === "bg"
    ? {
        proves: `Lean доказва: нищо за тази заявка. Отговорът е изчислен по същото правило като сертифицираните находки, но без теорема за тази препратка.`,
        doesNotProve: ok
          ? "Lean не доказва: че разпоредбата е в сила, нито че фактите са прочетени вярно. Проверете източника в ДВ."
          : "Lean не доказва: че препратката е дефектна, нито че фактите са прочетени вярно. Проверете източника в ДВ.",
      }
    : {
        proves: "Lean proves: nothing about this query. The answer is computed with the same rule as the certified findings, but no theorem was checked for this citation.",
        doesNotProve: ok
          ? "Lean does not prove: that the provision is in force, or that the facts were read correctly. Check the ДВ source."
          : "Lean does not prove: that the reference is defective, or that the facts were read correctly. Check the ДВ source.",
      };
}
