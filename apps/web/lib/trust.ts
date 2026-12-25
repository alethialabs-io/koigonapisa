// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The trust boundary (BLUEPRINT §2.6), in both languages, carried with every finding: on the
 * page, in Markdown twins, in the JSON API notes and in every MCP tool result.
 */

import type { DefectKind, Finding, Tier } from "@murtvi/schema";
import type { RefKernelState } from "./legal/ref-kernel";

export type Lang = "bg" | "en";

/** The verdict word the rule returns for each defect kind, as quoted in the trust boundary. */
export const VERDICT: Record<DefectKind, Record<Lang, string>> = {
  dangling: { bg: "няма такава разпоредба", en: "nonexistent target" },
  absent: { bg: "липсва към датата", en: "absent target" },
  repealed: { bg: "отменена разпоредба", en: "repealed" },
  "act-repealed": { bg: "отменен акт", en: "act repealed" },
  pending: { bg: "още не е в сила", en: "not yet in force" },
  "ks-voided": { bg: "противоконституционна (КС)", en: "declared unconstitutional" },
  "ks-partial": { bg: "отчасти противоконституционна (КС)", en: "partly declared unconstitutional" },
  misdirected: { bg: "друга разпоредба след преномериране", en: "misdirected" },
  ambiguous: { bg: "двусмислен номер", en: "ambiguous" },
  "orphan-delegation": { bg: "делегиране без основание", en: "orphaned delegation" },
  "expired-deadline": { bg: "изтекъл срок", en: "expired deadline" },
  cycle: { bg: "препратки в кръг", en: "cycle" },
};

export const TIER_LABEL: Record<Tier, Record<Lang, string>> = {
  proven: { bg: "Потвърдено от юрист", en: "Proven" },
  probable: { bg: "Вероятно", en: "Probable" },
  signal: { bg: "За проверка", en: "Signal" },
};

export const TIER_DEFINITION: Record<Tier, Record<Lang, string>> = {
  proven: {
    bg: "Машинно проверено. Двама юристи, проверени в публичен регистър, са сверили проблема с Държавен вестник и го потвърждават. Никой юрист не го оспорва.",
    en: "Kernel-checked in Lean, and two independent lawyers, each checked against a public register, confirmed this finding against the State Gazette, with no dissent left unsettled.",
  },
  probable: {
    bg: "Машинно проверено, но поне един факт идва от нашия консолидиран текст, а не дословно от ДВ, или юристите още не са потвърдили достатъчно проблеми от този вид.",
    en: "Kernel-checked in Lean, but at least one fact is derived from our consolidation rather than read verbatim, or the class precision is below the threshold.",
  },
  signal: {
    bg: "Автоматично открито, но без пълно доказателство. Проверете източника, преди да разчитате на това.",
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
          proves: `Машинно доказано: при тези факти тази разпоредба от диапазона е „${v}“.`,
          doesNotProve: "Не е доказано, че фактите са прочетени вярно, нито че цялата препратка не работи: диапазонът води и до действащи разпоредби. Затова е „За проверка“.",
        }
      : {
          proves: `Lean proves: given these facts, the rule returns "${v}" for this member of the range.`,
          doesNotProve: "Lean does not prove: that the facts were read correctly, nor that the reference as a whole is defective: the range still leads to provisions in force, so this is a signal.",
        };
  }
  if (tier === "signal") {
    return lang === "bg"
      ? {
          proves: "Машинно доказано: нищо. Открито е автоматично, без доказателство.",
          doesNotProve: "Не е доказано, че препратката не работи. Проверете източника в ДВ, преди да разчитате на това.",
        }
      : {
          proves: "Lean proves: nothing. This is a heuristic signal with no proof.",
          doesNotProve: "Lean does not prove: that the reference is defective. Check the sources (link to ДВ) before relying on this signal.",
        };
  }
  return lang === "bg"
    ? {
        proves: `Машинно доказано: при тези факти препратката е „${v}“.`,
        doesNotProve: "Не е доказано, че фактите са прочетени вярно. Това проверяват източникът в ДВ и юристите.",
      }
    : {
        proves: `Lean proves: given these facts, the rule returns "${v}".`,
        doesNotProve: "Lean does not prove: that the facts were read correctly. That is checked against the sources (link to ДВ) and by human review (κ = …).",
      };
}

/** The kernel's defect names (`defect:<kind>` in the export) as the site's defect kinds. */
const LEAN_KIND: Record<string, DefectKind> = {
  actRepealed: "act-repealed",
  dangling: "dangling",
  repealed: "repealed",
  voided: "ks-voided",
  pending: "pending",
  absent: "absent",
  ambiguous: "ambiguous",
  misdirected: "misdirected",
};

