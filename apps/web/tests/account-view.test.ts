// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { AccountOp } from "@/lib/account-ops";
import { ACCOUNT_HASH, accountView, avatarLetter, bgDate, opensAccount } from "@/lib/account-view";
import type { Account } from "@/lib/accounts";
import { MERGED } from "@/lib/redirects";

vi.mock("server-only", () => ({}));

const account: Account = {
  v: 1,
  id: "U-0123456789",
  created: "2026-12-24",
  passkeys: [{ id: "a".repeat(20), publicKey: "SECRET-KEY", alg: -7, signCount: 3, created: "2026-12-24" }],
  lawyer: { id: "L-0000000001", route: "advocate", holder: "H-secret", since: "2026-12-24" },
  name: "борислав",
  gen: 2,
};

describe("the profile dialog (components/account/account-menu.tsx)", () => {
  it("opens on #profil and on the old #vhod, nothing else", () => {
    expect(ACCOUNT_HASH).toBe("#profil");
    expect(opensAccount("#profil")).toBe(true);
    expect(opensAccount("#vhod")).toBe(true);
    expect(opensAccount("")).toBe(false);
    expect(opensAccount("#zadachi")).toBe(false);
    expect(opensAccount("#profili")).toBe(false);
  });

  it("the old pages redirect to a fragment that opens it", () => {
    for (const from of ["/profil", "/vhod"]) {
      const to = MERGED[from] ?? "";
      expect(to.startsWith("/")).toBe(true);
      expect(opensAccount(to.slice(to.indexOf("#")))).toBe(true);
    }
  });

  it("signed out: only whether accounts are on", () => {
    expect(accountView(undefined, undefined, { configured: true, forum: true })).toEqual({ signedIn: false, configured: true });
    expect(accountView(undefined, account, { configured: false, forum: false })).toEqual({ signedIn: false, configured: false });
  });

  it("signed in: who, the lawyer link, passkeys by id and date, never a key, a holder or a generation", () => {
    const v = accountView({ a: account.id, l: "L-0000000001", r: "advocate", g: 2 }, account, { configured: true, forum: true });
    expect(v).toEqual({
      signedIn: true,
      configured: true,
      id: "U-0123456789",
      lawyer: "L-0000000001",
      name: "борислав",
      passkeys: [{ id: "a".repeat(20), created: "2026-12-24" }],
      forum: true,
    });
    const json = JSON.stringify(v);
    for (const secret of ["SECRET-KEY", "H-secret", "signCount", "gen"]) expect(json).not.toContain(secret);
  });

  it("a КЕП session with no account: the lawyer, no passkeys, no forum name", () => {
    const v = accountView({ l: "L-0000000001", r: "advocate" }, undefined, { configured: false, forum: true });
    expect(v).toEqual({ signedIn: true, configured: false, lawyer: "L-0000000001", passkeys: [], forum: false });
  });

  it("the avatar shows the name's first letter, capitalised, else an icon", () => {
    expect(avatarLetter(accountView({ a: account.id }, account, { configured: true, forum: true }))).toBe("Б");
    expect(avatarLetter(accountView({ a: account.id }, { ...account, name: undefined }, { configured: true, forum: true }))).toBeUndefined();
    expect(avatarLetter({ signedIn: false, configured: true })).toBeUndefined();
    expect(avatarLetter(undefined)).toBeUndefined();
  });

  it("dates as Bulgarians write them", () => {
    expect(bgDate("2026-12-24")).toBe("24.12.2026");
    expect(bgDate("2026-12-24T10:00:00Z")).toBe("24.12.2026");
  });

  it("the server takes only the four operations, delete only when confirmed", () => {
    expect(AccountOp.safeParse({ op: "sign-out" }).success).toBe(true);
    expect(AccountOp.safeParse({ op: "delete", confirm: true }).success).toBe(true);
    expect(AccountOp.safeParse({ op: "delete" }).success).toBe(false);
    expect(AccountOp.safeParse({ op: "delete", confirm: "on" }).success).toBe(false);
    expect(AccountOp.safeParse({ op: "name", name: "Иван" }).success).toBe(true);
    expect(AccountOp.safeParse({ op: "drop-passkey", id: "x".repeat(20) }).success).toBe(true);
    expect(AccountOp.safeParse({ op: "drop-passkey", id: "x".repeat(2000) }).success).toBe(false);
    expect(AccountOp.safeParse({ op: "become-lawyer" }).success).toBe(false);
  });
});

describe("the pages cut on 26.12", () => {
  const pages = readdirSync(path.join(import.meta.dirname, "../app/[locale]"));
  it("have no page of their own any more, only their redirects", () => {
    for (const gone of ["profil", "vhod", "vklyuchete-se"]) {
      expect(pages).not.toContain(gone);
      expect(MERGED[`/${gone}`]).toBeDefined();
    }
  });
  it("are not in the navigation, the footer, the palette or the sitemap", async () => {
    const { PLACES } = await import("@/lib/nav");
    const hrefs = PLACES.map((p) => p.href);
    for (const gone of Object.keys(MERGED)) expect(hrefs).not.toContain(gone);
    const { sitemapPaths } = await import("@/lib/sitemap");
    const all = new Set(sitemapPaths());
    for (const gone of Object.keys(MERGED)) expect(all.has(gone)).toBe(false);
    expect(all.has("/za-proekta")).toBe(true);
  });
});
