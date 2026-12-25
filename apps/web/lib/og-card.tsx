// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Legal Bug Cards: the share image of a finding (opengraph-image / twitter-image and the
 * „Свали карта“ download). Grayscale Alethia brand, Bulgarian claim, tier mark, ДВ blame,
 * permalink, credit. Demo findings always carry the demo label.
 *
 * Satori needs TTF/OTF and the brand package ships only Latin woff2, so Geist and Geist Mono
 * with Cyrillic are committed under assets/og (SIL OFL 1.1, see assets/og/OFL.txt).
 */

import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { RAMP_THEME } from "@alethialabs/brand/ramp-srgb";
import type { Finding, Tier } from "@murtvi/schema";
import { ImageResponse } from "next/og";
import bg from "../messages/bg.json";
import { findRepoRoot, getFinding, getIndex } from "./data";
import { SITE_URL, formatDate, formatDv } from "./format";
import { plainFinding } from "./plain";
import { TIER_LABEL } from "./trust";

export const CARD_SIZE = { width: 1200, height: 630 };

const C = RAMP_THEME.dark;

function fontDir(): string {
  const local = path.join(/* turbopackIgnore: true */ process.cwd(), "assets", "og");
  if (existsSync(path.join(local, "Geist-Regular.ttf"))) return local;
  return path.join(/* turbopackIgnore: true */ findRepoRoot(), "apps", "web", "assets", "og");
}

let fonts: Promise<{ name: string; data: Buffer; weight: 400 | 600; style: "normal" }[]> | undefined;

function loadFonts() {
  fonts ??= (async () => {
    const dir = fontDir();
    const [regular, semibold, mono] = await Promise.all(
      ["Geist-Regular.ttf", "Geist-SemiBold.ttf", "GeistMono-Regular.ttf"].map((f) => readFile(path.join(/* turbopackIgnore: true */ dir, f))),
    );
    return [
      { name: "Geist", data: regular!, weight: 400 as const, style: "normal" as const },
      { name: "Geist", data: semibold!, weight: 600 as const, style: "normal" as const },
      { name: "Geist Mono", data: mono!, weight: 400 as const, style: "normal" as const },
    ];
  })();
  return fonts;
}

const MARK = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none"><path d="M11 6 H6.5 V26 H11" stroke="${C.textPrimary}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 6 H25.5 V26 H21" stroke="${C.textPrimary}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="16" cy="16" r="2.9" fill="${C.textPrimary}"/></svg>`;

/** The tier dot, drawn as on the site: proven solid, probable haloed, signal a ring. */
function TierDot({ tier }: { tier: Tier }) {
  const base = { width: 16, height: 16, borderRadius: 9999, display: "flex" } as const;
  if (tier === "proven") return <div style={{ ...base, background: C.textPrimary }} />;
  if (tier === "probable") return <div style={{ ...base, background: C.textSecondary, boxShadow: `0 0 0 6px ${C.borderStrong}` }} />;
  return <div style={{ ...base, border: `3px solid ${C.textTertiary}` }} />;
}

/** Everything the card says, computed apart from the drawing so it can be tested. */
export function cardContent(f: Finding, demo: boolean) {
  // Keep „чл. 19“, „ал. 1“, „§ 9“ on one line.
  const claim = plainFinding(f, "bg").what.replace(/(^|\s)(чл\.|ал\.|т\.|б\.|§) /g, "$1$2\u00a0");
  const dv = f.brokenSince?.cause?.dv;
  const blame = dv ? `Не работи от ${formatDv(dv, "bg")}` : f.brokenSince ? `Не работи от ${formatDate(f.brokenSince.date, "bg")}` : undefined;
  const kind = bg.kind[f.kind];
  const permalink = `${SITE_URL.replace(/^https?:\/\//, "")}/nahodka/${f.id}`;
  return { claim, blame, kind, tier: f.tier, tierLabel: TIER_LABEL[f.tier].bg, permalink, demo };
}


function claimSize(text: string): number {
  if (text.length <= 70) return 60;
  if (text.length <= 110) return 52;
  if (text.length <= 160) return 44;
  return 38;
}

export async function findingCard(id: string): Promise<Response> {
  const f = getFinding(id);
  if (!f) return new Response("Not found", { status: 404 });
  const c = cardContent(f, getIndex().demo);
  const mono = { fontFamily: "Geist Mono", fontSize: 22, letterSpacing: "0.06em", textTransform: "uppercase" as const, color: C.textSecondary };
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.background, color: C.textPrimary, fontFamily: "Geist", padding: "56px 64px" }}>
        <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ ...mono, fontSize: 18, color: C.textTertiary }}>Къде води законът?</div>
            <div style={{ fontSize: 40, fontWeight: 600, letterSpacing: "-0.03em", marginTop: 6 }}>koigonapisa.bg</div>
          </div>
          {c.demo ? (
            <div style={{ ...mono, fontSize: 20, color: C.textPrimary, border: `2px solid ${C.textPrimary}`, padding: "10px 16px", display: "flex" }}>
              Демо · измислени данни
            </div>
          ) : null}
        </div>

        <div style={{ display: "flex", flexDirection: "column", flexGrow: 1, justifyContent: "center" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
            <TierDot tier={c.tier} />
            <div style={{ ...mono, color: C.textPrimary }}>{c.tierLabel}</div>
            <div style={{ ...mono, color: C.textTertiary }}>·</div>
            <div style={mono}>{c.kind}</div>
          </div>
          <div style={{ display: "flex", fontSize: claimSize(c.claim), fontWeight: 600, lineHeight: 1.12, letterSpacing: "-0.025em", marginTop: 26, maxWidth: 1072 }}>
            {c.claim}
          </div>
          {c.blame ? <div style={{ display: "flex", fontSize: 28, color: C.textSecondary, marginTop: 26 }}>{c.blame}</div> : null}
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderTop: `1px solid ${C.borderStrong}`, paddingTop: 24 }}>
          <div style={{ fontFamily: "Geist Mono", fontSize: 22, color: C.textSecondary }}>{c.permalink}</div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            {/* eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text */}
            <img width={34} height={34} src={`data:image/svg+xml;utf8,${encodeURIComponent(MARK)}`} />
            <div style={{ fontSize: 24, fontWeight: 600, letterSpacing: "-0.02em" }}>Борислав Борисов · Alethia Labs</div>
          </div>
        </div>
      </div>
    ),
    { ...CARD_SIZE, fonts: await loadFonts(), headers: { "Cache-Control": "public, max-age=3600" } },
  );
}

