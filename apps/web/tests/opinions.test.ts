// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import bg from "@/messages/bg.json";
import { FindingOpinionsSection, type OpinionLabels } from "@/components/finding-opinions";
import { opinionsFor, type Opinion } from "@/lib/opinions";

const m = bg.review.opinions;
const fill = (s: string, vars: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k) => String(vars[k]));

const labels = (counts: Record<string, number>): OpinionLabels => ({
  title: m.title,
  counts: fill(m.counts, counts),
  none: m.none,
  give: m.give,
  note: m.note,
  method: m.method,
  conflict: m.conflict,
  issue: (number) => fill(m.issue, { number }),
  verdict: (v) => bg.review[v],
  role: (r) => bg.review.roles[r as keyof typeof bg.review.roles],
});

const op = (issue: number, verdict: Opinion["verdict"], extra: Partial<Opinion> = {}): Opinion => ({
  issue,
  url: `https://github.com/alethialabs-io/koigonapisa/issues/${issue}`,
  date: "2026-12-14",
  verdict,
  reading: "yes",
  facts: "yes",
  role: "attorney",
  conflict: false,
  ...extra,
});

const render = (id: string, all: Record<string, Opinion[]>) => {
  const data = opinionsFor(id, all);
  return renderToStaticMarkup(
    createElement(FindingOpinionsSection, { data, labels: labels(data.counts), reviewHref: `/pregled?target=${id}` }),
  );
};

describe("opinions", () => {
  it("counts verdicts and orders by issue", () => {
    const o = opinionsFor("f1", { f1: [op(9, "dispute"), op(3, "confirm"), op(5, "confirm"), op(7, "unclear")] });
    expect(o.counts).toEqual({ confirm: 2, dispute: 1, unclear: 1 });
    expect(o.opinions.map((x) => x.issue)).toEqual([3, 5, 7, 9]);
    expect(opinionsFor("nobody", {}).counts).toEqual({ confirm: 0, dispute: 0, unclear: 0 });
  });

  it("the committed file is keyed by finding id and well formed", () => {
    // Whatever the collection script last wrote must summarise without throwing.
    expect(() => opinionsFor("any-id")).not.toThrow();
  });

  it("renders an invitation when there are none", () => {
    const html = render("kdp-chl-14--r1", {});
    expect(html).toContain("Мнения на юристи");
    expect(html).toContain("Все още няма мнения.");
    expect(html).toContain('href="/pregled?target=kdp-chl-14--r1"');
    expect(html).toContain("Дайте вашето →");
    expect(html).toContain('href="/metodologia"');
    expect(html).not.toContain("issues/");
  });

  it("renders counts, a link per issue and the caveat", () => {
    const html = render("f1", { f1: [op(12, "confirm"), op(15, "dispute", { role: "magistrate", conflict: true })] });
    expect(html).toContain("Потвърждават: 1 · Оспорват: 1 · Неясно: 0");
    expect(html).toContain('href="https://github.com/alethialabs-io/koigonapisa/issues/12"');
    expect(html).toContain("Сигнал №15");
    expect(html).toContain("магистрат");
    expect(html).toContain("деклариран конфликт");
    expect(html).toContain("„Потвърдено от юрист“ само чрез измерения преглед по протокола");
    expect(html).not.toContain("Все още няма мнения.");
  });
});
