// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import path from "node:path";
import type { Finding, Unit } from "@murtvi/schema";
import { describe, expect, it } from "vitest";
import bg from "@/messages/bg.json";
import {
  CLASSIFICATIONS,
  REGISTRY_MARKER,
  ROUTES,
  VERDICT_MARKER,
  adjudicating,
  citedByAct,
  countable,
  decide,
  lawyerQueue,
  nearestUnit,
  normalizeNumber,
  kepSignIn,
  emailNeeded,
  firstInvalid,
  parseLawyerForm,
  registryIssue,
  verdictIssue,
  versionAt,
  type Decision,
  type StoredVerdict,
  type VerdictRecord,
} from "@/lib/lawyer";
import { fingerprint, lawyerId, personKey, seal, unseal } from "@/lib/lawyer-crypto";
import { REPO, readJson } from "./helpers";

const SECRET = "x".repeat(40);
const CASES = readJson(path.join(REPO, "pipeline/tests/fixtures/lawyers/cases.json")) as {
  fingerprints: { finding: Finding; src: Unit; tgt: Unit | null; fingerprint: string }[];
  decide: { name: string; lines: StoredVerdict[]; status: string }[];
};

function form(fields: Record<string, string>): FormData {
  const fd = new FormData();
  for (const [k, v] of Object.entries(fields)) fd.set(k, v);
  return fd;
}

describe("the rule, as the pipeline has it", () => {
  it.each(CASES.decide.map((c) => [c.name, c] as const))("%s", (_, c) => {
    expect(decide(c.lines).status).toBe(c.status);
  });

  it("counts only verified, unrevoked lawyers without a conflict", () => {
    const lines: StoredVerdict[] = [
      { issue: 1, finding: "f", reviewer: "L-a", verdict: "confirm" },
      { issue: 2, finding: "f", reviewer: "L-b", verdict: "confirm", conflict: true },
      { issue: 3, finding: "f", reviewer: "L-x", verdict: "confirm" },
      { issue: 4, finding: "f", reviewer: "L-r", verdict: "confirm" },
    ];
    const reg = {
      "L-a": { route: "advocate", verified: "2026-12-22", by: "register" },
      "L-b": { route: "academic", verified: "2026-12-22", by: "maintainer" },
      "L-r": { route: "notary", verified: "2026-12-22", by: "maintainer", revoked: true },
    } as const;
    expect(countable(lines, reg).map((v) => v.issue)).toEqual([1]);
  });

  it("makes a newcomer the third lawyer only while a dissent waits", () => {
    const d = decide([
      { issue: 1, finding: "f", reviewer: "L-a", verdict: "confirm" },
      { issue: 2, finding: "f", reviewer: "L-b", verdict: "dispute" },
    ]);
    expect(adjudicating(d, "L-c")).toBe(true);
    expect(adjudicating(d, undefined)).toBe(true);
    expect(adjudicating(d, "L-a")).toBe(false);
    expect(adjudicating(decide([{ issue: 1, finding: "f", reviewer: "L-a", verdict: "confirm" }]), "L-c")).toBe(false);
  });
});

describe("fingerprint", () => {
  it.each(CASES.fingerprints.map((c, i) => [i, c] as const))("matches the pipeline's aireview.fingerprint (%i)", (_, c) => {
    expect(fingerprint(c.finding, c.src, c.tgt ?? undefined)).toBe(c.fingerprint);
  });

  it("finds the nearest ancestor and the version of the day", () => {
    const units = new Map([["chl-9", { slug: "chl-9" }]]);
    expect(nearestUnit(units, "chl-9/al-2/t-1")?.slug).toBe("chl-9");
    expect(nearestUnit(units, "chl-10")).toBeUndefined();
    const vs = CASES.fingerprints[0]!.src.versions;
    expect(versionAt(vs, "2019-12-31")?.text).toMatch(/старо/);
    expect(versionAt(vs, "2020-01-01")?.text).toMatch(/ново/);
    expect(versionAt(vs, "2009-01-01")).toBeUndefined();
  });
});