// ---------------------------------------------------------------------------------------------
// Site cards: the share image of the home page and of every act page
// ---------------------------------------------------------------------------------------------

type Lang = "bg" | "en";

const n = (x: number, lang: Lang) => x.toLocaleString(lang === "bg" ? "bg-BG" : "en-GB").replace(/ | /g, " ");

export function deadRefs(count: number, lang: Lang): string {
  if (lang === "en") return `${n(count, lang)} dead ${count === 1 ? "reference" : "references"}`;
  return `${n(count, lang)} ${count === 1 ? "неработеща препратка" : "неработещи препратки"}`;
}

/** What the home card says (tested apart from the drawing). */
export function homeCardContent(lang: Lang) {
  const t = getIndex().totals;
  const dead = t.proven + t.probable;
  const acts = lang === "en" ? `in ${t.acts} ${t.acts === 1 ? "act" : "acts"}` : `в ${t.acts} ${t.acts === 1 ? "акт" : "акта"}`;
  return {
    eyebrow: lang === "en" ? "Where does the law lead?" : "Къде води законът?",
    title: `${deadRefs(dead, lang)} ${acts}`,
    text:
      lang === "en"
        ? `${n(t.references, lang)} cross-references in Bulgarian law, each checked against the State Gazette. Every dead one has a Lean 4 proof.`
        : `${n(t.references, lang)} препратки в българските закони, проверени срещу Държавен вестник. Всяка неработеща има доказателство в Lean 4.`,
    path: "",
  };
}

/** What an act's card says; undefined for an unknown act. */
export function actCardContent(slug: string, lang: Lang) {
  const a = getIndex().acts.find((x) => x.slug === slug);
  if (!a) return undefined;
  const h = a.health;
  const dead = h.findings.proven + h.findings.probable;
  const refs = lang === "en" ? `${n(h.references, lang)} references checked` : `${n(h.references, lang)} проверени препратки`;
  return {
    eyebrow: a.curation === "automatic" ? `${a.short} · ${lang === "en" ? "automatic" : "автоматично"}` : a.short,
    title: lang === "en" ? (a.titleEn ?? a.title) : a.title,
    text: [deadRefs(dead, lang), refs].join(" · "),
    path: `/akt/${slug}`,
  };
}

function titleSize(text: string): number {
  if (text.length <= 40) return 72;
  if (text.length <= 70) return 60;
  if (text.length <= 110) return 50;
  return 42;
}

export async function siteCard(c: { eyebrow: string; title: string; text: string; path: string }, lang: Lang): Promise<Response> {
  const mono = { fontFamily: "Geist Mono", fontSize: 22, letterSpacing: "0.06em", textTransform: "uppercase" as const, color: C.textSecondary };
  const url = `${SITE_URL.replace(/^https?:\/\//, "")}${lang === "en" ? "/en" : ""}${c.path}`;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.background, color: C.textPrimary, fontFamily: "Geist", padding: "56px 64px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          {/* eslint-disable-next-line @next/next/no-img-element, jsx-a11y/alt-text */}
          <img width={40} height={40} src={`data:image/svg+xml;utf8,${encodeURIComponent(MARK)}`} />
          <div style={{ fontSize: 36, fontWeight: 600, letterSpacing: "-0.03em" }}>koigonapisa.bg</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", flexGrow: 1, justifyContent: "center" }}>
          <div style={{ ...mono, color: C.textTertiary }}>{c.eyebrow}</div>
          <div style={{ display: "flex", fontSize: titleSize(c.title), fontWeight: 600, lineHeight: 1.08, letterSpacing: "-0.03em", marginTop: 18, maxWidth: 1072 }}>
            {c.title}
          </div>
          <div style={{ display: "flex", fontSize: 28, lineHeight: 1.35, color: C.textSecondary, marginTop: 24, maxWidth: 1000 }}>{c.text}</div>
        </div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderTop: `1px solid ${C.borderStrong}`, paddingTop: 24 }}>
          <div style={{ fontFamily: "Geist Mono", fontSize: 22, color: C.textSecondary }}>{url}</div>
          <div style={{ fontSize: 22, color: C.textSecondary }}>{lang === "en" ? "Borislav Borisov, in partnership with Alethia Labs" : "Борислав Борисов в партньорство с Alethia Labs"}</div>
        </div>
      </div>
    ),
    { ...CARD_SIZE, fonts: await loadFonts(), headers: { "Cache-Control": "public, max-age=3600" } },
  );
}
