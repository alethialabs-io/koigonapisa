// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * One lookup in a public register for one lawyer who signed in with a КЕП
 * (docs/REVIEW-LAWYERS.md §3): is the name in their certificate listed under the number they
 * gave? As scripts/check-bar-register.py: one search for that one number, nothing else read,
 * nothing kept but the answer.
 *
 * - advocates: bar-register.bg (Висш адвокатски съвет), search by „личен номер“;
 * - notaries: notary-chamber.bg, search by the notary's number.
 *
 * Other routes have no public lookup by number: a maintainer checks them. The hosts are fixed
 * here and never come from input; redirects may not leave them (safe-fetch.ts).
 */

import { LOOKUP_ROUTES, type Route } from "./lawyer";
import { sameFullName } from "./lawyer-names";
import { fetchSameHost, readCapped } from "./safe-fetch";

export const REGISTER_UA = "koigonapisa-register-check/1 (one lookup per registration)";
const BAR_SEARCH = "https://bar-register.bg/search";
const NOTARY_SEARCH = "https://notary-chamber.bg/bg/notaries";
const NO_RESULTS = "Няма намерени резултати";
/** A results page is tens of kilobytes; refuse to read more than this. */
const PAGE_MAX_BYTES = 2 * 1024 * 1024;

/** The page's text, read from the register's own host only, at most PAGE_MAX_BYTES. */
async function page(url: string, init: RequestInit, f: Fetch): Promise<{ res: Response; html: string } | undefined> {
  const res = await fetchSameHost(url, init, f);
  if (!res.ok) return undefined;
  const body = await readCapped(res, PAGE_MAX_BYTES);
  return body ? { res, html: new TextDecoder().decode(body) } : undefined;
}

/** `listed`: the name is under the number; `not-listed`: it is not; `unavailable`: no answer. */
export type RegisterAnswer = "listed" | "not-listed" | "unavailable";

type Fetch = typeof fetch;

/** The routes we can look up automatically. */
export function lookupRoute(route: Route): boolean {
  return LOOKUP_ROUTES.includes(route);
}

/** The visible text of a page, without scripts, styles and the form's option lists. */
export function pageText(raw: string): string {
  return raw
    .replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, " ")
    .replace(/<option\b[\s\S]*?<\/option>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&quot;/g, '"')
    .replace(/&#x([0-9a-f]+);/gi, (_, h: string) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d: string) => String.fromCodePoint(Number(d)))
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ")
    .trim();
}

interface BarRow {
  name: string;
  latin: string;
  number: string;
  kind: string;
  status: string;
}

/** The people a bar-register.bg results page lists (its „attorney-card“ blocks). */
export function barRows(raw: string): BarRow[] {
  const rows: BarRow[] = [];
  for (const block of raw.split(/class="card mb-3 attorney-card"/).slice(1)) {
    const card = block.split(/class="card mb-3 /)[0]!;
    const strong = /<strong>([\s\S]*?)<\/strong>/.exec(card)?.[1] ?? "";
    const latin = /<span>\s*\(([^)<]*)\)\s*<\/span>/.exec(card)?.[1] ?? "";
    const right = /class="col-md-5"[\s\S]*?<p[^>]*>([\s\S]*?)<\/p>/.exec(card)?.[1] ?? "";
    const badge = /class="badge[^"]*"[^>]*>([\s\S]*?)<\/span>/.exec(right)?.[1] ?? "";
    const number = /№\s*(\d+)/.exec(pageText(card))?.[1] ?? "";
    rows.push({
      name: pageText(strong),
      latin: pageText(latin),
      number,
      kind: pageText(right.replace(/<span[\s\S]*$/, "")),
      status: pageText(badge),
    });
  }
  return rows;
}

/**
 * Whether the bar register's answer lists a practising advocate (or junior advocate) with this
 * „личен номер“ and exactly the certificate's full name (all three names, lawyer-names.ts
 * sameFullName), in Cyrillic or in the Latin spelling the register gives. „Няма намерени резултати“, another number, another name or any other status is no.
 */