describe("tokens and ids", () => {
  it("seals and opens for one purpose only, until it expires", () => {
    const tok = seal({ a: 1, name: "Анна" }, "email", SECRET, 1000, 0);
    expect(unseal(tok, "email", SECRET, 999)).toEqual({ a: 1, name: "Анна" });
    expect(unseal(tok, "email", SECRET, 1000)).toBeUndefined();
    expect(unseal(tok, "session-v2", SECRET, 0)).toBeUndefined();
    expect(unseal(tok, "email", "y".repeat(40), 0)).toBeUndefined();
    expect(unseal(tok.slice(0, -2) + "AA", "email", SECRET, 0)).toBeUndefined();
    expect(tok).not.toMatch(/Анна|name/);
  });

  it("gives one lawyer one pseudonym however the number is typed", () => {
    const id = lawyerId("advocate", "1100 012.345", SECRET);
    expect(id).toMatch(/^L-[0-9a-f]{10}$/);
    expect(lawyerId("advocate", "1100012345", SECRET)).toBe(id);
    expect(lawyerId("notary", "1100012345", SECRET)).not.toBe(id);
    expect(lawyerId("advocate", "1100012345", "z".repeat(40))).not.toBe(id);
    expect(normalizeNumber("№ 0123. 45")).toBe("012345");
  });
});

describe("the form", () => {
  const verdict = { finding: "zpp-chl-6--r1", verdict: "confirm" };

  it("takes a signed-in lawyer's answer without identity", () => {
    const r = parseLawyerForm(form({ ...verdict, classification: "obsolete-harmless", note: " бележка " }), false);
    expect(r.ok && r.verdict).toEqual({ finding: "zpp-chl-6--r1", verdict: "confirm", classification: "obsolete-harmless", note: "бележка", conflict: false });
  });

  it("asks a new lawyer who they are, with consent", () => {
    const id = { name: "Анна Иванова", route: "advocate", number: "1100012345", email: "a@example.bg" };
    expect(parseLawyerForm(form({ ...verdict, ...id }), true)).toMatchObject({ ok: false, errors: { consent: expect.any(String) } });
    const r = parseLawyerForm(form({ ...verdict, ...id, consent: "on", publicName: "on" }), true);
    expect(r.ok && r.identity).toEqual({ ...id, publicName: true, consent: true });
  });

  it("with a КЕП the email is optional, and still checked when given", () => {
    const id = { name: "Анна Иванова", route: "advocate", number: "1100012345", consent: "on" };
    const r = parseLawyerForm(form({ ...verdict, ...id, how: "kep" }), true);
    expect(r.ok && r.how).toBe("kep");
    expect(r.ok && r.identity?.email).toBeUndefined();
    expect(parseLawyerForm(form({ ...verdict, ...id, how: "kep", email: "nope" }), true).ok).toBe(false);
    // there is no email route: whatever `how` says, it is a КЕП (a file, or a card)
    expect(parseLawyerForm(form({ ...verdict, ...id, how: "email" }), true)).toMatchObject({ ok: true, how: "kep" });
    expect(parseLawyerForm(form({ ...verdict, ...id, how: "card" }), true)).toMatchObject({ ok: true, how: "card" });
  });

  it("with a КЕП, asks for an email only where no register can be looked up", () => {
    const id = { name: "Анна Иванова", number: "1100012345", consent: "on", how: "kep" };
    expect(parseLawyerForm(form({ ...verdict, ...id, route: "advocate" }), true).ok).toBe(true);
    expect(parseLawyerForm(form({ ...verdict, ...id, route: "notary" }), true).ok).toBe(true);
    for (const route of ["magistrate", "academic"])
      expect(parseLawyerForm(form({ ...verdict, ...id, route }), true)).toMatchObject({ ok: false, errors: { email: "too_small" } });
    expect(parseLawyerForm(form({ ...verdict, ...id, route: "academic", email: "a@example.bg" }), true).ok).toBe(true);
    expect(emailNeeded("kep", "advocate")).toBe(false);
    expect(emailNeeded("kep", "magistrate")).toBe(true);
    expect(emailNeeded("card", "advocate")).toBe(false);
  });

  it("focuses the first refused field in the order of the form, not of the errors", () => {
    // an empty form: nothing chosen, nothing typed, no consent
    const r = parseLawyerForm(form({ finding: verdict.finding, how: "kep" }), true);
    expect(r.ok).toBe(false);
    const errors = r.ok ? {} : r.errors;
    expect(Object.keys(errors).sort()).toEqual(["consent", "email", "name", "number", "route", "verdict"]);
    expect(firstInvalid(errors)).toBe("verdict");
    expect(firstInvalid({ consent: "invalid_value", name: "too_small" })).toBe("name");
    // the owner's case: everything filled but the consent box
    expect(firstInvalid({ consent: "invalid_value" })).toBe("consent");
    expect(firstInvalid({})).toBeUndefined();
  });

  it("rejects an unknown answer, classification or route", () => {
    expect(parseLawyerForm(form({ ...verdict, verdict: "maybe" }), false).ok).toBe(false);
    expect(parseLawyerForm(form({ ...verdict, classification: "nonsense" }), false).ok).toBe(false);
    const bad = parseLawyerForm(form({ ...verdict, name: "Ан", route: "judge", number: "<x>", email: "nope", consent: "on" }), true);
    expect(bad.ok ? [] : Object.keys(bad.errors).sort()).toEqual(["email", "name", "number", "route"]);
  });
});

