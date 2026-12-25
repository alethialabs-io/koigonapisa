import { describe, expect, it } from "vitest";
import bg from "@/messages/bg.json";
import en from "@/messages/en.json";

/** Every Bulgarian string with its dotted key. */
function strings(o: unknown, path: string[] = []): [string, string][] {
  if (typeof o === "string") return [[path.join("."), o]];
  if (Array.isArray(o)) return o.flatMap((v, i) => strings(v, [...path, String(i)]));
  if (o && typeof o === "object") return Object.entries(o).flatMap(([k, v]) => strings(v, [...path, k]));
  return [];
}

const all = strings(bg);

describe("bg.json fixed terms (bulgarian-copy skill, §4)", () => {
  it("never says „мъртва“ or „находка“, in bg.json or in the Bulgarian strings left in en.json", () => {
    expect([...all, ...strings(en)].filter(([, s]) => /мъртв|находк/i.test(s))).toEqual([]);
  });

  it("says „машинно проверено“, not „ядрото“ / „доказано“, outside the methodology and the licence lines", () => {
    const allowed = /^(pages\.method\.|pages\.about\.license$|footer\.license$|pages\.support\.)/;
    const bad = all.filter(([k, s]) => !allowed.test(k) && /ядро|доказано от/i.test(s));
    expect(bad).toEqual([]);
  });

  it("names only @koigonapisa.bg addresses", () => {
    const emails = all.flatMap(([, s]) => s.match(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g) ?? []);
    for (const e of emails) expect(e).toMatch(/@koigonapisa\.bg$/);
  });
});