/** A kernel verdict ("ok", "inactive", "defect:<kind>") in words. */
export function kernelVerdictWord(verdict: string, lang: Lang): string {
  if (verdict === "ok") return lang === "bg" ? "наред" : "in order";
  if (verdict === "inactive") return lang === "bg" ? "текстът с препратката не е в сила" : "the citing text is not in force";
  const kind = LEAN_KIND[verdict.replace(/^defect:/, "")];
  return kind ? VERDICT[kind][lang] : verdict;
}

/**
 * The boundary for one reference of the corpus, from what the kernel established about it
 * (`refKernel`). "In order" is said with Lean only for a reference the kernel checked, on the day
 * it was checked; a reference judged by nothing is out of scope, never in order.
 */
export function refTrustBoundary(state: RefKernelState, lang: Lang): TrustBoundary {
  if (state.kind === "out-of-scope") {
    const why =
      state.scope === "outside"
        ? lang === "bg" ? "актът не е сред проверените" : "the cited act is not in the corpus"
        : state.scope === "spent"
          ? lang === "bg"
            ? "параграфът само изменя друг акт и изменението вече е в сила"
            : "the § only amended another act, and that amendment has taken effect"
          : lang === "bg" ? "препратката е към целия акт" : "it cites the act as a whole";
    return lang === "bg"
      ? {
          proves: `Машинно доказано: нищо, защото ${why}.`,
          doesNotProve: "Не е доказано, че препратката е наред. Не сме проверили накъде води. Проверете източника.",
        }
      : {
          proves: `Lean proves: nothing. The reference is out of scope: ${why}.`,
          doesNotProve: "Lean does not prove: that the reference is in order. We did not check where it leads; check the source.",
        };
  }
  if (state.kind === "unchecked") {
    return lang === "bg"
      ? {
          proves: "Машинно доказано: нищо за тази препратка. Резултатът е по същото правило, но без доказателство.",
          doesNotProve: "Не е доказано, че препратката е наред. Проверете източника в ДВ.",
        }
      : {
          proves: "Lean proves: nothing about this reference. It was computed by the same rule, but no theorem was checked.",
          doesNotProve: "Lean does not prove: that the reference is in order. Check the ДВ source.",
        };
  }
  const v = kernelVerdictWord(state.verdict, lang);
  const thm = `${state.theorem} [${state.index}]`;
  const meaning =
    state.verdict === "ok"
      ? lang === "bg"
        ? ": разпоредбата, към която води, е в сила (Murtvi.ok_of_map)"
        : ": no defect of the specification holds, and the cited provision has a version in force (Murtvi.ok_of_map)"
      : "";
  return lang === "bg"
    ? {
        proves: `Машинно доказано: при записаните факти на ${state.asOf} препратката е „${v}“${meaning}. Теорема ${thm}.`,
        doesNotProve: "Не е доказано, че фактите са прочетени вярно от ДВ, нито че сме разчели препратката вярно. Това проверяват източникът и юристите.",
      }
    : {
        proves: `Lean proves: given the recorded facts, the rule returns “${v}” for this reference on ${state.asOf}${meaning}. Theorem ${thm}.`,
        doesNotProve: "Lean does not prove: that the facts were read correctly from ДВ, or that the citation was read correctly (which words lead to which provision). Those are checked against the sources and by human review.",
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
          proves: `Машинно доказано: при нашите факти на тази дата разпоредбата е „${v}“ (теорема ${check.kernel.theorem}).`,
          doesNotProve: "Не е доказано, че фактите са прочетени вярно от ДВ. Проверете източника.",
        }
      : {
          proves: `Lean proves: given the corpus facts, the rule returns “${v}” for this provision on this day (theorem ${check.kernel.theorem}).`,
          doesNotProve: "Lean does not prove: that the facts were read correctly from ДВ. Check the source.",
        };
  }
  return lang === "bg"
    ? {
        proves: `Машинно доказано: нищо за тази заявка. Отговорът е по същото правило, но без доказателство за тази препратка.`,
        doesNotProve: ok
          ? "Не е доказано, че разпоредбата е в сила, нито че фактите са прочетени вярно. Проверете източника в ДВ."
          : "Не е доказано, че препратката не работи, нито че фактите са прочетени вярно. Проверете източника в ДВ.",
      }
    : {
        proves: "Lean proves: nothing about this query. The answer is computed with the same rule as the certified findings, but no theorem was checked for this citation.",
        doesNotProve: ok
          ? "Lean does not prove: that the provision is in force, or that the facts were read correctly. Check the ДВ source."
          : "Lean does not prove: that the reference is defective, or that the facts were read correctly. Check the ДВ source.",
      };
}