describe("who may act under a register number after a КЕП (kepSignIn)", () => {
  it("a session only when the register lists the full name now, or for the holder already approved", () => {
    expect(kepSignIn(undefined, "H-a", "listed")).toBe("listed");
    expect(kepSignIn(undefined, "H-a", "not-listed")).toBe("pending");
    expect(kepSignIn(undefined, "H-a", "unavailable")).toBe("pending");
    expect(kepSignIn({ holder: "H-a" }, "H-a", "unavailable")).toBe("returning");
  });
  it("never for someone else's approved number, a revoked one, or one approved without a КЕП", () => {
    expect(kepSignIn({ holder: "H-a" }, "H-b", "listed")).toBe("pending");
    expect(kepSignIn({ holder: "H-a", revoked: true }, "H-a", "listed")).toBe("pending");
    expect(kepSignIn({ holder: "H-a", revoked: true }, "H-a", "not-listed")).toBe("pending");
    expect(kepSignIn({}, "H-a", "listed")).toBe("pending");
    // a certificate without a personal number is never „the same person“
    expect(kepSignIn({}, undefined, "unavailable")).toBe("pending");
    expect(kepSignIn({ holder: "H-a" }, undefined, "listed")).toBe("pending");
  });
  it("a namesake is not the same person: the key covers the personal number, not just the name", () => {
    const S = "a-secret-a-secret-a-secret-a-secret!";
    const anna1 = personKey("PNOBG-1111111111", "Anna Ivanova", S);
    const anna2 = personKey("PNOBG-2222222222", "Anna Ivanova", S);
    expect(anna1).not.toBe(anna2);
    expect(personKey("pnobg-1111111111 ", "АННА ИВАНОВА", S)).toBe(anna1);
    expect(personKey("PNOBG-1111111111", "Boris Ivanov", S)).not.toBe(anna1);
    expect(personKey("PNOBG-1111111111", "Anna Ivanova", `${S}x`)).not.toBe(anna1);
    expect(anna1).not.toContain("1111111111");
    expect(kepSignIn({ holder: anna1 }, anna2, "unavailable")).toBe("pending");
    expect(kepSignIn({ holder: anna1 }, anna1, "unavailable")).toBe("returning");
  });
});

