// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { nameKeys, namesMatch, textListsName, transliterate } from "@/lib/lawyer-names";
import { REGISTER_UA, barListed, notaryListed, notaryRows, pageText, registerLookup } from "@/lib/lawyer-register";

describe("names: Cyrillic and Latin", () => {
  it("transliterates by the streamlined system", () => {
    expect(transliterate("щастлива")).toBe("shtastliva");
    expect(transliterate("мария")).toBe("maria");
    expect(transliterate("юлия")).toBe("yulia");
    expect(transliterate("жечев")).toBe("zhechev");
  });

  it("folds the usual spelling variants", () => {
    expect(nameKeys("Hristo")).toEqual(nameKeys("Khristo"));
    expect(nameKeys("Мария")).toEqual(nameKeys("Mariya"));
    expect(nameKeys("Юлиян")).toEqual(nameKeys("Julian"));
    expect(nameKeys("Цветков")).toEqual(nameKeys("Tzvetkov"));
  });

  it("matches a certificate's name with the register's three names", () => {
    expect(namesMatch("Anna Ivanova", "Анна Петрова Иванова")).toBe(true);
    expect(namesMatch("ANNA PETROVA IVANOVA", "Анна Петрова Иванова")).toBe(true);
    expect(namesMatch("Анна Иванова", "Анна Петрова Иванова")).toBe(true);
    expect(namesMatch("Hristo Georgiev", "Христо Иванов Георгиев")).toBe(true);
    expect(namesMatch("Мария Стоянова", "Мaрия Стоянова")).toBe(true); // a Latin „a“ in the register
  });

  it("refuses another person, another order, or a single name", () => {
    expect(namesMatch("Anna Ivanova", "Анна Петрова Иванчева")).toBe(false);
    expect(namesMatch("Ivanova Anna", "Анна Петрова Иванова")).toBe(false);
    expect(namesMatch("Anna", "Анна Петрова Иванова")).toBe(false);
    expect(namesMatch("Boris Ivanov", "Анна Петрова Иванова")).toBe(false);
    expect(namesMatch("Anna Petrova Ivanova Georgieva", "Анна Петрова Иванова")).toBe(false);
  });

  it("finds a name in a page's text only when its words stand close together", () => {
    expect(textListsName("Адвокати Анна Петрова Иванова Личен номер 1100012345 САК", "Anna Ivanova")).toBe(true);
    expect(textListsName("Анна е в менюто. Още думи тук и там. Иванова е другаде", "Anna Ivanova")).toBe(false);
  });
});

describe("the bar register's answer", () => {
  const hit = "Резултати Адвокати Анна Петрова Иванова Личен номер 1100012345 Адвокатска колегия София";
  it("lists the name under the number", () => {
    expect(barListed(hit, "1100012345", "Anna Ivanova")).toBe(true);
  });
  it("another name, another number, or no results", () => {
    expect(barListed(hit, "1100012345", "Boris Ivanov")).toBe(false);
    expect(barListed(hit, "1100099999", "Anna Ivanova")).toBe(false);
    expect(barListed("Няма намерени резултати", "1100012345", "Anna Ivanova")).toBe(false);
  });
  it("reads a page as text", () => {
    expect(pageText("<p>Анна&nbsp;<b>Иванова</b></p><script>x</script><select><option>Пловдив</option></select>")).toBe("Анна Иванова");
  });
});

const notaryPage = `<div class="views-row"><div class="node-notary node-teaser"><a href="/user/1">
  <div class="field-name-field-notary-id">042</div>
  <div class="field-name-field-first-name">Анна Петрова Иванова</div>
  <div class="field-name-field-notary-type">Нотариус</div>
  <div class="field-city">София</div></a></div>
  <div class="node-notary node-teaser"><a href="/user/2">
  <div class="field-name-field-notary-id">043</div>
  <div class="field-name-field-first-name">Борис Иванов Петров</div>
  <div class="field-name-field-notary-type">Помощник-нотариус</div></a></div></div>`;

