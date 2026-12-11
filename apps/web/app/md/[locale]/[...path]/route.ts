// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { prerenderedFindings } from "@/lib/render-budget";
import { getAct, getActs, getAllFindings, getFinding, getIndex } from "@/lib/data";
import { actMarkdown, findingMarkdown, provisionMarkdown } from "@/lib/markdown";
import type { Lang } from "@/lib/trust";

/**
 * Markdown twins. Public URLs (`/akt/zpp.md`, `/en/nahodka/{id}.md`) are rewritten here by
 * proxy.ts; see lib/md-route.ts.
 */
// Acts and the findings within the prerender budget (lib/render-budget.ts) are prerendered; the rest and unit twins render on first request (see the unit page).
export const dynamicParams = true;

export function generateStaticParams() {
  const out: { locale: string; path: string[] }[] = [];
  for (const locale of ["bg", "en"]) {
    for (const a of getActs()) {
      out.push({ locale, path: ["akt", a.summary.slug] });
    }
    for (const f of prerenderedFindings(getAllFindings())) out.push({ locale, path: ["nahodka", f.id] });
  }
  return out;
}

const md = (body: string) => new Response(body, { headers: { "Content-Type": "text/markdown; charset=utf-8" } });

export async function GET(_req: Request, { params }: { params: Promise<{ locale: string; path: string[] }> }) {
  const { locale, path } = await params;
  const lang: Lang = locale === "en" ? "en" : "bg";
  const index = getIndex();
  const opts = { demo: index.demo, asOf: index.asOf };
  const [kind, first, ...rest] = path;
  if (kind === "nahodka" && first && rest.length === 0) {
    const f = getFinding(first);
    if (f) return md(findingMarkdown(f, lang, { demo: index.demo }) + "\n");
  }
  if (kind === "akt" && first) {
    const act = getAct(first);
    if (act && rest.length === 0) return md(actMarkdown(act, lang, opts));
    const unit = act?.units.find((u) => u.slug === rest.join("/"));
    if (act && unit) return md(provisionMarkdown(act, unit, lang, opts));
  }
  return new Response("Not found\n", { status: 404, headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