export function barListed(raw: string, number: string, certName: string): boolean {
  if (pageText(raw).includes(NO_RESULTS)) return false;
  return barRows(raw).some(
    (r) =>
      r.number === number &&
      /^(младши )?адвокат$/i.test(r.kind) &&
      /^практикуващ$/i.test(r.status) &&
      (sameFullName(certName, r.name) || (r.latin !== "" && sameFullName(certName, r.latin))),
  );
}

interface NotaryRow {
  id: string;
  name: string;
  type: string;
}

/** The notaries listed on a notary-chamber.bg results page. */
export function notaryRows(raw: string): NotaryRow[] {
  const rows: NotaryRow[] = [];
  const field = (block: string, cls: string) => {
    const m = new RegExp(`class="${cls}"[^>]*>([\\s\\S]*?)</div>`).exec(block);
    return m ? pageText(m[1]!) : "";
  };
  for (const block of raw.split('class="node-notary').slice(1)) {
    rows.push({ id: field(block, "field-name-field-notary-id"), name: field(block, "field-name-field-first-name"), type: field(block, "field-name-field-notary-type") });
  }
  return rows;
}

/** Whether the notary chamber's answer lists a notary (not an assistant) with this number and name. */
export function notaryListed(raw: string, number: string, certName: string): boolean {
  const want = Number(number);
  return notaryRows(raw).some((r) => r.id !== "" && Number(r.id) === want && /^нотариус$/i.test(r.type.trim()) && sameFullName(certName, r.name));
}

function cookiesOf(res: Response): string {
  const all = typeof res.headers.getSetCookie === "function" ? res.headers.getSetCookie() : [];
  return all.map((c) => c.split(";")[0]).join("; ");
}

async function barLookup(number: string, certName: string, f: Fetch): Promise<RegisterAnswer> {
  const got = await page(BAR_SEARCH, { headers: { "User-Agent": REGISTER_UA } }, f);
  if (!got) return "unavailable";
  const { res: form, html } = got;
  const token =
    /name="__RequestVerificationToken"[^>]*value="([^"]+)"/.exec(html)?.[1] ?? /value="([^"]+)"[^>]*name="__RequestVerificationToken"/.exec(html)?.[1];
  if (!token) return "unavailable";
  const answer = await page(
    BAR_SEARCH,
    {
      method: "POST",
      headers: { "User-Agent": REGISTER_UA, "Content-Type": "application/x-www-form-urlencoded", Cookie: cookiesOf(form) },
      body: new URLSearchParams({ __RequestVerificationToken: token, IdentityNumber: number, Name: "", Page: "1" }).toString(),
    },
    f,
  );
  if (!answer) return "unavailable";
  return barListed(answer.html, number, certName) ? "listed" : "not-listed";
}

async function notaryLookup(number: string, certName: string, f: Fetch): Promise<RegisterAnswer> {
  // the chamber lists numbers with three digits: 001, 002, …
  const url = `${NOTARY_SEARCH}?${new URLSearchParams({ field_notary_id_value: number.padStart(3, "0") })}`;
  const got = await page(url, { headers: { "User-Agent": REGISTER_UA } }, f);
  if (!got) return "unavailable";
  return notaryListed(got.html, number, certName) ? "listed" : "not-listed";
}

/**
 * Is `certName` listed under `number` in the route's public register? One search; any failure
 * to read the register is `unavailable` (the maintainer checks by hand), never `listed`.
 */
export async function registerLookup(route: Route, number: string, certName: string, f: Fetch = fetch): Promise<RegisterAnswer> {
  const digits = number.replace(/\D/g, "");
  if (!digits || !lookupRoute(route)) return "unavailable";
  try {
    return route === "advocate" ? await barLookup(digits, certName, f) : await notaryLookup(digits, certName, f);
  } catch {
    return "unavailable";
  }
}
