// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { getTranslations } from "next-intl/server";
import { CopyButton } from "./copy-button";

export interface CiteLine {
  label: string;
  value: string;
  href?: string;
}

/**
 * „Цитирайте“ (docs/DESIGN.md „Cite box“): what a lawyer, a journalist or an AI needs to cite a
 * finding or a provision, one fact per line, and the whole as plain text to copy.
 */
export async function CiteBox({ lines, text, id = "cite", copy = true }: { lines: CiteLine[]; text: string; id?: string; /** Off where the page already has „Копирайте цитата“. */ copy?: boolean }) {
  const t = await getTranslations("finding");
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="ui-cite scroll-mt-20 p-3.5">
      <div className="flex items-center justify-between gap-3">
        <h2 id={`${id}-h`} className="font-sans t-label font-medium text-text-primary">{t("citeTitle")}</h2>
        {copy ? <CopyButton text={text} label={t("copyCitation")} done={t("copied")} failed={t("copyFailed")} /> : null}
      </div>
      <dl className="mt-2 grid gap-x-4 gap-y-1 sm:grid-cols-[9rem_1fr]">
        {lines.map((l) => (
          <div key={l.label} className="contents">
            <dt className="font-sans t-meta text-text-tertiary sm:pt-[3px]">{l.label}</dt>
            <dd className="min-w-0 break-words text-text-primary">
              {l.href ? (
                <a href={l.href} className="mc-link" rel="noopener">{l.value}</a>
              ) : (
                l.value
              )}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