describe("the notary chamber's answer", () => {
  it("reads the rows", () => {
    expect(notaryRows(notaryPage)).toEqual([
      { id: "042", name: "Анна Петрова Иванова", type: "Нотариус" },
      { id: "043", name: "Борис Иванов Петров", type: "Помощник-нотариус" },
    ]);
  });
  it("a notary with this number and name", () => {
    expect(notaryListed(notaryPage, "42", "Anna Ivanova")).toBe(true);
    expect(notaryListed(notaryPage, "042", "Анна Иванова")).toBe(true);
  });
  it("another number, another name, or an assistant", () => {
    expect(notaryListed(notaryPage, "43", "Anna Ivanova")).toBe(false);
    expect(notaryListed(notaryPage, "42", "Boris Petrov")).toBe(false);
    expect(notaryListed(notaryPage, "43", "Boris Petrov")).toBe(false);
  });
});

describe("registerLookup: one search, nothing else", () => {
  const stub = (pages: string[], calls: { url: string; init?: RequestInit }[]) =>
    (async (url: string, init?: RequestInit) => {
      calls.push({ url, init });
      const body = pages.shift();
      if (body === undefined) throw new Error("no more pages");
      return new Response(body, { status: body === "500" ? 500 : 200, headers: { "set-cookie": "s=1; Path=/" } });
    }) as unknown as typeof fetch;

  it("advocates: the form once, then one search by number", async () => {
    const calls: { url: string; init?: RequestInit }[] = [];
    const form = '<input name="__RequestVerificationToken" type="hidden" value="tok" />';
    const answer = await registerLookup("advocate", "11000 12345", "Anna Ivanova", stub([form, `<div>Анна Петрова Иванова</div><div>1100012345</div>`], calls));
    expect(answer).toBe("listed");
    expect(calls).toHaveLength(2);
    expect(calls[1]!.init?.method).toBe("POST");
    expect(String(calls[1]!.init?.body)).toContain("IdentityNumber=1100012345");
    expect((calls[1]!.init?.headers as Record<string, string>)["User-Agent"]).toBe(REGISTER_UA);
    expect((calls[1]!.init?.headers as Record<string, string>).Cookie).toBe("s=1");
  });

  it("advocates: a different name is not listed", async () => {
    const form = '<input name="__RequestVerificationToken" value="tok">';
    expect(await registerLookup("advocate", "1100012345", "Boris Ivanov", stub([form, "Анна Петрова Иванова 1100012345"], []))).toBe("not-listed");
  });

  it("notaries: one search by number", async () => {
    const calls: { url: string; init?: RequestInit }[] = [];
    expect(await registerLookup("notary", "42", "Anna Ivanova", stub([notaryPage], calls))).toBe("listed");
    expect(calls).toHaveLength(1);
    expect(calls[0]!.url).toContain("field_notary_id_value=042");
  });

  it("a register that does not answer is never a match", async () => {
    expect(await registerLookup("advocate", "1100012345", "Anna Ivanova", stub(["500"], []))).toBe("unavailable");
    expect(await registerLookup("advocate", "1100012345", "Anna Ivanova", stub(["no token here"], []))).toBe("unavailable");
    expect(await registerLookup("notary", "42", "Anna Ivanova", stub([], []))).toBe("unavailable");
  });

  it("no lookup for routes without a public search by number", async () => {
    const calls: { url: string }[] = [];
    expect(await registerLookup("magistrate", "123", "Anna Ivanova", stub([notaryPage], calls))).toBe("unavailable");
    expect(await registerLookup("academic", "123", "Anna Ivanova", stub([notaryPage], calls))).toBe("unavailable");
    expect(calls).toHaveLength(0);
  });
});

describe("registerLookup: fixed hosts", () => {
  it("only bar-register.bg and notary-chamber.bg, and a redirect elsewhere is no answer", async () => {
    const hosts: string[] = [];
    const f = (async (url: string) => {
      hosts.push(new URL(url).host);
      return new Response(null, { status: 302, headers: { location: "http://10.0.0.1/" } });
    }) as unknown as typeof fetch;
    expect(await registerLookup("advocate", "1100012345", "Anna Ivanova", f)).toBe("unavailable");
    expect(await registerLookup("notary", "42", "Anna Ivanova", f)).toBe("unavailable");
    expect(hosts).toEqual(["bar-register.bg", "notary-chamber.bg"]);
  });
});