describe("public issues", () => {
  const rec: VerdictRecord = {
    v: 1, finding: "zpp-chl-6--r1", fingerprint: "0123456789abcdef", kind: "repealed", tgt: "zpp/chl-9", reviewer: "L-0123456789",
    verdict: "dispute", classification: "implicit-amendment", note: "Виж ДВ бр. 5/2020 @someone ```", conflict: false, adjudicates: true,
  };

  it("carry the pseudonym and the answer, never identity, and nobody can be pinged", () => {
    const issue = verdictIssue(rec, { id: rec.finding }, "https://zakon.alethialabs.io");
    expect(issue.labels).toEqual(["lawyer-verdict", "dispute"]);
    expect(issue.body).toContain(VERDICT_MARKER);
    expect(issue.body).toContain("L-0123456789");
    expect(issue.body).not.toMatch(/@someone/);
    const json = issue.body.slice(issue.body.indexOf(VERDICT_MARKER)).split("```json\n")[1]!.split("\n```")[0]!;
    expect(JSON.parse(json)).toEqual(rec);
  });

  it("name a lawyer only when they opted in", () => {
    const anon = registryIssue({ v: 1, id: "L-1", route: "academic", by: "maintainer" }, "https://x");
    expect(anon.body).toContain(REGISTRY_MARKER);
    expect(anon.body).not.toMatch(/"name"|"number"/);
    const named = registryIssue({ v: 1, id: "L-1", route: "advocate", by: "register", name: "Анна", number: "1100" }, "https://x");
    expect(named.body).toContain("Анна");
    expect(named.labels).toEqual(["lawyer-registry"]);
  });

  it("a lawyer checked by КЕП and register: no number, the name only if asked", () => {
    const kep = registryIssue({ v: 1, id: "L-2", route: "notary", by: "kep" }, "https://x");
    expect(kep.title).toBe("[Юрист проверен] L-2");
    expect(kep.body).toContain("вход с КЕП");
    expect(kep.body).toContain('"by": "kep"');
    expect(kep.body).not.toContain("number");
  });
});

describe("the queue", () => {
  const f = (id: string, act: string, year: string, extra: Partial<Finding> = {}) =>
    ({ id, act, tier: "probable", asOf: "2026-12-19", brokenSince: { date: `${year}-01-01` }, ...extra }) as unknown as Finding;
  const open: Decision = { status: "open", confirm: [], dispute: [], unclear: [], counted: [] };
  const dec = (over: Record<string, Partial<Decision>>) => (id: string) => ({ ...open, ...over[id] });

  it("puts disputes, then one-short, then curated, oldest, most-cited first; leaves out the settled", () => {
    const all = [
      f("auto-old", "auto", "1999"),
      f("cur-new", "big", "2020"),
      f("cur-old-small", "small", "2001"),
      f("cur-old-big", "big", "2001"),
      f("one", "auto", "2024"),
      f("fight", "auto", "2025"),
      f("done", "big", "2001"),
      f("proven", "big", "2001", { tier: "proven" }),
    ];
    const q = lawyerQueue(
      all,
      dec({ one: { confirm: ["L-a"] }, fight: { status: "contested", confirm: ["L-a"], dispute: ["L-b"] }, done: { status: "confirmed" } }),
      { automatic: new Set(["auto"]), citedBy: citedByAct([{ act: "big", inDegree: 9 }, { act: "small", inDegree: 1 }, { act: "big", inDegree: 1 }]) },
    );
    expect(q.map((x) => x.finding.id)).toEqual(["fight", "one", "cur-old-big", "cur-old-small", "cur-new", "auto-old"]);
  });
});

describe("messages", () => {
  const m = bg.lawyers as Record<string, unknown> & { routes: Record<string, string>; classifications: Record<string, string>; verdict: Record<string, string> };

  it("name every route, classification and answer", () => {
    for (const r of ROUTES) expect(m.routes[r]).toBeTruthy();
    for (const c of CLASSIFICATIONS) expect(m.classifications[c]).toBeTruthy();
    expect(Object.keys(m.verdict).sort()).toEqual(["confirm", "dispute", "unclear"]);
  });

  it("say „неработеща“, never „мъртва“, and never „находка“", () => {
    expect(JSON.stringify(bg.lawyers)).not.toMatch(/мъртв|находк/i);
  });

  it("name Борислав Борисов as the data controller, with only the privacy@ address", () => {
    const privacy = (bg.lawyers.privacy as string[]).join("\n");
    expect(privacy).toContain("Администратор на данните е Борислав Борисов");
    expect(privacy).toContain("privacy@koigonapisa.bg");
    expect(privacy).not.toMatch(/Alethia/);
    const emails = privacy.match(/[\w.+-]+@[\w.-]+\.\w+/g) ?? [];
    for (const e of emails) expect(e).toMatch(/@koigonapisa\.bg$/);
  });
});
